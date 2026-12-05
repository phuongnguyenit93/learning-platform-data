# Resource Data Types and Errors Returned from the Kubernetes API

## Lesson Objectives

The Kubernetes API does not merely return a plain JSON string. Every resource has metadata, desired state, observed state, dedicated data types, and concurrency rules on updates. When using Kubernetes Java client, Fabric8, or the Spring Cloud Kubernetes integration layer, applications must understand the object model and error classification to avoid reading the wrong fields, retrying in the wrong situations, or clobbering updates from other controllers.

This lesson belongs to the **Kubernetes client** chapter of the **SPRING_CLOUD_KUBERNETES** module. The module covers integrating Spring applications with Kubernetes via DiscoveryClient, ConfigMap, Secret, Spring Cloud LoadBalancer, and Configuration Watcher, while practicing RBAC authorization, configuration updates, Pod health monitoring, and selecting only the Spring Cloud Kubernetes features truly needed for deployment.

After this lesson, you will be able to:

- Distinguish apiVersion, kind, metadata, spec, and status.
- Understand fields such as name, namespace, UID, resourceVersion, and generation.
- Distinguish objects, lists, watch events, status responses, and custom resources.
- Interpret common Kubernetes data types such as quantity, duration, selector, and condition.
- Classify errors by HTTP status code, reason, details, and causes.
- Design retries, conflict handling, watch reconnects, and safe logging in a Java client.

## 1. A Kubernetes Object Is a Data Contract

A Kubernetes resource is commonly represented in YAML for humans and JSON when API clients exchange it:

    apiVersion: apps/v1
    kind: Deployment
    metadata:
      name: order-service
      namespace: team-a
    spec:
      replicas: 2
    status:
      availableReplicas: 2

Main sections:

| Section | Role | Who Typically Writes It |
| --- | --- | --- |
| apiVersion | API group and schema version | Manifest author |
| kind | Resource type | Manifest author |
| metadata | Identity, scope, labels, and object history | Users and API Server |
| spec | Desired state | Users or higher-level controllers |
| status | Observed state | Controllers or Kubernetes |

Not every kind shares the same spec and status. A Pod has containerStatuses, a Deployment has replicas and conditions, a ConfigMap has data, while lower-level resources may have their own fields.

Clients must deserialize the right kind and apiVersion. Using a Deployment model to read a Service can fail, drop fields, or produce incorrect results.

## 2. apiVersion and kind

### 2.1. apiVersion

apiVersion combines an API group and a version, for example:

    v1
    apps/v1
    batch/v1
    rbac.authorization.k8s.io/v1

The core v1 group has no group prefix before a slash. apps/v1 belongs to the apps group. apiVersion affects API endpoints, schemas, fields, and versioning behavior.

Do not treat versions as simple sequence numbers. alpha, beta, and stable have different support policies; older resource versions can be deprecated or converted. Clients must use an API version supported by both the cluster and the library.

### 2.2. kind

kind describes the object type:

    Pod
    Service
    Deployment
    ConfigMap
    Secret
    Role
    CustomResourceDefinition

API paths and typed models are typically derived from group, version, kind, and plural resource name. A properly spelled kind whose resource endpoint is unsupported by the client can still fail.

### 2.3. Resource Name and kind Are Not Identical

A kind name is singular and typically PascalCase. API URLs usually use plural, lowercase resource names:

    kind: ConfigMap
    resource: configmaps

RBAC uses the resource name, not kind. That is why a rule to read configmaps must specify the plural resource name even though the manifest declares kind ConfigMap.

## 3. metadata: Identity and Scope

### 3.1. name and namespace

name identifies an object within its scope. For namespaced resources, the same name can exist in another namespace:

    order-service in team-a
    order-service in team-b

namespace is part of the identity when a client calls the API. Code that passes only name without namespace may read the wrong default context or fail to find the object.

Some cluster-scoped resources do not use a namespace, such as Node or ClusterRole. Clients must not pass a namespace to a cluster-scoped resource endpoint if the API does not support it.

### 3.2. generateName

generateName provides a prefix for the API Server to generate a unique name when creating an object. After creation, the object has a concrete name. Applications should never assume name equals generateName and must inspect the create response to learn the assigned name.

