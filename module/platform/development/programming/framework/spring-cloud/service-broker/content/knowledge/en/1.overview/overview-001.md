# Spring Cloud Service Broker and the Spring Cloud Open Service Broker Project

## Overview

When an application platform needs to provide databases, message queues, caches, or other infrastructure services to applications, that platform needs a consistent way to discover services, request resource creation, obtain connection details, and release resources when they are no longer in use. A **service broker** handles orchestrating this lifecycle through an interface that the platform can call.

In the Spring ecosystem, **Spring Cloud Open Service Broker** is the project name that provides the programming model for building a service broker with Java and Spring. The phrase **Spring Cloud Service Broker** in the topic title describes the domain and the broker application being built; when referring to the project that supports implementation according to the Open Service Broker API specification, the documentation uses the full name Spring Cloud Open Service Broker.

The `SPRING_CLOUD_SERVICE_BROKER` module focuses on building a broker according to the **Open Service Broker API**: publishing a catalog and service plans, and handling requests to provision, update, deprovision, and bind resources. Throughout the learning path, developers also need to understand how to persist state, handle asynchronous operations, ensure idempotency, protect credentials, and connect the broker to platforms such as Cloud Foundry or Kubernetes environments with compatible integration components.

## What Problem Does a Service Broker Solve?

Suppose a development team needs to provision PostgreSQL for multiple applications. If every platform had to know how to call PostgreSQL's specific API, create a database, create a user, grant permissions, retrieve passwords, and delete resources, that logic would be duplicated across many places. Each service also has its own interface and workflow, making automation, access control, and lifecycle management difficult.

A service broker places a communication layer with a clear contract between the platform and the service-providing system:

- The platform asks the broker which services and service plans are available.
- A user or deployment pipeline selects a service along with a plan.
- The platform sends a request to create a service instance; the broker translates the request into the appropriate operations on the backing system.
- When an application needs to connect, the platform requests a binding and receives connection details.
- When the application stops using the service, the platform requests to remove the binding or deprovision the service instance.

As a result, the platform only needs to understand a common protocol. The broker is responsible for translating those requests into concrete actions on PostgreSQL, Redis, Kafka, or an internally operated service.

The broker typically manages the control plane of the service—that is, creating, configuring, tracking, and deprovisioning resources. The application consuming the service still connects directly to the endpoint of the corresponding database, queue, or system; business data traffic does not necessarily pass through the broker.

## Open Service Broker API and the Role of the Spring Project

**Open Service Broker API (OSB API)** is an HTTP/REST contract through which a platform and a service broker communicate. The contract defines how a broker publishes its catalog and how a platform requests lifecycle operations. The API uses resources and identifiers such as service, plan, service instance, and binding.

OSB API defines the protocol; it does not prescribe which SQL statements a broker must use to create a database, which cloud provider it must call, or which type of database it must use to store state. Those decisions belong to the broker implementation.

Spring Cloud Open Service Broker brings this contract into a Spring application. Instead of building the entire HTTP layer, payload mapping, and individual protocol rules from scratch, developers use the project's abstractions to implement the broker's business behavior. The application still needs to provide the actual logic: validating requests, calling the resource management system, storing state, and returning results compliant with the OSB API lifecycle.

We can distinguish three concepts as follows:

| Concept | Role |
|---|---|
| Open Service Broker API | Communication specification between the platform and the broker. |
| Spring Cloud Open Service Broker | Project in the Spring ecosystem that supports building applications compliant with that specification. |
| Deployed service broker | A concrete application combining the framework with logic for managing one or more backing services. |

Therefore, Spring Cloud Open Service Broker is not a database, a cloud platform, or a hosted PostgreSQL/Kafka service. It is a programming framework for development teams to build their own broker application.

## Core Concepts in the Catalog

The catalog is the directory of services that the broker provides. Each service has a stable identifier, a display name, a description, and one or more plans.

| Component | Meaning | Example |
|---|---|---|
| Service | A type of service that the broker can manage. | PostgreSQL, Redis, Kafka. |
| Plan | A configuration or service tier of a service. | Small-capacity PostgreSQL, high-performance PostgreSQL. |
| Service instance | A specific resource created for a service and plan. | A PostgreSQL cluster dedicated to the `orders` application. |
| Binding | A link that allows an application to use a service instance, usually accompanied by connection details. | Database, username, password, and endpoint. |

