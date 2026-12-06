# Container Internet Access via Proxy and Proper DNS Configuration

Containers need Internet access to download packages, call external APIs, pull base images, or send data to external services. In corporate networks, outbound traffic often must pass through an HTTP/HTTPS proxy; in some environments, DNS must also use an internal resolver to resolve private domains and Internet domains per organizational policy. Proper configuration requires distinguishing the Docker daemon proxy, the proxy for build commands, and the proxy for processes running inside containers. DNS can likewise be configured at the daemon level, per container, or in Docker Compose.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, and managing networking, storage, resources, security, and deployment lifecycles. This lesson covers the path of outbound traffic, how to configure proxies and DNS at the right layer, how to keep credentials secure, how to inspect resolvers, and how to troubleshoot common errors when containers cannot reach the Internet.

## 1. Path of a Request from a Container to the Internet

An application inside a container can reach the Internet directly via Docker's gateway/NAT or send requests to a configured proxy. DNS resolves the target hostname; routing and firewalls decide whether traffic is permitted to leave.

Direct path through a bridge network:

~~~text
Application in container
        |
        | DNS lookup
        v
Container resolver
        |
        | Destination IP
        v
Routing in network namespace
        |
        v
Docker bridge -> host routing/NAT -> firewall
        |
        v
Internet
~~~

Path through an HTTP/HTTPS proxy:

~~~text
Application in container
        |
        | HTTP_PROXY / HTTPS_PROXY
        v
Proxy server
        |
        | proxy resolves and connects to target
        v
Internet service
~~~

In the proxy path, the container still must resolve the proxy's hostname and connect to the proxy address/port. With HTTPS CONNECT, the proxy usually establishes a tunnel to the target server; DNS resolution for the target hostname may happen on the proxy side. Exact behavior depends on the proxy protocol and client.

Proxy and DNS solve two different problems:

- **Proxy** controls where the application sends outbound requests and may perform authentication, URL filtering, logging, and access control.
- **DNS** translates hostnames to IP addresses and provides internal name resolution.

Configuring only a proxy will not fix a failure to resolve the proxy's own hostname. Configuring only DNS will not bypass a firewall or policy mandating proxy usage.

## 2. Distinguishing Docker Daemon, Build, and Container Runtime Proxies

This is the most common source of confusion. There are three distinct proxy contexts:

| Context | When is it used? | Common configuration |
|---|---|---|
| **Docker daemon** | Daemon pulls/pushes images, accesses registries, or fetches engine resources | Docker Desktop settings, daemon proxy config, or dockerd service environment |
| **Image build** | Dockerfile RUN instructions download packages or call external services | BuildKit predefined proxy build args or Docker CLI proxy config |
| **Process inside container** | Running application calls APIs, fetches data, or connects through proxy | HTTP_PROXY, HTTPS_PROXY, ALL_PROXY, NO_PROXY in container environment |

Registry login and image pulls go through the Docker daemon/registry client path. Setting HTTP_PROXY inside a container does not configure the proxy for the daemon. Conversely, configuring the daemon proxy does not guarantee applications inside containers receive proxy environment variables.

Identify which component is originating the request before editing configuration. For example:

- **docker pull** fails while fetching an image: check the daemon proxy and host/daemon DNS.
- **docker build** fails on RUN apt-get or npm install: check the build proxy and DNS used by build steps.
- Container is running, yet the application fails to call an API: check container proxy environment, DNS, and container networking.

## 3. Configuring a Proxy for the Docker Daemon

The Docker daemon needs a proxy when the daemon itself must reach registries or external resources. Configuration depends on the platform:

- Docker Desktop: configure proxy under Settings/Resources/Proxies according to your Desktop version.
- Docker Engine running as a Linux service: configure proxy for the daemon via supported config or the service manager environment.
- Custom setups: use the OS service management mechanism and verify the daemon actually receives the configuration variables.

On Docker Engine supporting proxy settings in daemon.json, you can declare:

~~~json
{
  "proxies": {
    "http-proxy": "http://proxy.example.internal:3128",
    "https-proxy": "http://proxy.example.internal:3128",
    "no-proxy": "localhost,127.0.0.1,.example.internal"
  }
}
~~~

This is configuration for the daemon, not the default environment of every application inside containers. Check Docker Engine version documentation and existing configuration before editing daemon.json; the JSON file must be valid and must not overwrite other fields in use.

