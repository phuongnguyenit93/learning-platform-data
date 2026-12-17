# Deploying Nginx with Docker Compose Alongside a Backend Application

## 1. Deployment Goals

When deploying a web application, Nginx commonly sits in front of an application container to accept external connections, serve static content, or forward requests to the backend. Docker Compose allows declaring Nginx, the application, networks, ports, volumes, health checks, and restart policies within a single version-controlled configuration.

In the **NETWORK_PROXY_NGINX** module, this lesson builds a stack consisting of an Nginx reverse proxy and a small Node.js application. Nginx receives traffic on a host port, looks up the backend by service name on the Compose network, forwards requests, and logs access entries with request IDs. Docker Compose manages container lifecycles and waits for the application's health check to pass before starting Nginx.

After this lesson, learners will be able to:

- Organize directories for Compose, Nginx config, and application images.
- Declare services, networks, `expose`/`ports`, volumes, health checks, and dependencies.
- Configure Nginx as a reverse proxy to backends via DNS service names.
- Launch, inspect, view logs, scale backends, and update configurations.
- Distinguish Nginx liveness from application readiness.
- Deploy validated changes, roll back, and protect configs/secrets.

## 2. Overall Architecture

The lab stack contains two services:

- `nginx`: public entry point on host port `8080`, receiving requests and proxying into the Compose network.
- `app`: application container listening on port `3000`, reachable only from services on the internal network.

Clients do not call the app's port `3000` directly. Compose only `expose`s that port on the container network; Nginx is the sole service publishing a port to the host. This layout keeps backends inside the internal network and centralizes TLS, routing, access policies, and logging at the reverse proxy.

~~~mermaid
flowchart LR
    C["Browser / curl"] -->|"127.0.0.1:8080"| N["Nginx container"]
    N -->|"app:3000"| A["Node.js app container"]
    N -->|"access/error logs"| O["Docker logs"]
    A -->|"stdout/stderr"| O
    D["Docker Compose"] -. "network, health, lifecycle" .-> N
    D -. "network, health, lifecycle" .-> A
~~~

## 3. Directory Structure

Create a deployment directory structured as:

~~~text
nginx-compose-demo/
├── compose.yaml
├── app/
│   ├── Dockerfile
│   ├── server.js
│   └── healthcheck.js
└── nginx/
    └── nginx.conf
~~~

- `compose.yaml` describes containers and connections.
- `app/Dockerfile` packages the application.
- `app/server.js` is the sample backend.
- `app/healthcheck.js` checks the application inside the container.
- `nginx/nginx.conf` configures the virtual host and reverse proxy.

Keep these files in the same repository with your deployment workflow so you can review diffs and revert to previous versions.

## 4. Creating the Sample Backend Application

### 4.1. Application Server

Create `app/server.js`:

~~~javascript
const http = require("node:http");

const appName = process.env.APP_NAME || "compose-backend";

const server = http.createServer((req, res) => {
  if (req.url === "/healthz") {
    res.writeHead(200, { "content-type": "text/plain" });
    res.end("ok\n");
    return;
  }

  const payload = {
    app: appName,
    method: req.method,
    url: req.url,
    requestId: req.headers["x-request-id"] || null,
    forwardedFor: req.headers["x-forwarded-for"] || null,
    forwardedProto: req.headers["x-forwarded-proto"] || null
  };

  res.writeHead(200, { "content-type": "application/json" });
  res.end(JSON.stringify(payload));
});

server.listen(3000, "0.0.0.0", () => {
  console.log(appName + " listening on :3000");
});

process.on("SIGTERM", () => {
  server.close(() => process.exit(0));
});
~~~

The app listens on `0.0.0.0` to accept connections from the Nginx container. Binding only to `127.0.0.1` restricts connections to inside the app container itself, making it unreachable to Nginx over the Compose network.

The `/healthz` endpoint returns 200 when the process can accept and handle HTTP requests. All other routes return JSON showing the method, URL, request ID, and forwarded headers sent by Nginx.

### 4.2. Health Check Script

Create `app/healthcheck.js`:

~~~javascript
const http = require("node:http");

const request = http.get("http://127.0.0.1:3000/healthz", (response) => {
  response.resume();
  process.exit(response.statusCode === 200 ? 0 : 1);
});

request.setTimeout(2000, () => {
  request.destroy(new Error("health check timeout"));
});

request.on("error", () => process.exit(1));
~~~

Docker health checks treat exit code `0` as healthy and non-zero exit codes as unhealthy. This script queries the app directly inside the same container without depending on Nginx or external networking.

