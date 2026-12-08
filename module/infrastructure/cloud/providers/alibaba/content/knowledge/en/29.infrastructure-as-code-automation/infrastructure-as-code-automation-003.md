# ROS Templates with Parameters, Outputs, and Dependencies

> **Chapter:** IaC and Automation  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Scope:** Creating and managing Alibaba Cloud infrastructure using Resource Orchestration Service (ROS), focusing on how to parameterize templates, export post-deployment values, and design dependency relationships between resources. Examples use VPC, vSwitch, and Security Group to build a network foundation for a Java/Spring Boot application on ECS or ACK.

## 1. Why Use ROS Templates?

When deploying an application onto Alibaba Cloud, a system may require accounts and RAM permissions, VPC/vSwitch, ECS, OSS, RDS, ACK containers, load balancers, and event integration services. If every resource is created manually in the console, development, staging, and production environments easily drift out of alignment: vSwitches with mismatched CIDRs, Security Groups exposing wrong ports, overly broad RAM permissions, or resources missing cost-allocation tags.

**Infrastructure as Code (IaC)** describes desired infrastructure state in files that can be version-controlled, peer-reviewed, validated, and applied repeatedly. **Alibaba Cloud Resource Orchestration Service (ROS)** lets you declare Alibaba Cloud resources in JSON/YAML templates and deploy them as **stacks**.

Inside a ROS template:

- **Parameters** turn a template into a reusable configuration across environments.
- **Resources** declare the resources and properties to provision.
- **Outputs** return useful details after stack deployment, such as VPC ID, vSwitch ID, or Security Group ID.
- **Ref / Fn::GetAtt** reference parameters or resource attributes and help ROS infer dependency relationships.
- **DependsOn** declares explicit ordering dependencies when additional wait conditions are required beyond implicit references.
- **Conditions, Mappings, Rules, Metadata** add branching, configuration lookup tables, parameter validation, and template presentation metadata.

This lesson dives into the first three sections along with the dependency graph so learners can read, author, and validate ROS templates independently.

### 1.1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish template, stack, logical ID, and physical resource ID.
2. Author parameters with data types, defaults, and input constraints.
3. Use `Ref`, `Fn::GetAtt`, and `Fn::Join` in a deployable template.
4. Explain implicit dependencies and explicit `DependsOn`.
5. Export `Outputs` to connect infrastructure with pipelines/applications without exposing secrets.
6. Create stacks, inspect events, update via change sets, and handle rollbacks.
7. Review security, RAM permissions, costs, and drift before promoting configurations to production.

## 2. Templates and Stacks Are Not the Same

| Concept | Explanation | Example |
|---|---|---|
| Template | YAML/JSON file describing desired resources and configuration | `network.yaml` |
| Stack | A single instantiation of a template in an account/region with concrete parameters | `checkout-network-dev` |
| Logical ID | Internal name of a resource inside the template | `AppVPC` |
| Physical ID | Identifier assigned by the cloud service to the real resource | `vpc-...` |
| Stack parameter | Value supplied when creating or updating a stack | `Environment=dev` |
| Stack output | Value returned by ROS after provisioning resources | `VpcId`, `VSwitchId` |
| Dependency graph | Graph showing which resource must finish before another starts | VPC → vSwitch |
| Change set | Preview of proposed changes before applying them to a stack | Adding an ingress rule |
| Drift | Actual resource state no longer matches stack-managed state | Editing a Security Group outside ROS |

A single template can instantiate multiple distinct stacks. ROS applies the template per **account, region, permissions, and parameters**; identical resource names or logical IDs across two stacks do not mean they point to the same physical resource.

~~~mermaid
flowchart LR
    G["Git: ROS YAML template"] --> P["Environment-specific Parameters"]
    P --> ROS["Alibaba Cloud ROS"]
    ROS --> DEV["Stack: checkout-dev"]
    ROS --> STG["Stack: checkout-staging"]
    ROS --> PROD["Stack: checkout-production"]
    DEV --> OUT1["Outputs: VpcId, VSwitchId, SG ID"]
    STG --> OUT2["Outputs: VpcId, VSwitchId, SG ID"]
    PROD --> OUT3["Outputs: VpcId, VSwitchId, SG ID"]
~~~

**Note:** This example only illustrates stack organization. Each environment should maintain appropriate access control and change history; never assume development and production may share the same RAM role or network.

## 3. General Structure of a ROS Template

A ROS template typically has the following structure:

~~~yaml
ROSTemplateFormatVersion: '2015-09-01'
Description: Brief description of the infrastructure to be created

Metadata: {}
Parameters: {}
Mappings: {}
Conditions: {}
Resources: {}
Outputs: {}
Rules: {}
~~~

**`ROSTemplateFormatVersion`** is a required field; the value used across current ROS documentation examples is **`2015-09-01`**. The remaining sections are optional depending on template requirements. In practice, you usually need **`Resources`** to provision infrastructure and **`Parameters`** plus **`Outputs`** to reuse templates and wire components together.

| Component | Function | Self-check question |
|---|---|---|
| `ROSTemplateFormatVersion` | Declares template syntax version | Does the template use the valid ROS format? |
| `Description` | Purpose, scope, and assumptions | Can reviewers understand what it creates? |
| `Parameters` | Accepts constrained input values | Is anything hardcoded that should vary by environment? |
| `Mappings` | Configuration lookup tables | Do we need to pick AMIs/images/sizes by region? |
| `Conditions` | Conditional resource creation | Should certain resources exist only in production? |
| `Resources` | Core resources and properties | Are dependencies declared properly? |
| `Outputs` | Post-deployment values | Are we exposing excessive or sensitive information? |
| `Rules` | Cross-parameter validation rules | Are there invalid parameter combinations to reject? |
| `Metadata` | Supplementary info such as parameter groups | Is the console experience clear enough? |

### 3.1. YAML and JSON