An alternative on Linux is supplying environment variables to the dockerd service via a systemd drop-in:

~~~ini
[Service]
Environment="HTTP_PROXY=http://proxy.example.internal:3128"
Environment="HTTPS_PROXY=http://proxy.example.internal:3128"
Environment="NO_PROXY=localhost,127.0.0.1,.example.internal"
~~~

After changing service configuration, reload systemd and restart the Docker daemon per host administration procedures. Restarting the daemon can disrupt running workloads; perform it during an appropriate maintenance window.

Inspect daemon status:

~~~bash
docker info
~~~

Some versions display proxy information under the Client or Server section of the output. Do not treat the presence of environment variables in your current shell as proof that dockerd received the config; the daemon is a separate process/service.

## 4. Configuring a Proxy for Build Commands

When a Dockerfile runs package downloads—such as apt, apk, npm, pip, Maven, or Go modules—the RUN step needs proxy settings. Docker BuildKit supports predefined proxy build arguments such as:

- HTTP_PROXY
- HTTPS_PROXY
- FTP_PROXY
- ALL_PROXY
- NO_PROXY
- http_proxy, https_proxy, ftp_proxy, all_proxy, no_proxy

You can pass values at build time:

~~~bash
docker buildx build \
  --build-arg HTTP_PROXY=http://proxy.example.internal:3128 \
  --build-arg HTTPS_PROXY=http://proxy.example.internal:3128 \
  --build-arg NO_PROXY=localhost,127.0.0.1,.example.internal \
  --progress=plain \
  -t app:1.0 .
~~~

Predefined proxy args receive special handling from BuildKit and by default are excluded from image history or cache keys in the usual way. Avoid declaring them as ARG in the Dockerfile without a clear reason, as placing proxy args inside the build definition can alter how they appear in history/cache and leak information.

Docker CLI also supports proxy configuration in config.json to supply proxy args automatically for builds. This is convenient on developer machines, though its scope must be understood and not confused with the daemon proxy.

Example Dockerfile installing packages:

~~~dockerfile
FROM alpine:3.20
RUN apk add --no-cache curl
~~~

The build command passes the proxy via build args. Do not hardcode proxy addresses into the Dockerfile when the same image is built across multiple environments with different proxies.

If builds run on a remote builder, confirm the builder can reach the proxy and that the proxy hostname resolves from the builder's environment. A proxy reachable on your laptop does not automatically guarantee a remote builder can reach that address.

## 5. Configuring a Proxy for Applications Inside Containers

Applications typically read standard environment variables for proxy settings:

- HTTP_PROXY / http_proxy: proxy for HTTP.
- HTTPS_PROXY / https_proxy: proxy for HTTPS.
- ALL_PROXY / all_proxy: default proxy for clients supporting this variable, commonly used with SOCKS.
- NO_PROXY / no_proxy: list of hostnames, domains, or addresses that bypass the proxy.

Example running a container:

~~~bash
docker run -d --name api-client \
  -e HTTP_PROXY=http://proxy.example.internal:3128 \
  -e HTTPS_PROXY=http://proxy.example.internal:3128 \
  -e NO_PROXY=localhost,127.0.0.1,.example.internal \
  my-api:1.0
~~~

The proxy value must be an address reachable from the container. If the proxy runs on the host machine, do not default to 127.0.0.1:3128: the loopback address inside a container points to that container itself, not the host.

With Docker Desktop, hostname **host.docker.internal** is normally provided for containers to reach services on the host:

~~~bash
docker run --rm \
  -e HTTPS_PROXY=http://host.docker.internal:3128 \
  curlimages/curl:latest \
  https://example.com
~~~

On Linux Docker Engine, adding a host-gateway mapping may be required:

~~~bash
docker run --rm \
  --add-host=host.docker.internal:host-gateway \
  -e HTTPS_PROXY=http://host.docker.internal:3128 \
  curlimages/curl:latest \
  https://example.com
~~~

This mapping resolves only the host gateway name; the proxy must still listen on an interface the container can reach. If the proxy binds only to host 127.0.0.1, the container cannot reach it via the gateway.

## 6. Using NO_PROXY Properly

NO_PROXY lists destinations that clients should not send through the proxy. Example:

~~~text
NO_PROXY=localhost,127.0.0.1,.example.internal,10.20.0.0/16
~~~