### 3.3. UID

UID is the unique identity of an object within the cluster. An object deleted and recreated with the same name gets a different UID. UID is useful for:

- identifying which object an event belongs to;
- distinguishing replacements;
- setting ownerReferences;
- avoiding reprocessing a deleted object.

Never use UID as a URL or service name for business clients. UID is technical metadata.

### 3.4. resourceVersion

resourceVersion represents the observed version of an object in storage or API semantics. It is used for:

- optimistic concurrency;
- list followed by watch from a specific point;
- detecting whether data has changed;
- controlling read consistency in certain requests.

resourceVersion is not an application version and should not be displayed as a release version. Clients must never increment or fabricate a resourceVersion; use the value returned by the API.

### 3.5. generation

generation typically changes when the object's desired spec changes. A controller may write observedGeneration into status to report which generation it has processed.

Conceptual example:

    metadata.generation: 4
    status.observedGeneration: 4

When the two values do not match yet, the controller may still be reconciling. Not every kind uses these two fields identically, so clients should read according to the resource's schema.

### 3.6. labels and annotations

Labels are used for selectors, grouping, and querying:

    app.kubernetes.io/name: order-service

Annotations store metadata not used for backend selection. Both are string-to-string maps. Clients must handle missing maps, absent keys, and long values.

Do not treat an annotation owned by a controller as a stable schema. Another controller may update or remove metadata during reconciliation.

### 3.7. ownerReferences

ownerReferences describe the object that owns a resource. A ReplicaSet typically owns Pods, and a Deployment owns ReplicaSets. When an owner is deleted, the garbage collector processes dependent objects according to the propagation policy.

If a client creates child resources, understand ownerReference and the owner's UID. Do not set an owner by name without UID. Never overwrite ownerReferences managed by another controller.

## 4. spec and status

### 4.1. spec Is Desired State

spec describes what the user or controller wants:

- how many replicas a Deployment wants;
- which image a Pod should run;
- which labels a Service selects;
- which keys a ConfigMap holds;
- which verbs a Role grants.

spec may undergo defaulting or normalization by the API Server. The object returned after creation may include extra fields omitted from the initial manifest.

### 4.2. status Is Observed State

status describes what a controller observes:

- whether a Pod is Ready;
- whether a Deployment has available replicas;
- whether a Job has completed;
- how far a custom controller has reconciled.

Applications should not edit a resource's status unless they are the controller owning that status. For custom resources, controllers are commonly given a separate status subresource to avoid conflicts with spec.

### 4.3. Conditions

A Condition typically contains:

    type
    status
    reason
    message
    lastTransitionTime
    observedGeneration

For example, type may be Available, Progressing, or Ready depending on the resource. Never check only `status == "True"` while ignoring type, reason, and observedGeneration.

A False condition can be a transient state during a rollout. Inspect the message, events, and timestamps before concluding a permanent failure.

## 5. Common Kubernetes Data Types

### 5.1. Strings and Enums

Many fields are strings that accept only a constrained set of values, such as protocol HTTP, TCP, or policy types. Clients should not assume every string is arbitrary.

When encountering an unknown enum value, code should fail safely: preserve the value for observability, log the field name, and avoid dropping the object during deserialization if the library permits.

### 5.2. Booleans and Numbers

replicas, port, failureThreshold, or timeout are numeric, yet their bounds and units differ. A number valid in JSON can still violate Kubernetes semantics.

Examples:

- port is a TCP/UDP port number;
- periodSeconds is in seconds;
- replicas is a Pod count;
- a resource quantity is not a plain integer.

Clients should validate ranges at the domain layer if application logic depends on them.

### 5.3. Quantity

CPU and memory in Kubernetes commonly use quantity notation:

    cpu: 500m
    memory: 256Mi
    storage: 10Gi

500m CPU means half a CPU core by quantity convention, not 500 CPUs. Mi and Gi are binary units; M and G follow decimal conventions. Never parse quantities by stripping letters and parsing an integer.

Java clients should use the library's quantity parser or model instead of writing custom parsing logic:

- preserve the raw value when simply forwarding;
- parse using the library when comparing values;
- avoid rounding that alters meaning;
- check for overflow on large resources.

### 5.4. IntOrString

Some Kubernetes fields allow either an integer or a string, notably targetPort:

    targetPort: 8080

or:

    targetPort: http

Clients must handle both forms. Casting blindly to an integer fails on named ports. Treating everything as a plain string can break numeric comparisons.

### 5.5. Durations and Timestamps

Kubernetes has integer-second fields like periodSeconds and timestamp fields in standard date-time format. Do not mix absolute timestamps with relative durations.

When logging or comparing:

- parse timestamps with explicit timezones;
- use a monotonic clock for timeouts;
- do not use local machine time to infer event ordering if clocks can skew;
- keep raw values when needed for auditing.

### 5.6. Maps and Lists

The data field of ConfigMap and Secret is a key-value map. containers, ports, volumes, and conditions are lists. Fields may be absent, empty lists, or contain entries subject to validation.

Safe code distinguishes:

    field absent
    field present but null
    field present with empty list
    field present with elements

Never index the first element of a list without checking for null or empty.

## 6. List, WatchEvent, and Status Responses

### 6.1. List Response

When listing resources, the API typically returns a List object:

    apiVersion: v1
    kind: PodList
    metadata:
      resourceVersion: "12345"
    items:
      - metadata:
          name: order-service-a

List metadata includes a resourceVersion used as a reference point for watching or consistency. items can be empty even when the request succeeds.

Lists can use pagination via a continue token. Clients must not assume a single list call returns every resource in a large namespace.

### 6.2. Watch Events

Watches emit events with a type and an object:

    ADDED
    MODIFIED
    DELETED
    BOOKMARK
    ERROR

ADDED or MODIFIED does not mean an object is ready to serve traffic. Clients must inspect the object and relevant conditions. DELETED may require removing entries from cache. ERROR must be handled according to the Status object.

### 6.3. Status Response

API errors typically return an object of kind Status rather than a business resource:

    apiVersion: v1
    kind: Status
    status: Failure
    message: ...
    reason: Forbidden
    code: 403

Clients must not attempt to deserialize every response into a Deployment, Pod, or ConfigMap. Inspect the HTTP status code and content kind before mapping.

## 7. Structure of a Status Error

A Kubernetes API error typically includes these fields:

| Field | Meaning |
| --- | --- |
| status | Usually Failure when the request fails |
| message | Human-readable detailed description |
| reason | Reason category such as Forbidden, NotFound, or Conflict |
| code | HTTP status code |
| details | Resource, name, group, or retry information |
| causes | Sub-causes, especially useful for validation errors |

Clients should preserve code, reason, and resource context in domain exceptions. Message strings can vary across versions or admission plugins, so do not rely solely on full message matching for control flow.

For example, a single 422 code may include multiple causes for different fields. UIs or logs should surface causes safely, while retry policies should rely on classified error categories.

## 8. Classifying Errors by HTTP Status Code

### 8.1. 400 Bad Request

The request is malformed or has invalid parameters. Possible causes:

- invalid query parameters;
- unparseable JSON;
- wrong field type;
- invalid resource name or label selector syntax.

This usually requires fixing code or inputs rather than retrying the exact request. Clients should log the operation name, resource, and validation causes, never Secrets.

### 8.2. 401 Unauthorized

The API Server could not authenticate the caller's identity. Possible causes:

- missing or expired token;
- invalid certificate;
- misconfigured kubeconfig;
- client using credentials from another environment.

Immediate retries rarely help. Refresh credentials via an authorized mechanism or mark the integration unavailable. Never include tokens in exceptions.

### 8.3. 403 Forbidden

The identity was authenticated, but lacks permission to perform the operation. This is an RBAC or admission policy error to investigate:

- which ServiceAccount the Pod uses;
- which namespace;
- which resource and verb were denied;
- which subjects the RoleBinding targets;
- whether the client needs list/watch instead of just get.

Do not retry infinitely and do not grant cluster-admin as a shortcut.

### 8.4. 404 Not Found

The resource or endpoint does not exist. Common causes:

- wrong name;
- wrong namespace;
- resource was deleted;
- wrong API group/version;
- client calling an endpoint unsupported by the cluster.

In a controller, 404 when reading a dependent resource can be normal if the object was deleted. For business configuration reads, 404 may indicate misconfiguration. Distinguish expected absence from system errors.

### 8.5. 409 Conflict

The resource changed or the operation conflicts with current state. Conflicts commonly occur when:

- an update carries an outdated resourceVersion;
- two controllers edit the same object concurrently;
- a create collides with an existing name;
- finalizers or deletion are in progress.

Standard handling:

1. Read the latest object.
2. Merge your changes into owned fields.
3. Send a fresh update or patch.
4. Bound the number of retry attempts.

Never resend a full-object update from stale cache because it can overwrite changes from another controller.

### 8.6. 422 Unprocessable Entity

The server understood the request, but validation rejected the payload. causes usually identify the invalid fields:

- invalid selector;
- missing required field;
- invalid resource quantity;
- attempt to modify an immutable field;
- admission webhook rejected the object.

This requires fixing inputs or manifests. Retrying with the identical payload will continue failing.

### 8.7. 429 Too Many Requests

The API Server or an intermediary is rate-limiting requests. Clients should:

- respect Retry-After if returned;
- use exponential backoff with jitter;
- reduce polling frequency;
- use list-watch or caching when appropriate;
- bound concurrency;
- monitor request rates.

Synchronized retries without jitter can cause a thundering herd once the API recovers.

### 8.8. 500, 502, 503, and 504

These represent server or network-path errors:

- 500: internal server error;
- 502: gateway or proxy received an invalid response;
- 503: service temporarily unavailable;
- 504: gateway timeout.

These may be retried with backoff if the operation is idempotent and attempts are capped. For creates or patches with side effects, determine whether the server already processed the request before resending.

## 9. Validation Errors and Causes

When creating or updating an object, the response may identify the failing field:

    details:
      causes:
        - field: spec.template.spec.containers[0].image
          reason: FieldValueInvalid
          message: ...

Clients should map causes into structured error details:

    resource = Deployment
    namespace = team-a
    name = order-service
    field = spec.template.spec.containers[0].image
    reason = FieldValueInvalid

Do not return a generic "API call failed." Operators need to know which object, which field, and whether the request should be retried.

## 10. Deserialization Errors and Schema Compatibility

### 10.1. Unknown Fields

A cluster may return fields newer than the client's model. Depending on the serializer, unknown fields may be ignored or trigger errors. When upgrading a cluster or client:

- check unknown-field handling policies;
- test resources containing newer fields;
- avoid dropping fields during read-modify-write;
- use unstructured models when forward compatibility is required.

### 10.2. Nulls, Missing Fields, and Defaults

In JSON, an absent field, a null field, and an empty field can carry different meanings. The API Server may also inject defaults on create. Code must avoid:

- unboxing null into a primitive and throwing an exception;
- treating a null list as an empty list without understanding semantics;
- writing back null fields that accidentally clear values;
- ignoring defaults added by the server.

### 10.3. Typed vs. Unstructured

| Model | Advantages | Limitations |
| --- | --- | --- |
| Typed model | Compile-time checks, clear code, IDE support | Coupled to schema and version |
| Unstructured map | Flexible for CRDs and new fields | Easy to misspell paths, types, and nulls |
| Raw JSON | Full payload control | Lots of parsing and validation boilerplate |

Stable standard resources usually suit typed models. CRDs or controllers needing forward compatibility may benefit from unstructured models paired with explicit validation.

## 11. Conflicts and Optimistic Concurrency

In Kubernetes, multiple actors can update the same object:

    controller A
    controller B
    operator
    business client

If a client reads an object and later updates the entire object, resourceVersion may have changed in the meantime. The API returns Conflict to protect newer updates.

Safe strategy:

- own only your specific fields;
- use narrowly scoped patches;
- re-read before retrying;
- respect managedFields or field ownership if using server-side apply;
- cap retry attempts;
- emit conflict metrics.

Never retry infinitely. Repeated conflicts may indicate two controllers fighting over the same field.