ROS supports both YAML and JSON. YAML is generally easier to read and review in longer templates, though sensitive to indentation and scalar typing. For example, CIDR blocks or port ranges should be quoted as strings when a resource property expects `String`:

~~~yaml
CidrBlock: '10.20.0.0/16'
PortRange: '8080/8080'
ROSTemplateFormatVersion: '2015-09-01'
~~~

In large templates, do not mix AWS CloudFormation intrinsic syntax with ROS without checking the documentation. Despite similar function names, **`ALIYUN::...` resource types**, properties, and update constraints are defined by ROS and Alibaba Cloud services.

## 4. Parameters: Template Inputs

### 4.1. What Problems Do Parameters Solve?

A multi-environment VPC template might require:

- **Environment:** `dev`, `staging`, or `prod`.
- **ZoneId:** an availability zone present in the chosen region.
- **VpcCidrBlock:** address range for the VPC.
- **VSwitchCidrBlock:** subnet range inside the VPC.
- **TrustedSourceCidr:** internal network source permitted to reach a service port.
- **InstanceType or ImageId:** if extending the template to create ECS instances.

Instead of editing the template directly for each environment, operators supply parameter values during stack creation or updates. This keeps code reviews focused on architecture while enforcing environment-specific policies through controlled inputs.

### 4.2. Common Parameter Attributes

| Attribute | Meaning | Example |
|---|---|---|
| `Type` | Data type | `String`, `Number`, `Boolean`, `CommaDelimitedList`, `Json` |
| `Default` | Fallback value if the caller omits it | `dev` |
| `AllowedValues` | Accepts only listed values | `dev`, `staging`, `prod` |
| `AllowedPattern` | Regex applied to `String` if supported by that parameter | Characters matching naming conventions |
| `MinLength` / `MaxLength` | `String` length bounds | 3 to 20 characters |
| `MinValue` / `MaxValue` | `Number` range bounds | 1 to 10 |
| `Label` | Display name in the UI | `Environment` |
| `Description` | Explains the meaning of the input | Availability zone ID |
| `ConstraintDescription` | Error message shown when validation fails | Must select an approved environment |
| `NoEcho` | Masks parameter value in supported ROS screens | `true` |
| `AssociationProperty` | Helps the UI pick ROS-supported resource IDs/attribute types | `ALIYUN::ECS::Instance::ZoneId` |

ROS documentation also provides parameter types linked to **OOS Parameter Store** and metadata for building parameter forms. Prefer parameter and secret management patterns compatible with your version and environment rather than over-engineering overly flexible parameter schemas.

~~~yaml
Parameters:
  Environment:
    Type: String
    Description: Target deployment environment
    Default: dev
    AllowedValues:
      - dev
      - staging
      - prod

  ZoneId:
    Type: String
    Description: Availability Zone in the selected region

  ReplicaCount:
    Type: Number
    Default: 2
    MinValue: 1
    MaxValue: 5
~~~

ROS validates declared constraints. However, `AllowedValues` on a CIDR does not replace real subnet validation, and a syntactically valid zone parameter is not guaranteed to support every resource or service being deployed.

### 4.3. `NoEcho` Is Not a Secrets Management System

Example:

~~~yaml
Parameters:
  TemporaryPassword:
    Type: String
    NoEcho: true
    MinLength: 12
    MaxLength: 64
~~~

**`NoEcho`** masks values in ROS-supported UI views or APIs that display parameters. It **does not guarantee** that a secret stays out of application logs, `UserData`, command lines, resource properties, CI artifacts, stack outputs, or external systems.

For RDS passwords, application credentials, API keys, and signing keys, use **Alibaba Cloud KMS/Secrets Manager or an approved secret mechanism**, grant least-privilege RAM permissions, and never expose secrets in `Outputs`. If a secret must be passed as a parameter, trace every place that value might surface across the entire lifecycle, including CI/CD command history.

## 5. Resources: Defining Physical Resources via Logical IDs

A resource typically has these components:

~~~yaml
Resources:
  AppVPC:
    Type: ALIYUN::ECS::VPC
    Properties:
      VpcName: checkout-dev-vpc
      CidrBlock: '10.20.0.0/16'
~~~

Here:

- **`AppVPC`** is the logical ID, stable inside the template; it is not the real VPC ID.
- **`ALIYUN::ECS::VPC`** is the ROS resource type; it does not mean you created an ECS instance.
- **`Properties`** is the set of attributes ROS passes to the target resource API.
- Once provisioned, the physical VPC receives an Alibaba Cloud-assigned ID such as **`vpc-...`**.

When adding a vSwitch, reference the created VPC:

~~~yaml
Resources:
  AppVPC:
    Type: ALIYUN::ECS::VPC
    Properties:
      CidrBlock: '10.20.0.0/16'

  AppVSwitch:
    Type: ALIYUN::ECS::VSwitch
    Properties:
      VpcId:
        Ref: AppVPC
      ZoneId: 'ap-southeast-1a'
      CidrBlock: '10.20.10.0/24'
~~~

**Note:** `ZoneId` above is illustrative only. In live deployments, choose a `ZoneId` supported in your account/region and confirm the vSwitch CIDR sits inside the VPC CIDR without overlapping existing subnets.

## 6. `Ref`: Referencing Parameters or Resources

**`Ref`** has two primary uses:

| Usage | Example | Returned value |
|---|---|---|
| Reference a parameter | `Ref: VpcCidrBlock` | The `VpcCidrBlock` value supplied by the caller |
| Reference a resource | `Ref: AppVPC` | The resource's `Ref` return value; for `ALIYUN::ECS::VPC`, the VPC ID |

Example:

~~~yaml
Parameters:
  VpcCidrBlock:
    Type: String
    Default: '10.20.0.0/16'

Resources:
  AppVPC:
    Type: ALIYUN::ECS::VPC
    Properties:
      CidrBlock:
        Ref: VpcCidrBlock

  AppVSwitch:
    Type: ALIYUN::ECS::VSwitch
    Properties:
      VpcId:
        Ref: AppVPC
      ZoneId: 'ap-southeast-1a'
      CidrBlock: '10.20.10.0/24'