The list can include:

- localhost and loopback.
- Internal domains requiring direct access.
- Service names or hostnames inside Docker networks.
- IP addresses of internal services.
- CIDR subnets if supported by the client/library.

NO_PROXY formatting is not identical across all languages and HTTP clients. Some clients recognize domain suffixes starting with a dot, while others handle wildcards or CIDRs differently. Consult documentation for the library in use and test a representative hostname.

If NO_PROXY is missing entries, requests to an internal database or a Docker Compose service name may be routed to the proxy. The proxy usually has no knowledge of names existing only inside Docker networks, causing DNS or connection errors. If NO_PROXY is overly broad, requests may go out directly and bypass proxy policies. Keep the internal exclusion list accurately scoped.

When a client sees both uppercase and lowercase variables, precedence rules can depend on implementation. To prevent conflicts, set matching variables consistently and avoid declaring two differing values.

## 7. Storing Proxy Settings in Docker CLI config.json

The Docker CLI supports a **proxies** section in config.json to supply default proxy variables for containers and builds. Example:

~~~json
{
  "proxies": {
    "default": {
      "httpProxy": "http://proxy.example.internal:3128",
      "httpsProxy": "http://proxy.example.internal:3128",
      "noProxy": "localhost,127.0.0.1,.example.internal"
    }
  }
}
~~~

When creating containers or running builds with this configuration, the Docker CLI can supply the corresponding proxy variables to workloads automatically. This is a client configuration, typically located in the user's Docker directory, and does not configure the Docker daemon's outbound proxy.

Notes:

- The setting can affect multiple containers/builds run by the same user.
- Proxy values containing usernames/passwords become sensitive data in config.json; protect the file and prefer secure credential delivery mechanisms.
- Never commit config.json to a repository.
- Verify the Docker CLI uses the intended DOCKER_CONFIG.
- You can override proxy settings per container via environment variables when needed.

For project-level configuration, Docker Compose makes proxy settings explicit per service instead of relying entirely on a developer's personal config.

## 8. Configuring Proxies in Docker Compose

In Compose, pass proxy variables into a service's environment:

~~~yaml
services:
  api:
    image: my-api:1.0
    environment:
      HTTP_PROXY: http://proxy.example.internal:3128
      HTTPS_PROXY: http://proxy.example.internal:3128
      NO_PROXY: localhost,127.0.0.1,db,redis,.example.internal
    depends_on:
      - db
      - redis
  db:
    image: postgres:16
  redis:
    image: redis:7
~~~

Here, the API uses the proxy for Internet requests while bypassing the proxy when connecting to internal services db and redis. If the proxy requires credentials, do not write passwords directly into a committed Compose file; use a secret manager or an appropriate credential mechanism for your application and deployment environment.

Compose can also configure dedicated DNS for a service:

~~~yaml
services:
  api:
    image: my-api:1.0
    dns:
      - 10.20.0.53
      - 10.20.0.54
    dns_search:
      - example.internal
    dns_opt:
      - timeout:2
      - attempts:3
~~~

Proxy environment fields and DNS network config serve separate purposes. DNS is not a proxy variable, and a proxy does not replace a container's DNS resolver.

## 9. Configuring DNS at the Container Level

Docker lets you specify resolvers per container with these options:

- **--dns:** DNS server address.
- **--dns-search:** Domain search suffix.
- **--dns-option:** Resolver options such as timeout or attempts.

Example:

~~~bash
docker run -d --name internal-client \
  --dns 10.20.0.53 \
  --dns 10.20.0.54 \
  --dns-search example.internal \
  --dns-option timeout:2 \
  --dns-option attempts:3 \
  my-client:1.0
~~~

The DNS addresses must be reachable from the container's network namespace. If the DNS server accepts queries only from specific subnets, allow the Docker subnet or configure appropriate routing.

Inspect the resolver file inside the container:

~~~bash
docker exec internal-client cat /etc/resolv.conf
~~~

This file shows the nameservers, search domains, and options received by the container. Its contents may be generated or managed by Docker according to network mode; avoid editing it directly inside the container since changes can be overwritten when the container is recreated.

With certain network modes or specialized configurations, the resolver behaves differently. Inspect the actual network mode and resolv.conf file rather than assuming every container uses the same nameserver.

## 10. Configuring Default DNS for the Docker Daemon