### 4.3. Dockerfile

Create `app/Dockerfile`:

~~~dockerfile
FROM node:22-alpine

WORKDIR /app

ENV NODE_ENV=production

COPY --chown=node:node server.js healthcheck.js ./

USER node

EXPOSE 3000

CMD ["node", "server.js"]
~~~

The image runs the application as user `node`, needing no root privileges. `EXPOSE` documents which port the app listens on inside the container; it does not publish ports to the host.

In production, pin images to specific versions or verified digests, update base images on a security schedule, and scan images before releasing. The `node:22-alpine` tag here is an example for building the lab.

## 5. Configuring the Nginx Reverse Proxy

Create `nginx/nginx.conf`:

~~~nginx
user nginx;

worker_processes auto;

events {
    worker_connections 1024;
}

http {
    include       /etc/nginx/mime.types;
    default_type  application/octet-stream;

    log_format main escape=json
        '{'
          '"time":"$time_iso8601",'
          '"request_id":"$request_id",'
          '"host":"$host",'
          '"method":"$request_method",'
          '"uri":"$uri",'
          '"status":$status,'
          '"request_time":$request_time,'
          '"upstream_addr":"$upstream_addr",'
          '"upstream_status":"$upstream_status",'
          '"upstream_response_time":"$upstream_response_time"'
        '}';

    access_log /dev/stdout main;
    error_log  /dev/stderr warn;

    resolver 127.0.0.11 valid=10s ipv6=off;

    upstream app_backend {
        zone app_backend 64k;
        server app:3000 resolve;
        keepalive 16;
    }

    server {
        listen 8080;
        server_name _;

        location = /nginx-healthz {
            access_log off;
            return 204;
        }

        location = /readyz {
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
            proxy_set_header X-Request-ID $request_id;
            proxy_pass http://app_backend/healthz;
        }

        location / {
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Request-ID $request_id;

            proxy_connect_timeout 3s;
            proxy_send_timeout 30s;
            proxy_read_timeout 30s;

            proxy_pass http://app_backend;
        }
    }
}
~~~

### 5.1. Why Use the Service Name `app`?

Compose provides internal DNS for services on the same network. Nginx can reach the backend at `app:3000`; avoid hardcoding container IPs because IPs can change whenever containers are recreated.

In this example, `resolver 127.0.0.11` is Docker Engine's built-in DNS resolver inside containers. Pairing `zone` with `server app:3000 resolve` lets Nginx update upstream addresses from DNS. The `resolve` parameter on upstream servers is available in Nginx Open Source starting from version 1.27.3; verify your actual image version. On older Nginx versions, omit `resolve` and restart/reload Nginx after backend containers are replaced to re-resolve service names.

### 5.2. Separate Liveness and Readiness

`/nginx-healthz` returns 204 directly from Nginx. It verifies workers can serve internal requests without testing the backend.

`/readyz` proxies to the application's `/healthz`. If the backend is unreachable, this request fails or returns an upstream error. Keeping two distinct endpoints separates whether the Nginx process is alive from whether the path to the application is ready.

### 5.3. Keeping Upstream Connections Alive

`proxy_http_version 1.1` and `proxy_set_header Connection ""` enable upstream keepalive alongside the `keepalive` directive in the upstream block. Omitting them can cause Nginx to close upstream connections after each request, adding TCP handshake overhead.

`proxy_pass http://app_backend;` has no URI suffix, preserving the request URI when forwarding. Location `/readyz` uses `proxy_pass http://app_backend/healthz;` to map the external endpoint to the app's internal health path.

### 5.4. Request IDs and Logging

Nginx generates `$request_id`, sends it to the backend via `X-Request-ID`, and records it in access logs. The sample backend echoes the ID in its JSON response for easy inspection. In real applications, log this ID in application logs to trace a single request across services.

## 6. Declaring Docker Compose

Create `compose.yaml` in the root directory:

~~~yaml
services:
  app:
    build:
      context: ./app
    environment:
      APP_NAME: compose-backend
    expose:
      - "3000"
    healthcheck:
      test: ["CMD", "node", "/app/healthcheck.js"]
      interval: 10s
      timeout: 3s
      retries: 5
      start_period: 5s
    restart: unless-stopped
    networks:
      - proxy_net

  nginx:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:8080"
    volumes:
      - ./nginx/nginx.conf:/etc/nginx/nginx.conf:ro
    depends_on:
      app:
        condition: service_healthy
    healthcheck:
      test:
        - CMD-SHELL
        - wget -q -O /dev/null http://127.0.0.1:8080/nginx-healthz || exit 1
      interval: 10s
      timeout: 3s
      retries: 5
      start_period: 5s
    restart: unless-stopped
    networks:
      - proxy_net