## 12. Create, Update, Patch, and Apply

These operations are not interchangeable:

| Operation | Meaning | Primary Risk |
| --- | --- | --- |
| Create | Create a new object | Name collisions; retries can cause duplicates or conflicts |
| Update | Write full object guarded by resourceVersion | Easily overwrites fields written by other actors |
| Patch | Modify a partial subset | Wrong patch type or non-existent path |
| Apply | Declare field ownership and desired state | Field manager conflicts, ownership shifts |
| Delete | Delete an object | Controllers or GC may recreate or cascade-delete related objects |

Clients should pick the operation based on ownership. If you only need to change a single field you own, a narrow patch is usually safer than updating an entire stale cached object.

## 13. Watch Errors and Reconnects

A watch is not an eternal connection. Clients must handle:

- HTTP errors before the stream begins;
- ERROR events inside the stream;
- normal stream closure;
- timeouts;
- expired/too-old resource versions;
- network interruptions;
- duplicate or post-reconnect events.

High-level workflow:

    list resources
        -> store items and resourceVersion
        -> start watch from the right point
        -> process ADDED, MODIFIED, DELETED
        -> encounter error or disconnect
        -> resync via list
        -> open new watch

When a watch reports that the resource version is too old, the client must re-list rather than retrying the stale version. The cache must handle the gap between list and watch cleanly.

## 14. Errors in Spring Cloud Kubernetes Integrations

When a Spring integration reports an error, separate the layers:

| Error Layer | Example | Investigation |
| --- | --- | --- |
| Spring binding | property fails to bind | key name, data type, source precedence |
| Client HTTP | timeout, TLS | API endpoint, CA, network |
| Kubernetes API | 401, 403, 404 | ServiceAccount, RBAC, name, namespace |
| Integration | no instances or refresh did not run | module, provider, cache, watcher |
| Bean lifecycle | property changed but bean keeps old value | refresh scope, recreation, or rollout |

Do not collapse every exception into "Kubernetes unavailable." Preserve the cause chain in internal logs and map it to an operational message that omits Secrets.

For example, a ConfigMap get that succeeds while property binding fails is a Spring configuration error, not RBAC. Conversely, a missing property caused by a 403 response is a permission or identity error.

## 15. Custom Resource Data Types

CRDs define custom schemas and may have:

- a domain spec;
- controller-owned status;
- conditions;
- printer columns;
- multiple versions;
- a conversion webhook.

Typed clients only work conveniently when corresponding models exist. For dynamic CRDs, unstructured maps or generated models may fit better.

When working with CRDs:

1. Check group, version, plural name, and scope.
2. Confirm whether the resource is namespaced or cluster-scoped.
3. Inspect the OpenAPI schema.
4. Separate spec and status.
5. Track conditions and observedGeneration.
6. Never update status via the spec endpoint.

A 404 may mean the CRD is not installed or the client requested the wrong version, not necessarily that a specific object is missing.

## 16. Error Logging and Security

An API error log should capture sufficient context:

    operation=get
    resource=configmaps
    namespace=team-a
    name=order-service-config
    statusCode=403
    reason=Forbidden

Never log:

- bearer tokens;
- Secret data;
- full Authorization headers;
- payloads containing credentials;
- kubeconfig contents.

For validation errors, field paths are usually safe, though messages should still be checked so Secret values do not leak. For ConfigMap or Secret errors, log resource names and statuses, never data contents.

## 17. Capability and Error Matrix

When choosing a client, record both capabilities and error handling:

| Capability | Success | Key Errors | Retry? |
| --- | --- | --- | --- |
| Get ConfigMap | object or data | 403, 404, timeout | bounded on timeout; never on 403 |
| List Services | ServiceList | 403, 429 | backoff on 429 |
| Watch EndpointSlice | event stream | 410, disconnect | re-list and reconnect |
| Patch Deployment | updated object | 409, 422, 403 | re-read on 409; never on 422 |
| Read Secret | object | 403, 404 | never retry infinitely |
| Discovery refresh | instance list | stale cache, API error | fallback per design |

This matrix clarifies that a client does not just "support an API"; it also needs well-defined behavior when the API returns errors.