If many containers need the same internal DNS resolver, default DNS can be configured at the Docker daemon level. On Linux Docker Engine, daemon.json settings can include:

~~~json
{
  "dns": ["10.20.0.53", "10.20.0.54"],
  "dns-search": ["example.internal"],
  "dns-opts": ["timeout:2", "attempts:3"]
}
~~~

These are example daemon configuration fields. Before applying, check the current daemon.json and Docker Engine version documentation. After editing, restart the daemon per operational procedures; newly created containers will receive the updated defaults. Per-container `--dns` options override the daemon defaults.

On Docker Desktop, networking and DNS configuration may depend on the virtualization layer and Desktop settings. DNS changes on the host do not always reflect immediately in every running container; inspect /etc/resolv.conf inside containers and recreate when necessary.

## 11. Embedded DNS on User-Defined Networks

Containers on a user-defined bridge usually use Docker's embedded DNS at address **127.0.0.11** inside their network namespace. This resolver handles container name and network alias resolution within the network and forwards external queries to appropriate upstream DNS servers.

Model:

~~~text
Container app
    |
    | query service name / Internet hostname
    v
127.0.0.11 (Docker embedded DNS)
    |
    +---- container name/alias on network -> endpoint IP
    |
    +---- external query -> upstream resolver
~~~

Thus, viewing /etc/resolv.conf on a user-defined bridge commonly shows nameserver 127.0.0.11 instead of the internal DNS server directly. This is normal behavior. Daemon-level or per-container upstream DNS configuration still affects how external queries are forwarded.

On the default bridge, name resolution differs from user-defined bridges. Do not expect container names to resolve automatically like service names on a user-defined bridge.

## 12. DNS on Hosts Using systemd-resolved

Some Linux hosts use systemd-resolved and point /etc/resolv.conf to a local stub resolver such as 127.0.0.53. That loopback address is meaningful only inside the host's network namespace. If a container directly receives nameserver 127.0.0.53, the container queries its own loopback and fails to find the resolver running on the host.

Docker Engine can detect certain stub configurations and select upstream resolvers, though behavior depends on how /etc/resolv.conf is linked, the Docker version, and host setup. When containers cannot resolve names:

1. Check /etc/resolv.conf on the host.
2. Check /etc/resolv.conf inside the container.
3. Verify whether the nameserver inside the container is reachable from the network namespace.
4. Configure a reachable DNS server via daemon.json or `--dns` if needed.
5. Check firewall rules for UDP/TCP port 53 and routing to the resolver.

Do not mechanically copy 127.0.0.53 from the host into a container's `--dns` option.

## 13. DNS Search Domains and Internal Name Resolution

A search domain lets the resolver append suffixes when an application queries a short hostname. Example:

~~~text
search example.internal
~~~

If an application queries **artifact**, the resolver may try **artifact.example.internal** according to OS search rules.

You can configure it:

~~~bash
docker run --rm \
  --dns 10.20.0.53 \
  --dns-search example.internal \
  alpine:3.20 \
  cat /etc/resolv.conf
~~~

Search suffixes can increase query volume or cause short hostnames to resolve to unintended domains. For critical services, use explicit FQDNs in application configuration whenever possible.

On a Docker Compose user-defined network, service names are handled by Docker DNS within the network. Corporate search domains usually serve internal names outside Docker and do not replace Compose DNS service discovery.

## 14. How DNS, Proxy, and NO_PROXY Work Together

When an application calls a URL, the HTTP client typically parses the URL, selects a proxy by scheme, checks whether the request matches NO_PROXY, and then performs DNS resolution and connection according to client behavior.

Example:

~~~text
HTTPS_PROXY=http://proxy.example.internal:3128
NO_PROXY=localhost,127.0.0.1,db,.example.internal
~~~

- Calling https://public.example.com: the client sends the request via the proxy.
- Calling https://service.example.internal: the client bypasses the proxy if the library recognizes that suffix in NO_PROXY.
- Calling http://db: the client connects directly to service db on the Docker network if DNS and network membership allow.
- To use the proxy, the container still needs to resolve and connect to proxy.example.internal.

If the proxy hostname fails to resolve, inspect DNS first. If the proxy resolves but the TCP connection times out, inspect routes, firewalls, and the proxy listener. If the proxy connection succeeds yet the target request is rejected, inspect proxy authentication, policies, and allowlists.