A condensed catalog example:

```json
{
  "services": [
    {
      "id": "service-postgresql",
      "name": "postgresql",
      "description": "Managed PostgreSQL database service",
      "bindable": true,
      "plans": [
        {
          "id": "plan-small",
          "name": "small",
          "description": "Plan for small workloads"
        },
        {
          "id": "plan-standard",
          "name": "standard",
          "description": "Plan for standard workloads"
        }
      ]
    }
  ]
}
```

This is an illustrative example of the structure and meaning of a catalog, not a complete catalog for a deployment environment. The `id` values must remain stable across broker restarts and updates. The platform uses these identifiers in subsequent requests, so you should not generate new random IDs each time the catalog is returned.

The `bindable` property indicates whether the service supports binding. Some services may only be provisioned without providing connection details through the binding model. A plan represents a configuration option that users can choose; the broker needs to validate the plan and accompanying parameters before creating resources.

## Lifecycle Managed by the Broker

The OSB API standardizes the main operations in the service lifecycle. The endpoints below illustrate common request groups; payload details and response conditions must conform to the OSB API version that the broker declares support for.

| Operation Group | Typical Endpoint | Purpose |
|---|---|---|
| Catalog discovery | `GET /v2/catalog` | The platform retrieves the list of services and plans. |
| Provision | `PUT /v2/service_instances/{instance_id}` | Creates a service instance for the selected service and plan. |
| Update | `PATCH /v2/service_instances/{instance_id}` | Changes configuration or plan when the service supports updates. |
| Deprovision | `DELETE /v2/service_instances/{instance_id}` | Releases the provisioned resource. |
| Bind | `PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id}` | Creates a binding and provides information for the application to connect. |
| Unbind | `DELETE /v2/service_instances/{instance_id}/service_bindings/{binding_id}` | Removes the binding and revokes the corresponding connection details. |
| Operation tracking | `GET /v2/service_instances/{instance_id}/last_operation` | Allows the platform to check the status of an asynchronous operation. |

The `instance_id` and `binding_id` identifiers passed by the platform help the broker identify resources across multiple calls. The broker needs to associate them with actual resources in the backing system and persist that relationship so it can handle update, binding, or deprovision requests later.

For example, when the platform requests to provision PostgreSQL, the broker may perform the following steps:

1. Validate the request and check `service_id`, `plan_id`, context, and parameters.
2. Check whether `instance_id` has already been processed to avoid creating duplicate resources.
3. Record the request and call the PostgreSQL management system to create a database or database cluster.
4. Save the mapping between `instance_id` and the created resource.
5. Return a result appropriate for whether the operation has completed or is still in progress.

When an application needs connection details, the platform sends a bind request. The broker checks whether the service instance exists and allows binding, creates the necessary credentials or access permissions, and returns the binding details according to the API contract. On unbind, the broker revokes the corresponding access permissions. On deprovision, the broker releases the resources according to the service's policy.

## Synchronous and Asynchronous Processing

Not every operation completes quickly. Creating a database might take a few seconds, but creating a cluster, configuring networking, or initializing a service on remote infrastructure can take longer than an HTTP request should wait.

The OSB API supports an asynchronous model. When the platform allows asynchronous operations and the broker cannot complete immediately, the broker can return `202 Accepted` along with an operation identifier. The platform continues calling the `last_operation` endpoint to poll the status until the operation succeeds or fails.