networks:
  proxy_net:
    driver: bridge
~~~

### 6.1. Field Meanings

| Setting | Role |
| --- | --- |
| `build.context` | Directory containing Dockerfile and source for building app image |
| `environment` | Passes non-secret runtime configuration to the application |
| `expose` | Declares internal app port without publishing to host |
| `ports` | Publishes Nginx on host loopback port 8080 |
| `volumes` | Mounts Nginx config read-only into container |
| `depends_on.condition: service_healthy` | Waits for app health check success before creating/starting Nginx |
| `healthcheck` | Periodically checks process/service and sets container health status |
| `restart` | Restarts containers upon process exit per policy |
| `networks` | Places both services on a dedicated bridge network |

Do not set `container_name` so Compose can spawn multiple replicas of `app`. Assigning a fixed container name normally blocks scaling due to name collisions.

### 6.2. `depends_on` Does Not Replace Application Retries

`condition: service_healthy` makes Compose wait until `app` passes its health check before launching Nginx during initial `up`. It does not guarantee the backend remains healthy later and does not automatically restart Nginx if `app` loses connectivity.

Both the application and proxy still need timeouts, bounded retry policies, and recovery capability when backends restart. Nginx must handle backends becoming temporarily unavailable after the stack is already running.

### 6.3. Restricting Host Ports

Binding `127.0.0.1:8080:8080` permits access only from host loopback. This suits setups where another load balancer or reverse proxy on the same host sits in front.

To reach the lab from other hosts, bind the host port to an appropriate interface while adding firewall and access policies. In production, publish only required ports and never publish backend ports without a clear requirement.

## 7. Launching and Verifying the Stack

### 7.1. Check Docker Compose

Confirm Docker Engine and Compose plugin are available:

~~~bash
docker version
docker compose version
~~~

Commands here use the Compose plugin syntax `docker compose`. If a machine has only the legacy `docker-compose` binary, install or use a version compatible with the Compose Specification.

### 7.2. Validate Configuration Before Running

From the directory containing `compose.yaml`:

~~~bash
docker compose config
~~~

This parses and normalizes the Compose model, catching YAML syntax errors, undeclared variables, or invalid settings. Output contains interpolated environment values; avoid sharing output if the file includes secrets.

Validate Nginx config after container setup:

~~~bash
docker compose run --rm nginx nginx -t
~~~

`run` spins up a one-off container from the service image and mounts, runs syntax checks, and removes the temporary container. It does not replace verifying the running Nginx container after deployment.

### 7.3. Build and Start

~~~bash
docker compose up -d --build
docker compose ps
~~~

`up -d --build` builds the app image if needed and starts services in detached mode. Check both `Up` status and health status; an `Up` container is not guaranteed ready.

### 7.4. Send Requests Through Nginx

~~~bash
curl -i http://127.0.0.1:8080/
curl -i http://127.0.0.1:8080/readyz
curl -i http://127.0.0.1:8080/nginx-healthz
~~~

Expected results:

- `/` returns JSON from the backend with `app`, `method`, `url`, and `requestId`.
- `/readyz` returns 200 if Nginx reaches the app health endpoint.
- `/nginx-healthz` returns 204 when Nginx serves its internal endpoint.

In the `/` JSON response, `requestId` should contain an Nginx-generated value and `forwardedProto` will typically be `http` in this lab.

### 7.5. Inspect Logs

~~~bash
docker compose logs --tail=100 nginx app
docker compose logs -f nginx
~~~

Nginx access and error logs go to stdout/stderr, making them viewable via `docker compose logs`. The application also logs startup messages to stdout. Press `Ctrl+C` to stop following logs; this does not stop containers.

### 7.6. Verify from Inside the Compose Network

~~~bash
docker compose exec nginx nginx -v
docker compose exec nginx nginx -t
docker compose exec nginx wget -q -O - http://app:3000/healthz
~~~

The final command verifies DNS service discovery and connectivity from the Nginx container to the app container. If host requests succeed yet internal commands fail, inspect network attachments, service names, listening ports, and app health.

## 8. Scaling Backends and DNS in Compose

### 8.1. Increase Replica Count

Compose can launch multiple containers for one service:

~~~bash
docker compose up -d --scale app=2
docker compose ps
~~~

The Nginx upstream uses service name `app` and Docker's DNS resolver to obtain backend addresses. With Nginx Open Source 1.27.3+, `server app:3000 resolve` combined with a shared-memory `zone` updates addresses as DNS changes. Send multiple requests to see responses distributed across replicas when Compose DNS returns multiple addresses.

Never assign a fixed `container_name` to a scalable service. Also do not assume Compose provides autoscaling; replica counts must be changed by operators or an orchestration platform.

### 8.2. DNS Caching and Container Recreation

Container IPs can change upon recreation. If Nginx resolves the service name once at startup and caches the old IP, requests fail after `app` is replaced.

Two approaches:

- Use Nginx Open Source `resolve` (1.27.3+) with `resolver` and an upstream `zone` as in the lab config.
- On older unsupported versions, reload/restart Nginx after recreating backends to re-resolve service names, or place a stable service discovery/LB endpoint in front.

`valid=10s` in the example `resolver` sets how long Nginx caches DNS responses. Tune per convergence needs and DNS load; shorter TTLs do not automatically fix unstable DNS/networks.

### 8.3. Observe Load Balancing

~~~bash
for i in $(seq 1 10); do
    curl -sS http://127.0.0.1:8080/
    echo
done
~~~

To tell replicas apart, you can assign distinct `APP_NAME` values in a custom lab or modify the app to return the container hostname. In a scaled Compose service, shared environment variables are identical across replicas, so the `app` field here does not necessarily distinguish individual replicas.

## 9. Updating Nginx Configuration

### 9.1. Modify Mounted Files

`nginx/nginx.conf` is bind-mounted read-only. Editing the file on the host updates file contents inside the container, yet running Nginx does not automatically reload it.

Workflow:

1. Edit config on host and review the diff.
2. Validate syntax inside the running container.
3. Reload only if `nginx -t` succeeds.
4. Send smoke test requests and check error logs.

~~~bash
docker compose exec nginx nginx -t
docker compose exec nginx nginx -s reload
curl -i http://127.0.0.1:8080/
~~~

Reload causes the Nginx master to validate and apply new configuration; old workers finish in-flight requests via graceful shutdown. If the new config is invalid, `nginx -t` fails and you must not reload.

### 9.2. Reverting Broken Config

If `nginx -t` fails after editing:

- Do not reload broken config.
- Restore the file from a known-good commit/backup.
- Re-run `nginx -t`.
- Reload only after validation succeeds.
- Send test requests and inspect logs.

When files are bind-mounted directly from the host, the container sees edited contents immediately. Not reloading Nginx does not revert the file on disk back to its old state.

## 10. Updating Applications and Release Strategies

### 10.1. Build a New Image

In a lab environment using local builds:

~~~bash
docker compose build app
docker compose up -d --no-deps app
docker compose ps
~~~

`build app` creates an image from current source. `up -d --no-deps app` updates `app` without restarting its dependencies. Check health status and query `/readyz` through Nginx afterward.

In production, build images in CI, scan them, and publish to a registry with immutable tags or digests. Production Compose files reference published images rather than building source directly on production servers.

Example declaring a prebuilt image:

~~~yaml
services:
  app:
    image: registry.example.com/team/app:2026.12.06-1
~~~

Example tag illustrates a convention; substitute your organization's registry, version, and digest.

### 10.2. Compose Does Not Provide Built-In Rolling Deployments

Docker Compose fits single hosts or small stacks. When changing a service image, Compose may have to recreate the container. Compose lacks zero-downtime rolling update guarantees provided by dedicated orchestrators.

For non-disruptive releases:

- Run multiple backend instances ensuring remaining instances carry traffic while one is replaced.
- Use a load balancer/orchestrator supporting rollouts and readiness gating.
- Implement blue-green using two separate service pools, testing the new pool before switching traffic via Nginx.
- Maintain backward compatibility between application versions and database schemas during transitions.

Scaling a service to multiple replicas does not guarantee Compose rolls out replicas one by one safely. Test your Compose version's recreate behavior and schedule maintenance if lacking an orchestrator.

### 10.3. Suggested Release Order

1. Build and scan the new image in CI.
2. Validate Nginx and Compose configs in the pipeline.
3. Deploy the new backend per chosen strategy.
4. Wait for health/readiness and run smoke tests directly against the backend.
5. Shift traffic via Nginx or update routes if using blue-green.
6. Monitor 5xx errors, latency, upstream failures, and resource metrics.
7. Complete release or roll back if SLIs breach thresholds.