With SOCKS proxies, some clients distinguish local vs. remote DNS resolution. A URI like socks5h normally instructs the proxy to resolve the destination hostname; socks5 may cause the client to resolve locally. Check documentation for your client library, as support and behavior vary across libraries.

## 15. Authenticated Proxies and TLS Certificates

A proxy may require a username/password or token. A proxy URI can include credentials:

~~~text
http://username:password@proxy.example.internal:3128
~~~

This is an illustrative format; never write URIs containing secrets directly into Dockerfiles, Compose files committed to Git, command lines, or logs. Special characters in usernames/passwords may require URL-encoding; prefer using a secret manager or application-specific credential mechanisms where supported.

In environments with TLS-inspecting proxies, the proxy may re-sign certificates using an internal CA. Containers must trust that CA if applications validate certificates of proxied services.

You can install a CA into the image's trust store according to the OS:

~~~dockerfile
FROM alpine:3.20
RUN apk add --no-cache ca-certificates
COPY company-proxy-ca.crt /usr/local/share/ca-certificates/company-proxy-ca.crt
RUN update-ca-certificates
~~~

Paths and CA update commands differ across Alpine, Debian/Ubuntu, RHEL, and minimal images. Only include organization-verified CAs in images and rotate them according to certificate policy.

Do not disable TLS verification or use insecure flags to hide trust-chain errors in production. That undermines server authentication and can expose credentials to theft.

## 16. Configuring Proxies for Common Package Managers and Tools

Many tools honor standard proxy variables, while some require dedicated configuration:

| Tool | Common configuration |
|---|---|
| curl | HTTP_PROXY, HTTPS_PROXY, ALL_PROXY, NO_PROXY, or proxy flags |
| wget | http_proxy, https_proxy, no_proxy |
| npm | Proxy variables or npm config settings |
| pip | HTTP_PROXY/HTTPS_PROXY or proxy flags |
| apt | Acquire::http::Proxy and Acquire::https::Proxy settings |
| Git | http.proxy or proxy environment variables |
| Maven | Proxy configuration in settings.xml |
| Go | HTTP_PROXY/HTTPS_PROXY and NO_PROXY for module fetching |

Example configuring Git in a build step:

~~~bash
git config --global http.proxy "$HTTP_PROXY"
~~~

Add tool-specific configuration only when a tool does not read environment variables automatically or has special requirements. Avoid leaving proxy credentials in config files copied into the final image.

With apt, you can use a temporary configuration file during a build stage and remove it after installing packages. If proxy details contain secrets, use secret mounts and ensure commands do not leak secrets into layers or logs.

## 17. Layered Proxy and DNS Troubleshooting

When a container cannot reach the Internet, avoid changing proxy and DNS settings simultaneously. Inspect step by step to isolate the failing layer:

### Step 1: Check the Application's Environment

~~~bash
docker exec app env | grep -i proxy
~~~

Do not print this to public logs if proxy URIs contain usernames/passwords. Print variable names only or mask values when sharing output.

### Step 2: Check the Resolver

~~~bash
docker exec app cat /etc/resolv.conf
~~~

Confirm nameservers and search domains look reasonable. On a user-defined bridge, 127.0.0.11 is normal embedded DNS.

### Step 3: Check Hostname Resolution

If the image includes getent:

~~~bash
docker exec app getent hosts proxy.example.internal
~~~

If tools are missing, run a diagnostic container on the same network using an image with appropriate DNS utilities. Do not permanently install diagnostic tools in production images for one-off checks.

### Step 4: Check TCP Connectivity to the Proxy

~~~bash
docker exec app sh -c 'nc -vz proxy.example.internal 3128'
~~~

Requires nc inside the image. If DNS succeeds while TCP fails, check the proxy address, listener, routing, and firewall.

### Step 5: Test an HTTP/HTTPS Request Through the Proxy

~~~bash
docker exec app curl -v https://example.com
~~~

Read the verbose output to separate proxy resolution failures, TCP connection issues, proxy authentication, CONNECT tunnels, and TLS certificate errors. Redact sensitive info before sharing output.

### Step 6: Compare with a Non-Proxied Request

Only test bypassing the proxy if network policy allows and the test target is safe:

~~~bash
docker exec app curl --noproxy '*' -v https://example.com
~~~