~~~

Data flow:

~~~mermaid
flowchart LR
    P["Parameter VpcCidrBlock"] -->|"Ref → CIDR String"| V["AppVPC"]
    V -->|"Ref → VPC physical ID"| S["AppVSwitch.VpcId"]
~~~

**Do not confuse:** `Ref` on a resource is not guaranteed to return whichever attribute you expect across every resource type. Check the **Return values** section in the docs for that exact `ALIYUN::...` type; when you need another attribute, use **`Fn::GetAtt`**.

## 7. `Fn::GetAtt`: Retrieving Resource Attributes

While `Ref` returns a resource's default identifier/value, **`Fn::GetAtt`** retrieves a specific output attribute supported by that resource type.

Full YAML syntax:

~~~yaml
Fn::GetAtt:
  - AppVSwitch
  - VSwitchId
~~~

Example in `Outputs`:

~~~yaml
Outputs:
  VSwitchId:
    Description: ID of the created vSwitch
    Value:
      Fn::GetAtt:
        - AppVSwitch
        - VSwitchId
~~~

Exportable attributes vary by resource type. For example, **`ALIYUN::ECS::VPC`** supports outputs such as `VpcId`, while **`ALIYUN::ECS::SecurityGroup`** supports `SecurityGroupId`.

### 7.1. Comparing `Ref` and `Fn::GetAtt`

~~~yaml
Outputs:
  VpcIdViaRef:
    Value:
      Ref: AppVPC

  VpcIdViaGetAtt:
    Value:
      Fn::GetAtt:
        - AppVPC
        - VpcId
~~~

For **`ALIYUN::ECS::VPC`**, both forms return the VPC ID. Whenever you need attributes other than the default `Ref` value, you must specify an attribute name listed in that resource type's output documentation.

### 7.2. `Fn::Join` for Parameter-Driven Names

The **`Fn::Join`** function concatenates strings:

~~~yaml
VpcName:
  Fn::Join:
    - '-'
    - - checkout
      - Ref: Environment
      - vpc
~~~

If **`Environment = dev`**, `VpcName` becomes **`checkout-dev-vpc`**. This pattern works well for environment-scoped naming, though you must check length and character restrictions on the target resource. Never use display names in place of physical IDs when linking resources.

## 8. `Outputs`: The Stack's Result Interface

A stack often needs to return details so operators or CI/CD pipelines know which resources were provisioned:

~~~yaml
Outputs:
  VpcId:
    Description: VPC ID for network integration
    Value:
      Ref: AppVPC

  VSwitchId:
    Description: ID of the private vSwitch
    Value:
      Fn::GetAtt:
        - AppVSwitch
        - VSwitchId
~~~

### 8.1. What Are `Outputs` Used For?

- Passing `VpcId`/`VSwitchId` into subsequent ECS provisioning or application environment steps.
- Updating deployment metadata so pipelines know the Security Group ID.
- Recording resource IDs in operational runbooks or authorized inventory systems.
- Helping learners inspect stack results without looking up each resource manually.

**Important security note:** `Outputs` are not a secret store. Never output passwords, API keys, tokens, private keys, connection strings containing credentials, or full sensitive configurations. Even though resource names are not secrets, metadata can reveal internal topology; access to view stack outputs must still be controlled.

### 8.2. `Outputs` Do Not Automatically Link Two Stacks

Stack A exporting **`VpcId`** does not automatically grant Stack B permission to access or read that output. To share values, a pipeline can read the output via the ROS API/CLI and pass it as an input parameter to Stack B, or use a ROS-supported cross-stack reference mechanism within a verified design.

When designing cross-stack dependencies, specify:

1. The authoritative source of the value.
2. Who is permitted to read the value.
3. When the value is updated.
4. How the consumer stack handles replacement or deletion of the source stack.
5. Whether the source resource lifecycle must outlive the target resource.

## 9. Dependencies: How ROS Determines Provisioning Order

### 9.1. Implicit Dependencies via `Ref` and `Fn::GetAtt`

ROS builds dependency edges whenever one resource references another. For example:

~~~yaml
AppVSwitch:
  Type: ALIYUN::ECS::VSwitch
  Properties:
    VpcId:
      Ref: AppVPC
~~~

This is an **implicit dependency**: the vSwitch must wait for the VPC to exist so it can receive the VPC ID. You **do not need** to add `DependsOn: AppVPC` merely to repeat an existing relationship.

Likewise, calling `Fn::GetAtt` on another resource creates a dependency because ROS must provision the source resource before reading its attribute.

### 9.2. Explicit `DependsOn`

Use **`DependsOn`** when one resource must wait for another even though **no `Ref`/`Fn::GetAtt` relationship exists between them**.

~~~yaml
Resources:
  AppIngress:
    Type: ALIYUN::ECS::SecurityGroupIngress
    DependsOn:
      - AppVSwitch
    Properties:
      SecurityGroupId:
        Ref: AppSecurityGroup
      IpProtocol: tcp
      NicType: intranet
      PortRange: '8080/8080'
      SourceCidrIp: '10.20.10.0/24'
~~~

In this snippet:

- **`AppIngress` → `AppSecurityGroup`:** implicit dependency via **`Ref`**.
- **`AppIngress` → `AppVSwitch`:** explicit dependency via **`DependsOn`**.
- This sequencing requirement belongs to the illustrative template: waiting for the vSwitch before creating the ingress rule. At the API level, an ingress rule does not strictly require waiting for a vSwitch unless dictated by architecture, so this `DependsOn` can be dropped when there is no operational reason for it.

`DependsOn` accepts **a single logical ID or a list of logical IDs**. ROS waits for the listed resource(s) to finish provisioning before starting the dependent resource, subject to resource/provider semantics.

### 9.3. Dependency Graph

