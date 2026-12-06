# Distinguishing Application Deployment and Resource Provisioning

In a software system, bringing a service into operation typically requires two groups of work: preparing the infrastructure so the service has a place to run, and delivering an application version onto that environment. The two tasks are closely related, but they manage different objects. Distinguishing them helps define the right scope for Infrastructure as Code (IaC), divide responsibilities across teams, and design safe change workflows.

In the **DEVOPS_IAC_FUNDAMENTALS** module, IaC focuses on describing the desired infrastructure state, managing dependencies, state, and configuration drift so environments can be reproduced consistently. Therefore, it is necessary to clearly identify which part is infrastructure resource provisioning and which part is deploying software that uses that infrastructure.

## What is resource provisioning?

**Infrastructure provisioning** is the process of creating, updating, or destroying the resources an application needs to operate. These resources typically belong to a cloud provider, data center, or workload execution platform.

Examples of provisioned resources:

- Virtual networks, subnets, route tables, gateways, and firewall rules.
- Virtual machines, instance groups, Kubernetes clusters, and node groups.
- Managed databases, storage buckets, and volumes.
- Service accounts, roles, policies, and access permissions.
- Load balancers, DNS, IP addresses, and other platform components.

The output of provisioning is a set of existing resources with defined configurations and relationships. For example, an environment has a private network, subnets for applications, a Kubernetes cluster, a database, and a service identity. The application can use these resources once they are ready.

With IaC, operators describe the desired state using code or declarative configuration. The IaC tool compares that description with the state and actual environment, then proposes the required operations. A typical workflow is to review the change plan, assess the impact, and then apply. As a result, standing up a new environment or recreating an existing one becomes consistent and auditable.

## What is application deployment?

**Application deployment** is the process of delivering a built and packaged software version to a runtime environment, configuring how the software behaves, and confirming that the version can serve requests.

Common activities include:

- Fetching an artifact or image that has been built and tested.
- Delivering the image, package, or binary to the target environment.
- Updating the workload version, application configuration, and environment variables.
- Performing a rollout, checking readiness/health, and monitoring post-release errors.
- Rolling back to a previous version if the release fails to meet requirements.

For example, once the Kubernetes cluster and database are ready, the development team deploys the `orders-api:1.8.2` image, sets the replica count, configures the database connection, and monitors the rollout. This is application deployment because the primary change is the version and runtime configuration of the `orders-api` service.

Application deployment is typically tied to the software release lifecycle: build, test, release, monitor, and rollback. Releases may happen frequently while the underlying infrastructure remains unchanged.

## Comparing the two activities

| Aspect | Resource provisioning | Application deployment |
| --- | --- | --- |
| Primary target | Infrastructure and platform resources | Software version and workload |
| Question to answer | Which resources does the environment need and how are they configured? | Which version will run, with what configuration and release strategy? |
| Output | Networks, compute, storage, access permissions, runtime clusters, and endpoints | A service or application running a specific version |
| Common inputs | Architecture description, sizing, deployment region, policies, and environment parameters | Artifact/image, version, application configuration, and rollout strategy |
| Change cadence | Typically less frequent and may affect multiple workloads | Can occur frequently according to release cycles |
| Key checks | Create/update/delete plan, dependencies, permissions, cost, and configuration drift | Readiness, startup errors, compatibility, health checks, and release quality |
| Tracking mechanism | IaC tool state and resource status from the platform | Rollout status, revision, or workload status from the deployment platform |

The two groups of tasks can share an automation platform or appear together in a single CI/CD pipeline. However, their management goals remain distinct. A pipeline may both apply infrastructure changes and release an application, but it should clearly separate each stage and its transition conditions.

## Example: deploying a service to Kubernetes

Suppose a team needs to deploy the `orders-api` service to the production environment. The work can be divided into two layers.

**Infrastructure layer:** use IaC to create the network, subnets, access permissions, Kubernetes cluster, node groups, database, and required platform components. IaC code describes the desired configuration; the change plan shows which resources will be created, updated, or destroyed.

A simplified example of an infrastructure resource described in Terraform:

```hcl
resource "aws_s3_bucket" "order_uploads" {
  bucket_prefix = "order-uploads-"
}
```

The snippet above declares a storage bucket. It does not build or release the source code of `orders-api`; it creates a resource that the application can be granted permission to use.

**Application layer:** once the platform is ready, the team releases the service image onto the cluster. For example, a Kubernetes Deployment describes the image and number of replicas to run:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: registry.example.com/orders-api:1.8.2
          ports:
            - containerPort: 8080