Never run breaking migrations before all old instances stop using the old schema. Use expand/contract migrations when running multiple versions concurrently.

## 11. Rollback

### 11.1. Roll Back Nginx Configuration

If a new config causes errors:

1. Restore a known-good commit or config file.
2. Run `docker compose exec nginx nginx -t`.
3. Reload Nginx.
4. Run smoke tests against critical routes.
5. Check access/error logs and upstream statuses.

Keep pre-release configs in version control. Never hot-edit solely inside a running container because changes are lost when containers are recreated.

### 11.2. Roll Back Application Image

With immutable image tags, revert the Compose file to the prior tag/digest, pull the image, and recreate `app`:

~~~bash
docker compose pull app
docker compose up -d --no-deps app
docker compose ps
~~~

After rolling back, check the app health check and hit `/readyz` through Nginx. If the new app ran backward-incompatible database migrations, simply reverting the image may not suffice; maintain a dedicated data/migration recovery plan.

### 11.3. When Should You Roll Back?

Predefine abort conditions before releasing, such as:

- 5xx ratio breaches SLO.
- p95/p99 latency exceeds threshold over a defined interval.
- Health checks fail repeatedly or healthy replica count drops.
- Upstream timeouts/connection failures spike abnormally.
- Resource utilization hits limits and keeps climbing.

Never set thresholds arbitrarily from examples. Base criteria on your service's baseline and SLOs.

## 12. Enabling TLS/HTTPS for Nginx in Compose

In the initial lab, HTTP binds only to host loopback. When Nginx terminates HTTPS traffic directly, mount certificates/keys into the container and add a TLS listener.

### 12.1. Mount Certificates Read-Only

Add volumes to `nginx` in `compose.yaml`:

~~~yaml
services:
  nginx:
    ports:
      - "80:8080"
      - "443:8443"
    volumes:
      - ./nginx/nginx.conf:/etc/nginx/nginx.conf:ro
      - ./certs:/etc/nginx/certs:ro
~~~

This `ports` block replaces the lab's `127.0.0.1:8080:8080` mapping when publishing HTTP/HTTPS on the host. If TLS terminates at a load balancer in front, keep internal listeners and do not publish TLS ports on Nginx.

Host `certs` must hold `fullchain.pem` and `privkey.pem`. Never commit private keys to Git or bake them into images. In production, fetch certificates from a secret manager or cert issuance/renewal system with least-privilege read access for Nginx.

### 12.2. Add an HTTPS Server Block

Inside Nginx's `http` context, add a server block:

~~~nginx
server {
    listen 8443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/certs/fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;

    location / {
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Request-ID $request_id;
        proxy_pass http://app_backend;
    }
}
~~~

Verify certificate chain, hostname/SAN, expiry, and private key read permissions. After mounting certificates and updating config, run `nginx -t` and reload. If certificates renew by file replacement, Nginx must reload to pick up new certificates/keys.

### 12.3. Redirect HTTP to HTTPS

To redirect HTTP, replace the regular HTTP request handler with:

~~~nginx
server {
    listen 8080;
    server_name app.example.test;

    location = /nginx-healthz {
        access_log off;
        return 204;
    }

    location / {
        return 308 https://$host$request_uri;
    }
}
~~~

Keep internal health endpoints separate so container health checks are not redirected. When TLS terminates at a front load balancer instead of Nginx, do not redirect blindly based on `$scheme`; trust forwarded proto only from trusted proxies and keep header handling consistent.

## 13. Security and Production Operations

### 13.1. Minimize Exposure Surface

- Publish only required Nginx ports; never publish backend ports.
- Bind loopback when a co-located proxy/LB exists, or protect public listeners with firewalls/security groups.
- Use dedicated networks for stacks; attach only services that must communicate.
- Remember all containers on the same bridge network can reach each other's ports; Compose networks do not replace granular firewall policies.
- Never mount the Docker socket into Nginx or application containers.

### 13.2. Permissions and Filesystems

Run applications as non-root users like the sample Dockerfile. For Nginx, consider unprivileged images and container ports above 1024; check PID paths, temp directories, and write permissions before enabling a read-only root filesystem.

Do not mechanically add `read_only`, `cap_drop`, or `user` in Compose if the image needs to write PID/cache/temp files elsewhere. Harden according to the specific image, mount required temp directories, and test health/reloads after adjusting permissions.

### 13.3. Secrets and Environment

