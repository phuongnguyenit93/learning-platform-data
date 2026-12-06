# Accessing the UI Using Port-Forward in a Lab

## Lesson Objectives

After this lesson, you will be able to open the Argo CD UI on a local port using `kubectl port-forward`, explain port mapping, log into a lab installation, and distinguish connection, TLS, and authentication errors from Application operational errors.

This lesson belongs to the **Installation** chapter of the `DEVOPS_ARGO_CD` module. Examples use context `kind-argocd-lab`, namespace `argocd`, and the `argocd-server` Service of an install that includes API/UI. Substitute these names if your environment uses a different setup.

## 1. What Need Does Port-Forward Solve?

In a lab, you need UI access without necessarily setting up an ingress, external domain name, or LoadBalancer. `kubectl port-forward` creates a forwarding tunnel from a port on the command-running machine to a port on a selected Pod in the cluster. Argo CD recommends this method to reach the API server without exposing the Service externally. [Argo CD Getting Started](https://argo-cd.readthedocs.io/en/stable/getting_started/).

```mermaid
flowchart LR
    B[Browser: HTTPS 127.0.0.1:8080] --> L[kubectl listening on local port 8080]
    L --> API[Lab cluster Kubernetes API]
    API --> P[Selected argocd-server Pod]
    S[Service argocd-server: port 443] -.->|Used to resolve Pod and target port| P
```

This diagram is a logical model. When forwarding via a Service, `kubectl` picks a matching Pod and forwards to that Pod's port; this does not publish the Service as a public network endpoint. [kubectl port-forward reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_port-forward/).

Port-forward lives as long as its running process. Closing the terminal or stopping the command closes local access, while Argo CD and cluster applications continue running in their own state.

## 2. Prerequisites Before Opening the Port

You need:

- `kubectl` and a kubeconfig able to reach the cluster hosting Argo CD.
- The right context and namespace.
- An installation with the API server/UI; Argo CD Core does not provide the full Web UI.
- An existing `argocd-server` Service and healthy backing Pod.
- Permissions to read resources and open port-forward per cluster policy.
- A local port not already occupied by another process.

Verify context and resources:

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context kind-argocd-lab -n argocd get service argocd-server
kubectl --context kind-argocd-lab -n argocd get pods -l app.kubernetes.io/name=argocd-server
```

Labels in the example follow standard installations. If a chart or overlay changes labels, inspect the Service selector to identify matching Pods.

If using the standard Deployment name, wait for rollout completion:

```bash
kubectl --context kind-argocd-lab -n argocd rollout status deployment/argocd-server --timeout=180s
```

A failed wait command cannot be fixed by changing the local port. When Pods are unready, check events, logs, and installation resources first.

## 3. Opening Access on Loopback Only

In the first terminal, run:

```bash
kubectl --context kind-argocd-lab -n argocd port-forward --address 127.0.0.1 svc/argocd-server 8080:443
```

Breakdown of the command:

| Command Part | Meaning |
| --- | --- |
| `--context kind-argocd-lab` | Selects cluster from kubeconfig |
| `-n argocd` | Finds Service in the install namespace |
| `svc/argocd-server` | Uses the Service to resolve Pod and target port |
| `--address 127.0.0.1` | Listens on the IPv4 loopback address of the local machine |
| `8080:443` | Maps local port 8080 to Service port 443, then to the corresponding target port |

A Service can map port 443 to a different port number inside the Pod. Do not assume the container process necessarily listens directly on 443. [Port mapping by Service](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_port-forward/).

Example output:

```text
Forwarding from 127.0.0.1:8080 -> <resolved target port>
```

The number after the arrow depends on the Service/Pod config. What matters is that the local listener is active and the command keeps running. As the browser sends requests, the terminal may print connection handling messages.

Keep this terminal open. Use a second terminal for verification commands or credential retrieval.

## 4. Opening the Right URL and Understanding HTTPS

In a browser on the machine running the local listener, open:

```text
https://127.0.0.1:8080
```

The local port is 8080, yet the protocol remains HTTPS in this example. Port 8080 does not automatically imply plain HTTP.

In a default lab installation, Argo CD may use a self-signed certificate, causing the browser to display a trust or hostname warning. This is a TLS verification issue, distinct from failing to connect to the port. Argo CD supports custom TLS certificates; by default without full configuration it can use a self-signed cert. [TLS configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/tls/).

In a lab you control, verify this is the exact forward to your freshly installed instance and inspect the certificate details. You may accept a lab exception per environment policy or configure a trusted certificate properly. For shared organizational endpoints, configure trust and hostnames per managed policies.

Distinguish three layers:

```text
Can we connect to the local port?
              ↓
Does the browser accept TLS?
              ↓
Does Argo CD accept the login?
```

A certificate warning does not mean wrong password. Likewise, `Connection refused` has nothing to do with the `admin` account.

### If Port 8080 Is Already in Use

Stop the failed attempt and pick another local port:

```bash
kubectl --context kind-argocd-lab -n argocd port-forward --address 127.0.0.1 svc/argocd-server 8443:443
```

The URL becomes:

```text
https://127.0.0.1:8443
```

Only the left side changes; the right-side Service port stays 443. Do not keep opening the old URL and assume the new command failed.

## 5. Logging Into the Lab UI

On a fresh install using the default local admin account, the username is `admin`. The initial password is generated and stored in Secret `argocd-initial-admin-secret` in the install namespace. It can be read with the Argo CD CLI. [First Login](https://argo-cd.readthedocs.io/en/stable/getting_started/).

In the second terminal, using the exact Kubernetes context:

```bash
argocd admin initial-password --context kind-argocd-lab -n argocd
```

`--context` in this admin command is the kubeconfig context used to read from the cluster. It is not an Application name or destination cluster name. [initial-password reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_admin_initial-password/).

Steps in the UI:

1. Open the forwarded URL.
2. Confirm you reached the Argo CD login page.
3. Enter `admin` and the initial password for that exact instance.
4. Log in and inspect the Applications page or main navigation area.
5. Change the initial password via account settings or the CLI workflow; afterward, handle the initial password Secret per Argo CD guidance.

Passwords should be used solely for your administrative session. Never include them in screenshots, shared notes, or Git commits.

If the Secret does not exist, do not guess that the password is the Pod name or a common default. The account may have been preconfigured, rotated and deleted, local admin disabled, or SSO enabled. Check the actual installation type and account workflow.

The initial password is not a password reset mechanism. When account recovery is needed, follow the guide specific to your version and authentication model. [Admin password FAQ](https://argo-cd.readthedocs.io/en/stable/faq/).

## 6. Confirming You Reached the Right Instance

Opening a login page is not enough to know you are looking at the right lab cluster, especially with multiple terminal windows or multiple port-forwards.

Cross-check:

- Context and namespace in the port-forward command.
- Service/Pod pulled from the right management cluster.
- Local URL/port in the browser.
- Version and instance details displayed, if visible.
- Applications expected to exist in that instance.

In a brand-new lab with no Applications yet, an empty list is normal. An empty UI is not proof that the access path failed.

When Applications exist, read-only inspection suffices to confirm the observation path. There is no need to click Sync or create a production app just to test UI connectivity.

Also separate two targets:

```text
Cluster hosting argocd-server → where port-forward connects
Application destination       → where applications get delivered
```

Port-forwarding to the UI does not register external clusters or alter Application destinations.

## 7. Port-Forward Session Lifecycle

By `kubectl` design, if multiple matching Pods exist, one Pod is chosen. When that Pod terminates, the port-forward session ends and must be restarted to continue. [Port-forward session lifecycle](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_port-forward/).

This produces common behaviors:

| Event | Observed Result |
| --- | --- |
| Close terminal or press Ctrl+C | Local listener stops, browser cannot call API on that port |
| Laptop sleeps or loses path to Kubernetes API | Forwarding session may drop |
| Server Pod replaced during rollout | Session attached to old Pod may terminate |
| Service has multiple healthy replicas | Existing forward does not fail over automatically to another Pod |
| Re-run command successfully on same port | Refreshing the page resumes usage |

Stopping port-forward is not a logout command, does not stop controllers, and does not delete workloads. Already-loaded page content may remain visible, while subsequent requests fail once the tunnel disappears.

When finishing a lab session, log out of the UI if needed per account policy, then press Ctrl+C in the forward terminal. Do not delete the Service, Deployment, or namespace to close local access.

## 8. Loopback Belongs to the Machine Running the Command

`127.0.0.1` is the loopback address of the environment running the listener. If running `kubectl` inside a VM, remote host, container, or WSL, trace the path from the browser to that listener.

For example:

```text
kubectl runs on laptop      → browser on same laptop reaches loopback directly
kubectl runs on remote SSH  → laptop's 127.0.0.1 is not the remote host's listener
```

When using a remote host, establish an appropriate secondary tunnel or run `kubectl` on the machine with the browser. Do not switch to binding all interfaces just because you have not located the listener yet.

With WSL and desktop tools, cross-environment port forwarding depends on configuration. First verify where the command reports listening, where the browser runs, and whether the local port is actually reachable from that environment.

## 9. Diagnosing From Outside In

### 9.1. Cannot Create Local Listener

Symptom: command reports address already in use or cannot bind.

- Choose another local port such as 8443.
- Check if an older terminal is still holding the port.
- Confirm the bind address is valid for the command environment.

This happens before browser login; changing passwords will not resolve it.

### 9.2. Cannot Find Service or Pod

Inspect:

```bash
kubectl --context kind-argocd-lab -n argocd get services
kubectl --context kind-argocd-lab -n argocd get pods -o wide
kubectl --context kind-argocd-lab -n argocd describe service argocd-server
```

If the Service was renamed by a chart or release name, use the actual name. If the selector matches no Pods, fix the Service/workload config instead of retrying port-forward.

If Pods are Pending or unready:

```bash
kubectl --context kind-argocd-lab -n argocd get events --sort-by=.lastTimestamp
kubectl --context kind-argocd-lab -n argocd logs deployment/argocd-server --since=10m
```

Deployment names may vary by installation. With multiple replicas or containers, pick the relevant Pod/container to read complete logs.

### 9.3. Kubernetes Denies Port-Forward

If `Forbidden` is returned, check credentials and permissions on the relevant subresource:

```bash
kubectl --context kind-argocd-lab -n argocd auth can-i create pods/portforward
```

Port-forward permission is a Kubernetes permission, separate from Argo CD UI login permission. Someone allowed to open a tunnel may lack an app account; someone with an app account may lack tunnel permission.

### 9.4. Listener Exists, Browser Cannot Open Page

Check step by step:

1. Is the command still running or has it exited?
2. Does the browser use `https`, the right bind address, and the local port?
3. Are the browser and listener in the same reachable environment?
4. Does the terminal show errors connecting to the Pod?
5. Is the server using default lab TLS or customized for another topology?

If the installation altered TLS mode or base path, inspect the actual configuration. Example commands assume a standard lab flow, not every custom ingress/SSO setup.

### 9.5. Reached Login Page, Cannot Log In

The forwarding tunnel is likely working. Proceed to check username, password for that exact instance, local admin/SSO configuration, and authentication logs. Do not rebuild the cluster over an incorrect credential.

SSO may require registered hostnames and redirect URIs. Logging in locally over port-forward and testing SSO against a production URL are two different scenarios; an arbitrary loopback URL does not become a valid redirect URI automatically.

## 10. Quick Fault-Isolation Table

| Symptom | Layer to Check First |
| --- | --- |
| `address already in use` | Local ports and processes |
| `argocd-server` not found | Context, namespace, and Service name |
| Timed out waiting for Pod | Server workload health and Kubernetes events |
| `Forbidden` opening tunnel | Kubernetes RBAC |
| Browser reports connection failure | Listener, URL, host environment, and active forward session |
| Browser warns about certificate | TLS trust/hostname |
| UI rejects password | Argo CD account and authentication |
| SSO redirects to wrong address | External URL and identity provider config |
| UI loads, Application render fails | Source and repo-server, outside UI access path scope |
| UI loads, sync denied | Deployment policy/permissions, outside tunnel scope |

Port-forward does not alter Secrets, RBAC, sync policies, or Git contents. It simply provides a path to the selected endpoint.

## 11. Limitations of the Lab Method

Port-forward is suited for learning or controlled diagnostics. Sessions depend on a client process and a selected Pod, providing no persistent shared endpoint like an ingress or load balancer design.

It also does not fully represent production networking. A working UI over port-forward does not prove external DNS, ingress, certificate chains, or official endpoint SSO redirects are valid.

When moving to shared access, design domains, TLS, authentication, permissions, and availability per requirements. You do not need to solve all of those just to complete your first port-forward lab.

## 12. Verification Exercise

Run in your lab:

1. Verify context, namespace, Service, and server Pod.
2. Open a forward from `127.0.0.1:8080` to Service port 443.
3. Open the exact HTTPS URL and handle lab certificate trust per configuration.
4. Log in with the account prepared for the instance.
5. Confirm the UI displays the right instance without recording passwords in lesson notes.
6. Stop the forward with Ctrl+C and observe new requests failing on that port.
7. Restart the command on port 8443 and visit the corresponding URL.

Answer for yourself:

- Does `8443:443` alter the Service port in Kubernetes?
- Does stopping port-forward stop the controller from managing Applications?
- Why might having two server replicas still require restarting port-forward when the selected Pod exits?
- Why must certificate warnings and invalid passwords be resolved at two separate layers?

Hint: the left-side port is client-side; cluster resources and controllers remain active; a forward session binds to a single Pod; TLS happens before application account authentication.

You complete this lesson when you can open the UI for the right instance, understand the **local port → Service/server Pod** mapping, log in with an appropriate account, and stop/restart sessions without changing deployment configuration.