~~~mermaid
flowchart TD
    V["AppVPC"] --> S["AppVSwitch"]
    V --> SG["AppSecurityGroup"]
    SG --> I["AppIngress"]
    S -->|"Explicit DependsOn"| I
    I --> O["Outputs / Network ready for workloads"]
~~~

`AppVSwitch` and `AppSecurityGroup` both depend on `AppVPC` but not on each other, so ROS can schedule their creation in parallel when appropriate.

**Dependencies are not application readiness checks.** When ROS reports an ECS/ACK resource as provisioned, that does not verify Spring Boot has connected to RDS or passed API readiness. Warm-up tasks, migrations, health checks, and post-deploy verification require separate mechanisms.

### 9.4. Dependency Mistakes to Avoid

- **Cycles:** A `DependsOn` B and B `DependsOn` A. No valid ordering can be resolved.
- **Excessive `DependsOn`:** chaining every resource sequentially slows stack execution and adds unnecessary complexity.
- **Missing behavioral dependencies:** bootstrap commands require IAM roles/policies to be ready, yet the template omits that ordering.
- **Reading direction backward:** `B` having `DependsOn: A` means **A must finish before B**, not the reverse.
- **Referencing non-existent logical IDs:** causes validation or stack operation failures.
- **Conditional dependencies:** if the target of `DependsOn` has `Condition=False`, behavior follows ROS semantics—never assume `DependsOn` automatically skips the dependent resource.

According to ROS documentation, a `DependsOn` target evaluating to `Condition=False` **does not automatically prevent** the dependent resource from being created. If both resources should be created or skipped together per environment, apply matching **`Conditions`** to each relevant resource.

## 10. Complete Example: A Network Template for Java/Spring Boot

The following example provisions:

- One VPC.
- One vSwitch inside that VPC.
- One Security Group attached to the VPC.
- One ingress rule allowing TCP 8080 only from a chosen internal CIDR.
- Outputs for reuse when deploying ECS/ACK.

This is a **minimal network learning template**; it does not provision ECS/RDS/OSS or deploy Spring Boot. Learners must pick an **available `ZoneId` in their target region** and confirm CIDRs do not overlap other resources. Default Security Group rules and all effective rules must be audited before production use.

~~~yaml
ROSTemplateFormatVersion: '2015-09-01'
Description: >
  Basic network for a Java application on Alibaba Cloud:
  VPC, vSwitch, Security Group, and internal ingress.

Parameters:
  Environment:
    Type: String
    Description: Deployment environment name
    Default: dev
    AllowedValues:
      - dev
      - staging
      - prod

  ZoneId:
    Type: String
    Description: Available Zone ID in the selected region
    AssociationProperty: ALIYUN::ECS::Instance::ZoneId

  VpcCidrBlock:
    Type: String
    Description: IPv4 CIDR of the VPC
    Default: '10.20.0.0/16'

  VSwitchCidrBlock:
    Type: String
    Description: Subnet CIDR; must belong to the VPC CIDR
    Default: '10.20.10.0/24'

  TrustedSourceCidr:
    Type: String
    Description: Internal source CIDR allowed to reach TCP 8080
    Default: '10.20.10.0/24'

Resources:
  AppVPC:
    Type: ALIYUN::ECS::VPC
    Properties:
      VpcName:
        Fn::Join:
          - '-'
          - - checkout
            - Ref: Environment
            - vpc
      CidrBlock:
        Ref: VpcCidrBlock

  AppVSwitch:
    Type: ALIYUN::ECS::VSwitch
    Properties:
      VpcId:
        Ref: AppVPC
      ZoneId:
        Ref: ZoneId
      VSwitchName:
        Fn::Join:
          - '-'
          - - checkout
            - Ref: Environment
            - vsw
      CidrBlock:
        Ref: VSwitchCidrBlock

  AppSecurityGroup:
    Type: ALIYUN::ECS::SecurityGroup
    Properties:
      VpcId:
        Ref: AppVPC
      SecurityGroupName:
        Fn::Join:
          - '-'
          - - checkout
            - Ref: Environment
            - sg

  AppIngress:
    Type: ALIYUN::ECS::SecurityGroupIngress
    DependsOn:
      - AppVSwitch
    Properties:
      SecurityGroupId:
        Ref: AppSecurityGroup
      IpProtocol: tcp
      NicType: intranet
      PortRange: '8080/8080'
      SourceCidrIp:
        Ref: TrustedSourceCidr
      Policy: accept
      Priority: 1

Outputs:
  VpcId:
    Description: VPC ID of the environment
    Value:
      Ref: AppVPC

  VSwitchId:
    Description: vSwitch ID for workloads
    Value:
      Fn::GetAtt:
        - AppVSwitch
        - VSwitchId

  SecurityGroupId:
    Description: Security Group ID for workloads
    Value:
      Fn::GetAtt:
        - AppSecurityGroup
        - SecurityGroupId

  EnvironmentName:
    Description: Deployed environment
    Value:
      Ref: Environment
~~~

### 10.1. Parameter Breakdown

| Parameter | Type | Has default | Notes |
|---|---|---|---|
| `Environment` | `String` | `dev` | `AllowedValues` restricts to `dev`/`staging`/`prod` |
| `ZoneId` | `String` | No | Deployer must supply/choose a valid AZ |
| `VpcCidrBlock` | `String` | `10.20.0.0/16` | ROS does not automatically verify fit with external networks |
| `VSwitchCidrBlock` | `String` | `10.20.10.0/24` | Must be inside VPC CIDR and non-overlapping |
| `TrustedSourceCidr` | `String` | `10.20.10.0/24` | Authorized source only; verify network reachability |

**`TrustedSourceCidr` is a security-sensitive configuration input**, even though it is not a password. If an operator replaces it with **`0.0.0.0/0`**, the rule can expose access broadly. Add organizational IaC/policy checks to block unapproved configurations.

### 10.2. Dependency Relationships in This Example