- Never store private keys, database passwords, or API tokens in source code, image layers, or committed Compose files.
- Use secret managers or Compose secrets/file mounts with restricted access.
- Environment variables fit non-secret configs; never assume they are encrypted when visible via inspect/process environments.
- Restrict who can access the Docker daemon, since controlling Docker typically grants high privileges on the host.

### 13.4. Images and Dependencies

- Pin specific image tags or tested digests; avoid mutable tags without an update schedule.
- Build in CI, scan dependencies/base images, and preserve provenance.
- Run applications as non-root users.
- Keep containers lean, installing only required tools.
- Update base images and Nginx via tested release pipelines.

### 13.5. Health Checks and Restart Policies

Docker health checks mark containers `healthy`/`unhealthy`. Restart policies like `unless-stopped` react to container process exits; they do not automatically restart a container solely because its health status turned `unhealthy`.

Therefore, configure alerting or orchestrators to act on `unhealthy` states. `depends_on: condition: service_healthy` only controls initial startup ordering, not ongoing dependency monitoring and recovery.

### 13.6. Logs, Resource Limits, and Backups

- Send logs to stdout/stderr and configure Docker logging drivers/collectors with rotation, retention, and size caps.
- Set CPU/memory limits based on measured workloads; monitor OOM kills and throttling.
- Back up persistent app/database data; container images and container filesystems do not replace data backups.
- Store Compose files, Nginx configs, and deployment parameters in version control.
- Record image digests, config revisions, and release timestamps to enable accurate rollbacks.

## 14. Deployment Troubleshooting

| Symptom | Possible Cause | Investigation and Fix |
| --- | --- | --- |
| Nginx returns 502 | App not listening, wrong port, or network/DNS error | Check app health, Nginx error log, test connecting to `app:3000` from Nginx |
| Nginx returns 504 | Slow backend or timeout too short | Compare upstream timings, app logs, and timeout policies |
| `host not found in upstream` | Service DNS fails to resolve or incompatible resolver config/version | Check service network, Docker DNS, and Nginx version |
| App container Up yet unhealthy | Health check script fails or app unready | Run script inside container, check `docker compose logs app` |
| Nginx unhealthy yet requests work | Wrong health check command/path | Run `wget`/`curl` internally and check container health log |
| App unreachable from host | App port exposed only internally | Access through Nginx; publish backend port only if explicitly required |
| Config edited yet no effect | Nginx not reloaded or wrong file mounted | Inspect mounts, run `nginx -T`, `nginx -t`, and reload |
| Reload failed | Invalid config or unsupported module/directive | Read `nginx -t` error, restore good config |
| Certificate load error | Wrong path, permissions, chain, or key/cert mismatch | Inspect read-only mounts, file permissions, and certificates |
| Host port already in use | Another service occupies published port | Change host port or stop conflicting service |
| New backend has new IP yet Nginx hits old IP | DNS cached per config/version | Use supported `resolve` or reload Nginx after recreation |
| Compose fails to scale app | Fixed `container_name` or resource conflict | Remove `container_name` and check service constraints |
| Container restarts continuously | Process exited, wrong command, or missing permissions/files | Check `docker compose logs`, exit codes, and mount permissions |
| App health check passes yet proxied requests fail | Wrong Nginx route, DNS, or proxy headers/config | Hit app internally, hit `/readyz`, inspect error log |

### 14.1. Quick Investigation Commands

~~~bash
docker compose ps
docker compose logs --tail=200 nginx app
docker inspect "$(docker compose ps -q nginx)"
docker compose exec nginx nginx -t
docker compose exec nginx nginx -T
docker compose exec nginx wget -q -O - http://app:3000/healthz
docker compose exec nginx wget -q -O - http://127.0.0.1:8080/readyz
~~~

`nginx -T` prints the complete Nginx configuration after includes. Be careful sharing output because live configs may contain internal hostnames or sensitive values.

## 15. End-to-End Lab Walkthrough

### 15.1. Create Files

Create the exact directory tree from section 3, then copy `server.js`, `healthcheck.js`, `Dockerfile`, `nginx.conf`, and `compose.yaml` from earlier sections into their matching files.

Ensure no files have typos or wrong casing. The Dockerfile must sit inside `app` so build context `./app` locates it.

### 15.2. Validate and Start

~~~bash
docker compose config
docker compose up -d --build
docker compose ps
~~~

Wait for `app` to become healthy. Compose starts Nginx only after `app`'s initial health check passes.