## 18. Common Misconceptions

**"If JSON returns a field, every client can read it."** Clients also depend on models, apiVersion, serializers, and resource scope.

**"resourceVersion is the application version."** It supports API consistency and concurrency, not application release versions.

**"404 is always a critical error."** In a controller, a deleted dependent object can be normal. For mandatory configuration, 404 should fail fast.

**"403 can be resolved by retrying."** 403 usually indicates missing RBAC. Fix the identity, namespace, resource, or verbs.

**"Updating the entire object is the safest approach."** Updating from a stale object can overwrite another controller's changes. Patching or read-merge-update may be more appropriate.

**"A watch is a stream that never needs recreating."** Watches can close, expire resource versions, or disconnect. Clients must reconnect and resync.

**"Quantity is just a number."** CPU and memory have suffixes, scales, and specific units. Use a proper parser.

**"Status is where the application tells Kubernetes what to do."** spec is desired state; status is observed state written by controllers.

## 19. Kubernetes API Response Handling Checklist

### Before Calling

- [ ] Know group, version, kind, and plural resource name.
- [ ] Know whether the resource is namespaced or cluster-scoped.
- [ ] Configure timeouts and concurrency limits.
- [ ] Ensure the ServiceAccount has the right permissions.

### On Success

- [ ] Deserialize into the proper object or List type.
- [ ] Check whether the object exists or the list is empty.
- [ ] Retain resourceVersion if needed for watch or concurrency.
- [ ] Do not assume a newly created object is already Ready.

### On Error

- [ ] Preserve HTTP code, reason, message, and causes.
- [ ] Distinguish expected absence, validation, permission, and transient failures.
- [ ] Do not endlessly retry identical 400, 401, 403, or 422 requests.
- [ ] Use backoff for 429 and eligible network errors.
- [ ] Handle 409 with bounded re-read and merge.
- [ ] Never log tokens, Secrets, or sensitive payloads.

### When Using Watch

- [ ] Handle ADDED, MODIFIED, DELETED, and ERROR.
- [ ] Resync when resourceVersion becomes too old.
- [ ] Reconnect after disconnects.
- [ ] Bound cache age and emit staleness metrics.

## 20. Self-Check Questions

**Question 1: How do spec and status differ?**

spec is the desired state declared by users or higher-level controllers. status is the observed state updated by Kubernetes or controllers.

**Question 2: What is resourceVersion used for?**

It supports consistency, optimistic concurrency, and linking lists to watches. It is not an image or application release version.

**Question 3: Why does targetPort use IntOrString?**

Because targetPort can be either a port number such as 8080 or a port name such as http. Clients must handle both forms.

**Question 4: How do 403 and 404 differ?**

403 means the identity was authenticated but lacks permission to perform the operation. 404 means the resource or endpoint was not found in the requested scope, typically due to a wrong name, namespace, version, or deleted object.

**Question 5: When should Conflict be retried?**

When the client can read the latest object, merge the fields it owns, and resend within an attempt cap. Never retry full-object updates from stale objects because doing so can overwrite another actor's changes.

**Question 6: What should happen when a watch closes?**

Inspect the cause, resync via list if required, capture the appropriate resourceVersion, and open a new watch. Do not assume the cache still reflects the cluster.

**Question 7: Why might a Spring client receive a ConfigMap yet beans keep old values?**

Because receiving an event or updating a source is not enough; beans must support refresh or recreation. If bean lifecycles do not support it, a rollout or another propagation strategy is required.

## Conclusion

The Kubernetes API has a semantically rich object model: apiVersion, kind, metadata, spec, status, conditions, resourceVersion, generation, lists, and watch events all shape how clients must read and update resources. Understanding data types avoids errors when parsing quantities, nulls, IntOrString values, namespaces, and schema versions.

API errors must likewise be treated as structured data. HTTP codes, reasons, details, and causes indicate whether to fix inputs, fix RBAC, re-read to resolve conflicts, back off on rate limits, or reconnect a watch. When Java clients and Spring integrations preserve these semantics, DiscoveryClient, ConfigMap, Secret, LoadBalancer, and Configuration Watcher behave safely and observably.