| Resource | Must wait for | Mechanism |
|---|---|---|
| `AppVPC` | None | Root resource |
| `AppVSwitch` | `AppVPC` | `Ref: AppVPC` in `VpcId` |
| `AppSecurityGroup` | `AppVPC` | `Ref: AppVPC` in `VpcId` |
| `AppIngress` | `AppSecurityGroup` | `Ref: AppSecurityGroup` |
| `AppIngress` | `AppVSwitch` | Explicit `DependsOn` |

**Do not put `DependsOn` on `Outputs`:** `Outputs` read values from resources and are evaluated by ROS according to the stack lifecycle. If a referenced resource might be skipped due to a `Condition`, attach a matching `Condition` to the Output or use conditional output logic.

### 10.3. What This Template Does Not Do Yet

- Does not create an Internet-facing ALB, ECS instance, or ACK cluster.
- Does not connect the VPC to RDS, OSS, SLS, or external services.
- Does not configure egress, DNS, NAT, TLS, or application identities/RAM roles.
- Does not enforce Kubernetes `NetworkPolicy` between Pods in ACK; Security Groups do not replace Kubernetes `NetworkPolicy`.
- Does not guarantee only a single ingress rule exists: inspect default Security Group behavior and all effective rules.
- Does not verify Spring Boot listens on the expected port or passes liveness/readiness probes.
- Does not configure cost tags or budget accounts per organizational policy.

This is a safe starting point for learning ROS, not a drop-in production blueprint for every system.

## 11. Adding `Conditions` to Distinguish Dev and Production

A template may need an extra resource only in production, such as an additional auditing/monitoring component. ROS supports **`Conditions`** to control resource creation.

~~~yaml
Parameters:
  Environment:
    Type: String
    Default: dev
    AllowedValues:
      - dev
      - prod

Conditions:
  IsProduction:
    Fn::Equals:
      - Ref: Environment
      - prod
~~~

On the target resource:

~~~yaml
Resources:
  OptionalAuditResource:
    Type: ALIYUN::ECS::SecurityGroup
    Condition: IsProduction
    Properties:
      VpcId:
        Ref: AppVPC
      SecurityGroupName: prod-audit-sg
~~~

This is an **additive snippet**, not a standalone template file. It assumes **`AppVPC`** is already defined along with matching parameters/conditions; when merging into the complete template in Section 10, merge top-level keys rather than duplicating `Parameters` or `Resources`.

Key points:

- `Conditions` prevent duplicating entire templates just to include or omit one resource.
- If an Output references a conditional resource, attach a matching `Condition` to the Output or provide a conditional fallback value.
- A `DependsOn` pointing to a resource skipped by a `Condition` **does not automatically skip** the dependent resource; model conditions on every relevant resource.

## 12. Should `DependsOn` Be Used on Every Resource?

No. Rely on `Ref`/`Fn::GetAtt` whenever data references exist, and add `DependsOn` only when **explicit ordering is needed without a data reference**.

### 12.1. When `Ref` Alone Suffices

~~~yaml
AppSecurityGroup:
  Type: ALIYUN::ECS::SecurityGroup
  Properties:
    VpcId:
      Ref: AppVPC
~~~

Because the Security Group requires the VPC ID, the dependency is expressed naturally.

### 12.2. When `DependsOn` Makes Sense

For example, when a resource must wait for a network rule or permission resource to finish even without consuming its output:

~~~yaml
SomeDependentResource:
  Type: ALIYUN::ECS::Instance
  DependsOn:
    - AppIngress
  Properties:
    # Other ECS properties omitted in this illustrative snippet.
    VSwitchId:
      Ref: AppVSwitch
~~~

**This snippet explains dependencies, not a complete ECS definition.** Real usage requires `ImageId`, `InstanceType`, `SecurityGroupId`, and valid billing/resource properties. For `VSwitchId` alone, `Ref` already orders the ECS instance after the vSwitch; adding `DependsOn` for an ingress rule is only useful when the instance **must** wait for that rule to become active.

### 12.3. Beware of Readiness Dependencies Outside ROS

Some dependencies cannot be solved by `DependsOn` alone:

- Waiting for a Java application to register in service discovery or expose Actuator endpoints.
- Waiting for RDS schema migrations executed by an external pipeline.
- Waiting for rotated secrets to be picked up by running Pods.
- Waiting for ALB health checks and post-deploy SLOs to stabilize.

Use **health checks, init jobs, CI/CD gates, migration tooling, and monitoring**. ROS only manages resource states according to target APIs and resource-type semantics.

## 13. Validating Templates Before Stack Creation

A sound workflow combines multiple layers:

1. **Static review:** valid YAML, proper indentation, no duplicate keys, consistent logical IDs.
2. **ROS validation:** verify template structure and parameters using ROS validation tools.
3. **Resource compatibility:** verify `ALIYUN::...` types/properties, availability zones, quotas, and concrete parameter values.
4. **Security/IaC policy:** ensure Security Groups are not overly permissive, RAM permissions follow least privilege, and no secrets are hardcoded.
5. **Change review:** for updates to running stacks, inspect the change set for replacements, deletions, and modifications.
6. **Post-deployment verification:** confirm outputs, resource states, network reachability, and application readiness.

### 13.1. `ValidateTemplate`

Alibaba Cloud ROS provides the **`ValidateTemplate`** API, callable via console or an appropriately authorized Alibaba Cloud CLI. Example referencing a template uploaded to OSS that the principal can read:

~~~bash
aliyun ros ValidateTemplate \
  --RegionId ap-southeast-1 \
  --TemplateURL oss://your-template-bucket/ros/network.yaml
~~~

**This is Bash syntax with placeholders**: replace bucket/path, verify API/region support, and configure CLI credentials securely. You can also pass `TemplateBody` subject to API size/format limits. Never put API keys/AccessKeys directly in commands, and never upload templates containing secrets to public buckets.

**Limitation:** passing syntax validation does not guarantee sufficient quotas, valid creation permissions, in-place updatability, or working network routing. Always test in stack context before production rollout.

### 13.2. Pre-Deployment Checklist