### 15.3. Test Request Paths

~~~bash
curl -i http://127.0.0.1:8080/
curl -i http://127.0.0.1:8080/readyz
curl -i http://127.0.0.1:8080/nginx-healthz
~~~

Record status codes, response bodies, and `requestId`. Send more requests and correlate request IDs in access logs:

~~~bash
docker compose logs --tail=50 nginx
~~~

### 15.4. Scale App

~~~bash
docker compose up -d --scale app=2
docker compose ps
~~~

Send a batch of requests and inspect upstream addresses in access logs. If only one replica receives traffic, verify whether Docker DNS returns multiple addresses, your Nginx version supports `resolve`, and the resolver works.

### 15.5. Simulate Backend Failure

In the lab, stop `app`:

~~~bash
docker compose stop app
curl -i http://127.0.0.1:8080/readyz
docker compose logs --tail=50 nginx
~~~

`/nginx-healthz` may still return 204 because Nginx still serves internally; `/readyz` reflects backend unavailability. Restart `app` and verify recovery:

~~~bash
docker compose start app
docker compose ps
curl -i http://127.0.0.1:8080/readyz
~~~

### 15.6. Clean Up the Lab

~~~bash
docker compose down
~~~

This stops and removes Compose-created containers and networks. It does not delete source code or local images. Omit `-v` if stacks have named volumes containing data to keep.

## 16. Logging, Resource Limits, and Persistent Data

### 16.1. Cap Docker Log Sizes

Example service logging config in Compose:

Merge the `logging` block below into each service already declared in `compose.yaml`:

~~~yaml
services:
  nginx:
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "5"
  app:
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "5"
~~~

These values are examples. Tune based on traffic, retention, and host disk space. If using a different logging driver, check buffering mechanics and behavior when collectors are unreachable.

### 16.2. Resource Limits

Set CPU and memory limits based on benchmarks and projected load. Watch for container throttling, `OOMKilled`, restarts, and latency before changing limits. Too low a limit can kill backends or increase latency; too high a limit lets one stack starve host resources.

Modern Compose supports declaring resource limits under `deploy.resources.limits`, though verify your Compose version and runtime actually enforce those fields. Always inspect the effective model with `docker compose config` and observe actual enforced limits on containers.

### 16.3. Persistent Data

The sample app writes nothing to disk. If a real backend saves uploads, files, or database data, design named volumes/bind mounts, backups, restore tests, file permissions, and retention policies. Never treat container writable layers as durable storage.

## 17. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using container IPs in `proxy_pass` | IPs change on recreate | Use DNS service names and appropriate resolvers |
| Publishing backend ports to host unnecessarily | Expands attack surface | Publish only Nginx; keep app on internal network |
| Binding app to `127.0.0.1` inside container | Nginx container cannot connect | Bind app to `0.0.0.0` |
| Using short-form `depends_on` only | Nginx may start before app is ready | Use healthcheck and `condition: service_healthy` for startup |
| Assuming `restart: unless-stopped` handles `unhealthy` | Container stays unhealthy indefinitely | Configure alerts/orchestrators to act on health state |
| Editing config without reloading | Nginx keeps running old config | Run `nginx -t` then reload |
| Reloading broken config | Nginx rejects applying new config | Validate and restore good file before reloading |
| Using mutable image tags | Hard to reproduce exact releases | Pin version/digest and record image revisions |
| Assuming Compose offers zero-downtime rollouts | Service recreate can drop traffic | Use rollout controllers/orchestrators or blue-green |
| Ignoring log rotation | Docker logs fill disk | Configure logging driver/collector retention |
| Baking private keys into images | Secrets persist in image layers | Mount secrets read-only or use secret managers |
| Using `stub_status` as app health check | Nginx looks healthy while backend is dead | Separate liveness and readiness |

## 18. Scenario Exercises and Solutions

### Exercise 1 — Nginx Returns 502 Right After Startup

**Answer:** check app health status, whether app binds `0.0.0.0:3000`, whether Nginx and app share a network, and whether the service name is accurate. Inspect error logs and test reaching `app:3000` from inside the Nginx container.

### Exercise 2 — App Container Is Up Yet Compose Never Marks It Healthy

**Answer:** inspect Docker health logs, run `node /app/healthcheck.js` inside the container, and check whether the app listens on port 3000 and `/healthz` returns 200. `Up` reflects only container/process state, not health check success.

### Exercise 3 — App Container Replaced Yet Nginx Calls Old IP