```

This manifest describes the application workload to run. Kubernetes creates and maintains Pods according to the desired state. Changing the image from `1.8.2` to `1.8.3` is an application release change; changing node size or adding subnets is an infrastructure change.

In practice, the boundary can depend on how the system is organized. Kubernetes Deployment and Service are Kubernetes resource objects in the API sense, but in operational workflows they usually belong to the application workload deployment layer. Conversely, the Kubernetes cluster, nodes, networking, and foundational permissions usually belong to the infrastructure provisioning layer. Classify by management purpose, lifecycle owner, and impact of change rather than by object type name alone.

## Tools can overlap, yet purpose must stay clear

Some tools can perform multiple types of operations:

- Terraform, OpenTofu, or CloudFormation are commonly used to describe and provision infrastructure resources.
- Ansible can configure servers, install software, or execute some deployment steps.
- Helm and Kubernetes manifests are commonly used to install or update workloads on a Kubernetes cluster.
- CI/CD tools orchestrate build, test, provisioning, and deployment across workflow stages.

You should not classify an activity solely by tool name. For example, a pipeline running Terraform and then Helm is performing both groups of work. Similarly, Helm can create a Kubernetes Service or Ingress so the application can be reached; that does not turn releasing an application image into provisioning the infrastructure cluster.

When choosing tools and dividing responsibilities, determine:

1. Which object is being managed and who is responsible for that object's lifecycle?
2. Does the change affect a shared platform or only a single application?
3. Where is the desired state stored and verified? For example, Terraform state differs from a Helm release revision.
4. By what mechanism can changes be previewed, approved, and rolled back?

Clear separation helps avoid having multiple tools manage the same resource with conflicting descriptions. For instance, if Terraform and another process both modify the configuration of a security group manually, state and actual configuration can fall out of sync. You must designate a single owner for the desired configuration and define how other processes interact with it.

## Organizing a safe CI/CD workflow

A workflow can typically be organized in the following order:

1. **Validate IaC changes:** format and validate code, run appropriate tests, and generate a change plan.
2. **Review and provision:** inspect create, modify, and delete operations; evaluate dependencies, access permissions, and impact; approve and apply when needed.
3. **Prepare release:** build the artifact/image, run tests, and store a traceable version.
4. **Deploy application:** release the version to the environment, check rollout and health checks.
5. **Monitor and respond:** observe errors, load, and availability; roll back the application or make infrastructure changes according to the respective procedure.

Outputs from provisioning, such as a database endpoint or cluster name, can be passed to the application deployment step through an appropriate configuration and secrets management mechanism. Do not write passwords, tokens, or access keys directly into IaC code, manifests, or pipeline logs. Use a secret manager or the platform's identity provisioning mechanism, scoping permissions to the exact needs of each stage.

The two types of changes also require different risk assessments. Infrastructure changes can affect multiple services or cause data loss if a storage resource is accidentally deleted. Application changes can cause functional bugs or service disruption during rollout. Therefore, IaC plans must be reviewed before applying; application releases need testing, health checks, and a rollback plan.

## Common misconceptions

- **Installing an application on a VM is not the same as provisioning the VM.** Creating the VM, network, and disks is provisioning; installing packages, updating binaries, and starting services is application deployment or configuration.
- **Creating a Kubernetes Deployment is not the same as creating a Kubernetes cluster.** A Deployment manages workloads inside the cluster; the cluster, nodes, and underlying network are infrastructure.
- **Running in the same pipeline does not make two activities one.** A pipeline is an orchestration mechanism. It can contain multiple stages with distinct goals, permissions, and approval steps.
- **One tool can serve multiple purposes.** Look at the managed object and lifecycle to classify the work.
- **Finishing provisioning does not mean the application is ready.** Infrastructure may already exist while the application has not yet been released, lacks configuration, or has not passed health checks.

## Self-check

For each activity below, identify whether it is resource provisioning or application deployment:

| Activity | Classification | Reason |
| --- | --- | --- |
| Create a private subnet for production | Resource provisioning | Creates a network component of the environment |
| Increase `orders-api` replicas from 3 to 5 | Application deployment | Changes the number of workload instances for the service |
| Create a managed database | Resource provisioning | Creates a platform service for the application to use |
| Release image `orders-api:1.8.3` | Application deployment | Delivers a new software version into the runtime environment |
| Grant a role for a workload to access a bucket | Resource provisioning | Changes identity and permissions on the platform |
| Roll back a Helm release to a previous revision | Application deployment | Restores the released version of a workload |

When encountering an unclear operation, ask: **is this operation creating or changing the platform that the application uses, or delivering a software version to run on that platform?** The answer helps determine the IaC scope, where state is stored, who approves, and how results should be verified.