If direct requests succeed while proxied requests fail, focus on proxy URL, authentication, NO_PROXY, and proxy policy. If both fail, inspect DNS, routing, firewalls, or the host's outbound connectivity.

## 18. Common Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Could not resolve proxy | DNS cannot resolve the proxy hostname | Check resolver and proxy hostname |
| Connection timed out to proxy | Wrong IP/port, firewall, or disallowed route | Check TCP reachability and network policy |
| Connection refused | Proxy host is reachable, but nothing listens on that port | Check proxy service and port |
| 407 Proxy Authentication Required | Missing or wrong credentials | Check token/user/password and auth scheme |
| Certificate signed by unknown authority | Container lacks proxy CA or wrong CA chain | Install verified CA in trust store |
| Internal service names sent to proxy | NO_PROXY missing internal hostnames/service domains | Add matching internal service names/domains |
| Docker pull ignores proxy set in container | Proxy configured at wrong layer | Configure proxy on the Docker daemon |
| Build RUN has no Internet access | Build step lacks proxy or builder cannot reach proxy | Pass build args, check BuildKit builder and DNS |
| Host resolves names, container does not | Container receives unreachable resolver or blocked network | Check container resolv.conf, --dns, and firewall |
| DNS query timeout | UDP/TCP 53 blocked or resolver unresponsive | Check routing, firewall, and resolver |
| Only some domains resolve wrong | Inappropriate search suffix or split DNS | Use FQDNs and check upstream DNS policy |

## 19. Compose Deployment Example with Proxy and Internal DNS

Example where an API needs to call the Internet through a proxy while connecting to a database by service name:

~~~yaml
services:
  api:
    image: my-api:1.0
    environment:
      HTTP_PROXY: http://proxy.example.internal:3128
      HTTPS_PROXY: http://proxy.example.internal:3128
      NO_PROXY: localhost,127.0.0.1,db,.example.internal
    dns:
      - 10.20.0.53
    dns_search:
      - example.internal
    networks:
      - app-net
    depends_on:
      - db
  db:
    image: postgres:16
    networks:
      - app-net
  proxy:
    image: company-proxy:1.0
    networks:
      - app-net

networks:
  app-net:
    driver: bridge
~~~

In practice, if the proxy is a service on the same Compose network, the API can use hostname **proxy** instead of an external hostname. Ensure the proxy service listens on the right port and can forward requests outward. If the proxy is external corporate infrastructure, use the provided hostname/IP and ensure DNS resolvers can resolve it.

If the proxy requires credentials, supply them through a secret manager or appropriate secret mechanism; avoid putting passwords directly in Compose files tracked in source control. The DNS setting on the api service works only when resolver 10.20.0.53 is reachable from the container's network.

## 20. Checklist Before Deploying Containers in a Proxied Network

Before building or running applications, confirm:

- Identified whether requests originate from the Docker daemon, a build step, or a runtime process.
- Proxy server hostname and port are reachable from the exact environment making requests.
- Daemon proxy is configured separately if pulling/pushing images requires a proxy.
- BuildKit receives appropriate proxy args when RUN downloads dependencies.
- Container runtime receives HTTP_PROXY/HTTPS_PROXY/ALL_PROXY if the application requires a proxy.
- NO_PROXY covers loopback and internal services/domains needing direct access.
- Container DNS resolver is reachable and resolves the proxy hostname.
- DNS search domains do not unintentionally alter name resolution.
- Docker embedded DNS on user-defined networks works for service discovery.
- Firewalls allow traffic to the proxy and DNS resolvers.
- Internal CAs are verified and installed in the right trust store if the proxy inspects TLS.
- Proxy credentials are supplied via a secret manager and never appear in images, source code, or logs.
- Tested proxied requests, direct internal requests bypassing the proxy, and layered error logs.

## Conclusion

Containers accessing the Internet can go directly through bridge/NAT or send requests via a proxy. Configure the exact layer where traffic originates: Docker daemon for image pulls/pushes, BuildKit for build steps, and container environment variables for runtime applications. DNS must resolve the proxy hostname, internal service names, and required domains; on a user-defined bridge, Docker embedded DNS typically appears at 127.0.0.11. Use NO_PROXY to keep internal traffic on the right path, protect credentials, install verified internal CAs when required, and diagnose environment variables, resolvers, TCP reachability, proxy authentication, and TLS in sequence. Separating these layers enables systematic network troubleshooting and consistent outbound policies.