| Item | Question |
|---|---|
| Scope | Correct account/region and environment? |
| Parameters | Valid values? Real `ZoneId`? Valid, non-overlapping CIDRs? |
| Types | Are resource types/attributes still supported? |
| Graph | Any dependency cycles or redundant `DependsOn`? |
| Security | Least-privilege SG, IAM, and storage policies? |
| Secrets | No passwords/keys in template, `Outputs`, or CI logs? |
| Cost | Any billable resources, quota risks, or idle cost if forgotten? |
| Ownership | Who creates, views, updates, and deletes the stack? |
| Rollback | If creation/update fails, what is deleted vs. retained? |
| Evidence | Are template version, stack ID, parameter set, and approval recorded? |

## 14. Creating a Stack, Reading Outputs, and Viewing Events

Typical workflow in the ROS console:

1. Select the target Alibaba Cloud account/region and open **Resource Orchestration Service (ROS)**.
2. Create a new template or open a saved one, load the YAML, and validate syntax.
3. Click **Create Stack** using that template.
4. Enter a clear stack name, e.g., **`checkout-network-dev`**.
5. Supply `Environment`, `ZoneId`, `VpcCidrBlock`, `VSwitchCidrBlock`, and `TrustedSourceCidr`.
6. Review RAM role settings, compliance prechecks (if supported), and stack options.
7. Confirm creation. ROS builds the execution plan from the dependency graph and provisions resources.
8. Monitor stack status, events, and resources; never assume success just because the create request was accepted.
9. After completion, open **Outputs** to retrieve `VpcId`/`VSwitchId`/`SecurityGroupId`.
10. Cross-check outputs against physical resources and verify effective Security Group rules.

Typical statuses such as **`CREATE_COMPLETE`**, **`CREATE_FAILED`**, **`ROLLBACK_COMPLETE`**, and their `UPDATE`/`DELETE` counterparts distinguish outcomes; verify exact status names against your current API/console version.

### 14.1. Who Consumes `Outputs`?

- Operators checking newly provisioned resource IDs.
- Downstream pipelines passing `VSwitchId` into ECS provisioning or service setup.
- Inventory systems or deployment records storing IDs for troubleshooting.
- Security reviewers auditing resource IDs, regions, and timestamps.

Never expose `Outputs` on public frontends or open documentation if they reveal internal topology, and never output credentials.

## 15. Updating Stacks with Change Sets

Once a stack is live, **do not edit Security Groups directly in the console while ignoring ROS** if those resources are stack-managed. Doing so introduces drift and breaks reproducibility.

Controlled update cycle:

~~~mermaid
flowchart LR
    A["Edit template or parameters"] --> B["Validate + code review"]
    B --> C["Create change set"]
    C --> D{"Review Add/Modify/Delete/Replace"}
    D -- "Unsafe" --> E["Revise and create new change set"]
    E --> C
    D -- "Approved" --> F["Approve"]
    F --> G["Execute change set"]
    G --> H["Inspect events + outputs + verify"]
~~~

A change set reveals the modifications ROS plans to perform **before execution**, allowing reviewers to see which resources will be added, modified, deleted, or replaced. It **does not guarantee** the update will succeed: quotas, RAM permissions, non-updatable properties, zone limits, or service failures can still break the update.

Steps:

1. Select a stack in an updatable state.
2. Create a change set from the new template/parameters.
3. Inspect the change list and check **replacement** risk—especially for RDS, OSS data, VPCs, and networking.
4. Confirm security, cost, and rollback plans are approved.
5. **Execute the change set** only after approval.
6. Monitor events and re-verify outputs, health, and application SLIs/metrics.
7. Record the template commit, change set ID, outcome, and timestamp.

**Operational note:** after executing one change set, other pending change sets on the same stack may be automatically invalidated/deleted by ROS because they no longer reflect the current state. If further changes are needed, create a new change set.

### 15.1. Do Not Rely on Rollback as a Data Guarantee

ROS may attempt rollback when an update fails, but not every change can restore data or service state intact. Specifically:

- Changes triggering **replacement** can create a new resource or lose old addresses/IDs.
- Deleting stateful resources depends on separate retention policies.
- DB migrations executed by pipelines outside ROS are not automatically rolled back by ROS.
- Network edits can disrupt live traffic even if the stack eventually reverts to its prior state.

Therefore maintain backups/restores, data protections, change reviews, and runbooks rather than relying solely on automatic rollback.

## 16. `DeletionPolicy`, Resource Lifecycle, and Cost

Critical resources should not be destroyed merely because a stack is accidentally deleted. ROS supports **`DeletionPolicy`** per resource type and documented semantics. Example:

~~~yaml
Resources:
  AppVPC:
    Type: ALIYUN::ECS::VPC
    DeletionPolicy: Retain
    Properties:
      CidrBlock: '10.20.0.0/16'
~~~

With **`Retain`**, ROS preserves the physical resource when the stack is deleted according to supported semantics. However, retained resources remain in your account, may require manual management, and **can continue incurring charges** if they or associated resources are billable.

Do not set `Retain` everywhere without an owner and decommissioning process; that creates orphaned resources. For RDS, OSS, and critical data, apply service-appropriate retention and backup policies. For VPC/vSwitch/SG, deletion is often blocked while dependent resources still exist; plan cleanup along the dependency graph rather than deleting blindly.

### 16.1. Estimating Template Cost

This network demo only includes VPC, vSwitch, Security Group, and an ingress rule; it provisions no paid ECS instances or databases as written. However, production stacks add NAT gateways, ALB, ECS, RDS, OSS, ACK, log services, and bandwidth. When expanding:

- Estimate costs per resource type and region.
- Apply `environment`/`project`/`owner`/`cost-center` tags where supported.
- Account for data transfer, storage, API requests, egress, and log retention charges.
- Schedule cleanup for lab stacks, but never auto-delete stacks holding important data.
- Monitor quotas and resource limits so stacks do not fail mid-provisioning.