**Answer:** verify whether Nginx uses dynamic DNS resolution and your version supports `server ... resolve` in upstreams. On older versions, reload/restart Nginx after app recreation or use a stable discovery endpoint.

### Exercise 4 — `/nginx-healthz` Returns 204 Yet `/readyz` Returns 502

**Answer:** Nginx can serve internal requests while the upstream app is unready or unreachable. Check app health, DNS, ports, and error logs.

### Exercise 5 — `nginx.conf` Edited Yet Responses Unchanged

**Answer:** the bind-mounted file changed yet Nginx has not reloaded. Run `nginx -t`, reload the master process, and send smoke test requests.

### Exercise 6 — `docker compose up --scale app=2` Fails to Create Replicas

**Answer:** check for a fixed `container_name`, colliding names/resources, or host port/volume bindings incompatible with multiple replicas.

### Exercise 7 — Deploying New App Disrupts Requests

**Answer:** Compose service recreation is not a guaranteed zero-downtime rolling update. Run multiple instances behind a rollout controller, blue-green pool, or orchestrator with readiness gates; preserve database compatibility across versions.

### Exercise 8 — Container Unhealthy Yet Never Auto-Restarts

**Answer:** Docker restart policies respond to process exits, not `unhealthy` health statuses alone. Use alerts or orchestrators that act on health state.

## 19. Deployment Checklist

- [ ] Docker Engine and Compose plugin are at supported versions.
- [ ] Compose model validates cleanly via `docker compose config`.
- [ ] App image is built/scanned and pinned by version or digest.
- [ ] App runs as non-root user and binds the right interface.
- [ ] Backend ports are not published to the host unless needed.
- [ ] Nginx and app share a dedicated network.
- [ ] DNS service names are used instead of fixed container IPs.
- [ ] Nginx version supports upstream `resolve` if dynamic DNS refresh is needed.
- [ ] App and Nginx health checks measure their two distinct states accurately.
- [ ] `depends_on: service_healthy` is understood as startup ordering, not runtime supervision.
- [ ] Request IDs, access logs, and error logs are verified.
- [ ] `nginx -t` passes before every reload.
- [ ] Smoke tests verify routes, statuses, and upstreams after deployment.
- [ ] TLS certificates/keys are mounted read-only and managed outside images/Git.
- [ ] Only required ports are published, protected by firewall policies.
- [ ] Docker logs enforce rotation/retention and hosts maintain disk headroom.
- [ ] CPU/memory limits are benchmarked and OOM/throttling monitored.
- [ ] Previous image/config revisions exist for rollback.
- [ ] Database migrations remain compatible throughout rollout/rollback windows.
- [ ] Rollback and data restore have been tested in an appropriate environment.

## 20. Conclusion

Docker Compose allows deploying Nginx alongside backend applications through a verifiable, version-controlled configuration. Nginx publishes host ports while application services stay on internal networks. Nginx resolves backends by DNS service name, forwards requests, records request IDs, and exposes separate liveness/readiness endpoints.

A disciplined deployment workflow validates Compose/Nginx configs, waits on app health checks, smoke tests through the proxy, monitors logs/metrics, and retains previous images/configs for rollback. Keep Compose's limits clear: `depends_on` governs only startup ordering, restart policies do not auto-heal `unhealthy` states, and service recreation is not a zero-downtime rolling update. For production, add TLS, secret management, image pinning, resource limits, log retention, backups, and an appropriate rollout strategy.

## References

- [Docker Compose — How Compose works](https://docs.docker.com/compose/): service model, networking, and application lifecycle.
- [Docker Compose — Services reference](https://docs.docker.com/reference/compose-file/services/): `build`, `ports`, `expose`, `depends_on`, `healthcheck`, `restart`, and `networks`.
- [Docker Compose — Networking](https://docs.docker.com/compose/how-tos/networking/): service discovery, DNS, and changing container addresses.
- [Docker — Healthcheck](https://docs.docker.com/reference/dockerfile/#healthcheck): how Docker determines healthy/unhealthy states.
- [Docker — Logging drivers](https://docs.docker.com/engine/logging/configure/): logging drivers and log size limits.
- [Nginx — Proxy module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_pass`, proxy headers, and timeouts.
- [Nginx — Upstream module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html): upstream peers, keepalive, resolvers, and dynamic DNS.
- [Nginx — Controlling Nginx](https://nginx.org/en/docs/control.html): config reloads and graceful worker shutdown.
- [Nginx — SSL module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html): certificates, private keys, and TLS configuration.