A condensed example of the response when an operation is accepted:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "operation": "operation-123"
}
```

This response means the broker has accepted the operation; it does not mean the resource is ready yet. The broker must store operation state durably, update progress, and return consistent status when queried by the platform. If the operation fails, the broker must provide sufficient error information for the platform or operator to understand the issue without exposing secrets.

For synchronous operations, the broker only returns a success result after the corresponding work has completed according to the contract. Choosing between synchronous and asynchronous execution should be based on the platform's capabilities, the characteristics of the backing service, and the expected execution duration.

## Overall Architecture

A broker application built with Spring Cloud Open Service Broker typically has the following areas of responsibility:

- **Service-consuming platform:** calls the API to read the catalog and manage the lifecycle of service instances and bindings.
- **Spring broker application:** receives OSB API requests, validates inputs, orchestrates business logic, and produces responses.
- **State management layer:** stores resource identifiers, selected plans, bindings, operation statuses, and results needed to handle retries.
- **Adapter or integration layer:** translates business requests into calls to cloud APIs, database management systems, Kubernetes operators, or internal services.
- **Backing system:** where resources are actually created, configured, granted permissions, and deprovisioned.

```mermaid
flowchart LR
    P["Platform: Cloud Foundry or integration system"]
    B["Spring broker application\nSpring Cloud Open Service Broker"]
    S[("Broker state store")]
    A["Adapter / integration layer"]
    I["Backing infrastructure and services\nPostgreSQL, Redis, Kafka..."]

    P -->|"OSB API over HTTPS"| B
    B <--> S
    B --> A
    A -->|"Provision, update, bind, deprovision"| I
    I -->|"Result and resource identifier"| A
    B -->|"Catalog, status, binding details"| P
```

Spring Cloud Open Service Broker handles integrating the protocol into the Spring application. The specific structure of the state layer, adapters, and backing systems depends on the services the development team wants to provide. For a small broker, these parts can live in the same application; in a large environment, they can be separated into distinct components.

## Technical Requirements to Consider

### Durable State Management

The broker must know which service instances exist, which service and plan each belongs to, what identifier the backing resource has, which bindings are active, and what state the latest operation is in. This data should not be kept only in the memory of a single process because the application may restart or run multiple replicas.

Durable state enables the broker to handle subsequent requests, reconcile results with the backing system, and recover from failures. Storage design also needs to define clearly when a request is recorded, when state is updated, and how to handle cases where an infrastructure call succeeds but the broker fails to persist the result.

### Idempotency and Retries

A platform may resend a request when a connection is dropped or no response is received. The broker needs to design operations so that receiving the same request again does not create unintended duplicate resources. Service instance and binding IDs are an important part of identifying requests; the broker must look up state before performing a creation action.

Idempotency must also be considered when calling backing systems. If the broker sends a command to create a database, times out, and retries, it must have a way to determine whether the database was already created. Depending on the provider's API, this can be handled using an idempotency key, a deterministic resource name, or a reconciliation step before recreating.

### Security

The broker is an intermediary that can create resources and issue access credentials, so it is necessary to authenticate the platform calling the API, use TLS connections, and restrict the permissions of the account the broker uses to operate on infrastructure. Sensitive parameters and binding details must be protected during storage, transmission, and display in logs. The broker also needs to verify permissions and the validity of each request before modifying resources.

### Platform Integration

Cloud Foundry can use a service broker to publish services on the marketplace and orchestrate provision, bind, unbind, and deprovision for applications. The broker needs to be registered and configured with the appropriate endpoint and credentials for the platform.

In a Kubernetes environment, the OSB API can be used when there is a compatible service catalog component, controller, or adapter acting as the platform calling the broker. Kubernetes core itself does not automatically turn every application into an OSB API client; the deployment team needs to clearly identify the integration component, how service instances map to Kubernetes resources, and the corresponding lifecycle management mechanism.

## Learning Scope of the Module

The subsequent sections of the module progress from the protocol and broker structure to implementing each operation. Learners will cover in turn:

1. Spring application structure and how to initialize a broker.
2. Open Service Broker API, catalog, services, and plans.
3. Input parameters and the workflow for provisioning, fetching, updating, and deprovisioning.
4. Binding and the binding lifecycle.
5. State persistence, handling asynchronous operations, and ensuring idempotency.
6. Infrastructure integration, framework extension, and standardizing errors and responses.
7. Security, Cloud Foundry/Kubernetes integration, testing, deployment, monitoring, and troubleshooting.

Upon completing the module, learners will be able to explain the place of Spring Cloud Open Service Broker in the architecture, read the message flow between the platform and the broker, and know how to structure a broker application capable of managing resource lifecycles safely and recoverably.