## 17. Securing ROS Templates and CI/CD Workflows

### 17.1. Least Privilege

The account or RAM role running ROS needs permission to create/update only the scoped resource groups. Do not grant `AdministratorAccess` just so a basic network template can create a VPC, vSwitch, and Security Group. If ROS assumes a specified RAM role, audit its trust policy, operational permissions, and potential privilege-escalation paths.

### 17.2. Sensitive Data

- Never hardcode RAM AccessKeys, RDS passwords, private keys, or API tokens in `Parameters` defaults or `Properties`.
- Never export secrets through `Outputs`.
- Never commit credential files to Git, CI artifacts, or public template libraries.
- Use KMS/Secrets Manager or approved secret patterns for confidential values.
- Store change set and template artifacts with appropriate access controls and auditing.

### 17.3. Linting, Scanning, and Review

Sample pipeline:

~~~text
Commit template
  -> YAML parser / duplicate-key detection
  -> ROS ValidateTemplate
  -> security/IaC policy scan
  -> diff / approval
  -> create change set
  -> human review for production
  -> execute change set
  -> verify outputs/resources
  -> app health + monitoring
  -> store evidence
~~~

IaC policy checks can block overly broad Security Groups, missing tags, public buckets, or unencrypted databases when configured per organizational rules. Scan coverage depends on supported resource types and rule sets, so human architecture review remains essential.

### 17.4. Drift Detection

If an admin modifies a Security Group outside ROS, the template no longer reflects reality. ROS provides **drift detection** for supported resource types; know which resources are covered and which attributes fall outside coverage.

Workflow:

1. Detect drift or receive change events via ActionTrail/Cloud Config.
2. Identify who made the change, why, and its environmental impact.
3. Decide whether to revert to the baseline or update the template per an approved decision.
4. Run validation/change set if needed and apply the update.
5. Re-verify resources and functionality; archive evidence.

Never automatically remediate drift by overwriting production configurations during an active emergency incident without coordinating with on-call responders.

## 18. Common Errors

| Symptom | Common cause | Resolution |
|---|---|---|
| Template format error | YAML indentation, bad tags, duplicate keys | Parse YAML and run ROS `ValidateTemplate` |
| Stack fails creating vSwitch | Wrong `ZoneId`, CIDR outside VPC, overlapping subnet | Verify zone and CIDR design in the region |
| `Ref` returns unexpected value | Confused parameter/logical ID/resource return value | Check `Ref`/Return values docs for that resource |
| `Fn::GetAtt` reports invalid attribute | Unsupported attribute name | Check Return values for the exact `ALIYUN::...` type |
| Resource stuck or dependency failed | Cyclic `DependsOn` or source resource failed | Inspect events and graph; fix ordering |
| Overly broad SG rule | `TrustedSourceCidr` set to `0.0.0.0/0` | Run policy scans and verify allowed sources |
| Update replaces resource | Modified property does not support in-place updates | Review change set; plan backups and migration |
| Outputs missing expected values | Stack not complete, wrong logical ID/attribute | Inspect Resources, Events, and output definitions |
| CI script leaks credentials in logs | Inline CLI secrets | Switch to RAM roles/secret stores and log redaction |
| Deleted stack leaves resources behind | `DeletionPolicy: Retain` or lingering dependencies | Inspect retained resources and cleanup plan |
| Stack succeeds but app fails | ROS provisions infra only; app not ready | Check deployment, RDS, networking, and traces |
| Stack drifts from Git | Out-of-band console edits | Run drift detection and reviewed reconciliation |

## 19. Lab: Deploying a Network for a Java Application

**Problem:** An application team has a Spring Boot service targeting ECS or ACK in dev. They need a ROS stack creating a VPC, vSwitch, and Security Group opening port 8080 only to an approved internal network range.

### Step 1 — Select Parameters

Use these illustrative values, deploying only if your actual region and zone support them:

| Parameter | Sample Dev | Sample Staging |
|---|---|---|
| `Environment` | `dev` | `staging` |
| `ZoneId` | Pick valid AZ in ROS console | Pick another or same valid AZ per architecture |
| `VpcCidrBlock` | `10.20.0.0/16` | `10.30.0.0/16` |
| `VSwitchCidrBlock` | `10.20.10.0/24` | `10.30.10.0/24` |
| `TrustedSourceCidr` | `10.20.10.0/24` | `10.30.10.0/24` |

**Do not** deploy staging with `TrustedSourceCidr = 10.20.10.0/24` if real staging traffic originates from `10.30.10.0/24`, unless explicitly justified by the network architecture.

### Step 2 — Read the Template

Using the Section 10 example, identify:

- Which `Ref` expressions read parameters.
- Which `Ref` expressions read resource physical IDs.
- Which `Fn::GetAtt` expressions retrieve attributes.
- Which resource declares an explicit `DependsOn`.
- Which `Outputs` become available after stack creation.

### Step 3 — Validate

Check YAML syntax and run ROS `ValidateTemplate` in the target region. Verify Types/Properties of VPC, vSwitch, Security Group, and SecurityGroupIngress against current ROS documentation.

### Step 4 — Create the Lab Stack

Provision **`checkout-network-dev`** in an authorized lab account. Supply a valid `ZoneId` and non-conflicting CIDRs. Watch the Events and Resources tabs to observe provisioning order.

### Step 5 — Verify Outputs

After `CREATE_COMPLETE`, verify:

1. Output **`VpcId`** matches the real VPC ID.
2. Output **`VSwitchId`** matches the vSwitch inside that VPC.
3. Output **`SecurityGroupId`** matches the Security Group attached to that VPC.
4. Ingress allows TCP 8080 from the exact `TrustedSourceCidr`.
5. No other Security Group rules expose unintended ranges.

### Step 6 — Test an Update

Changing even a low-risk parameter like **`EnvironmentName`** is not guaranteed to be a trivial update if it feeds **`VpcName`/`VSwitchName`/`SecurityGroupName`**; inspect the change set rather than guessing.

Create a change set and check whether any resource is marked Modify/Replace/Delete. Execute only if safe and permitted by your instructor.

### Step 7 — Experiment with Dependencies

In a lab copy of the template, temporarily remove **`DependsOn: AppVSwitch`** from `AppIngress` and inspect the graph: `AppIngress` still depends on `AppSecurityGroup` via `Ref`, but no longer explicitly waits on `AppVSwitch`. Explain why those two resources can run in parallel; never experiment like this in production “just to see what happens.”

### Step 8 — Controlled Cleanup

When finished, confirm no external workloads use the resources, delete the stack via an approved workflow, and verify no stray dependencies or unplanned `Retain` resources remain. Record what was created/deleted and any costs incurred.

### Acceptance Criteria

- Accurately explains Parameters, Resources, `Ref`, `Fn::GetAtt`, `Outputs`, and `DependsOn`.
- Template passes ROS validation in the lab environment.
- Stack provisions VPC, vSwitch, and SG with the chosen CIDRs/zone.
- Outputs match physical IDs and contain no secrets.
- Dependency graph is acyclic and free of arbitrary unnecessary `DependsOn`.
- Updates are reviewed via change set with no surprise replacements.
- Security rules, resource ownership, and cleanup are verified.

## 20. Self-Check Questions

1. How does a template differ from a stack? Do two stacks built from the same template share physical resource IDs?
2. When should you use a Parameter instead of hardcoding a property?
3. What does `Ref` return for a parameter vs. `Ref: AppVPC`?
4. How does `Fn::GetAtt` differ from `Ref`? Why can you not guess attribute names?
5. Which steps in a Java/ECS/ACK deployment pipeline consume stack `Outputs`?
6. Why should database passwords or AccessKeys never be exported in `Outputs`?
7. If `AppVSwitch` uses `Ref: AppVPC`, is `DependsOn: AppVPC` needed?
8. In `AppIngress` having `DependsOn: AppVSwitch`, which resource finishes first?
9. How does a dependency cycle `A → B → A` affect a stack?
10. Why does ROS `CREATE_COMPLETE` not prove Spring Boot readiness?
11. Does `NoEcho` prevent credentials from leaking through logs or resource properties?
12. Why can a syntactically valid `ZoneId` still cause resource provisioning to fail?
13. Does a change set guarantee no quota or RAM permission errors during execution?
14. Before changing the CIDR of an active VPC, what risks must you evaluate?
15. What does `DeletionPolicy: Retain` do, and how does it affect cost and cleanup?
16. If a Security Group is edited directly in the console, what problems arise for Git and ROS?
17. Why must internal Security Group ingress rules check both `SourceCidrIp` and all existing rules?
18. Why does a resource with `Condition=False` in `DependsOn` not automatically cause the dependent resource to be skipped?

## 21. Practical Workflow Summary

~~~mermaid
flowchart TD
    A["Design resources & inputs"] --> B["Author Parameters / Resources / Outputs"]
    B --> C["Ref / GetAtt / DependsOn → dependency graph"]
    C --> D["YAML parse + ROS ValidateTemplate"]
    D --> E["Security / cost / quota review"]
    E --> F["Create stack or change set"]
    F --> G["Inspect Events / Resources / Outputs"]
    G --> H["Test network and application"]
    H --> I["Monitor drift, update, and clean up"]
~~~

Design rule of thumb: **use `Parameters` for values that vary by environment, `Ref`/`Fn::GetAtt` for data-driven dependencies, `DependsOn` only when explicit ordering is required, and `Outputs` as a secret-free return interface**. For larger systems, split stacks by lifecycle and ownership, backed by change-set reviews and deployment evidence.

## References

- [Alibaba Cloud ROS — Template structure](https://www.alibabacloud.com/help/en/ros/user-guide/template-structure): template format and sections.
- [Alibaba Cloud ROS — Parameters](https://www.alibabacloud.com/help/en/ros/user-guide/overview-10): types, constraints, and `NoEcho`.
- [Alibaba Cloud ROS — Outputs](https://www.alibabacloud.com/help/en/ros/user-guide/outputs): declaring output values.
- [Alibaba Cloud ROS — Fn::GetAtt](https://www.alibabacloud.com/help/en/ros/user-guide/function-getatt): retrieving resource attributes.
- [Alibaba Cloud ROS — Resources](https://www.alibabacloud.com/help/en/ros/user-guide/resources): `DependsOn`, `DeletionPolicy`, and resource properties.
- [Alibaba Cloud ROS — Getting started with templates](https://www.alibabacloud.com/help/en/ros/user-guide/getting-started-with-templates): `Ref`/`Fn::GetAtt` and implicit dependencies.
- [Alibaba Cloud ROS — ALIYUN::ECS::VPC](https://www.alibabacloud.com/help/en/ros/developer-reference/aliyun-ecs-vpc): VPC properties and outputs.
- [Alibaba Cloud ROS — ALIYUN::ECS::SecurityGroup](https://www.alibabacloud.com/help/en/ros/developer-reference/aliyun-ecs-securitygroup): Security Group attributes.
- [Alibaba Cloud ROS — ALIYUN::ECS::SecurityGroupIngress](https://www.alibabacloud.com/help/en/ros/developer-reference/aliyun-ecs-securitygroupingress): ingress rule syntax.
- [Alibaba Cloud ROS — Create a stack](https://www.alibabacloud.com/help/en/ros/user-guide/use-a-template-to-create-a-stack): stack workflow.
- [Alibaba Cloud ROS — Change sets](https://www.alibabacloud.com/help/en/ros/user-guide/change-set-management/): previewing update impact.
- [Alibaba Cloud ROS — View stack information](https://www.alibabacloud.com/help/en/ros/user-guide/view-stack-information): resources, parameters, outputs, events, and drift.
- [Alibaba Cloud ROS — ValidateTemplate](https://www.alibabacloud.com/help/en/ros/api-operation-examples-template-operations): validating templates via API/CLI.
