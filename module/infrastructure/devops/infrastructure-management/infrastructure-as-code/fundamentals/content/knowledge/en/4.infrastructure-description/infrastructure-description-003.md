# Configuration Files, Domain-Specific Languages, and General-Purpose Languages

Infrastructure as Code (IaC) describes infrastructure in text that can be version-controlled, validated, and executed. The same goal, such as creating a private network, subnet, and servers, can be expressed in several ways: schema-driven configuration files, domain-specific languages for infrastructure, or general-purpose programming languages. Each option offers different levels of expressiveness, reusability, and tooling requirements.

When choosing how to describe infrastructure, it is important to distinguish among **file formats**, **description languages**, and **programming languages**. YAML or JSON are primarily data representation formats; HCL is a domain-specific language with syntax and semantics built for configuration; TypeScript, Python, or Go are general-purpose programming languages that can be used through an IaC framework. They can appear together in a workflow, though they do not serve identical roles.

## 1. Three Common Representations in IaC

### Configuration Files and Data Formats

Configuration files typically contain key-value pairs, lists, and nested structures to describe parameters or resources. YAML and JSON are two common formats because they are easy to exchange among tools, pipelines, and services.

Example of YAML describing a Kubernetes Deployment:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: web
          image: nginx:1.27
          ports:
            - containerPort: 80
~~~

This file describes a Deployment with three replicas and one container. The Kubernetes API and controller interpret the declared object and adjust cluster state to match. Here, YAML is a data serialization syntax; the meaning of fields like apiVersion, kind, and spec is defined by the Kubernetes schema.

JSON can represent similar structures and is also commonly used when tools or APIs require machine-readable data. Some platforms natively support YAML or JSON configurations; for example, CloudFormation accepts templates in either format. Terraform also supports JSON configuration following its own schema via files with the .tf.json extension.

YAML or JSON alone do not fully define IaC behavior. They require a tool that understands the schema, validation rules, and how to translate the data into operations on the target platform. An arbitrary YAML file does not automatically become an infrastructure model simply because it contains fields named like resources.

### Domain-Specific Languages (DSLs)

A Domain-Specific Language (DSL) is a language designed for a specific problem domain. An IaC DSL provides syntax and concepts close to infrastructure resources, attributes, modules, variables, outputs, and dependencies.

Example of Terraform HCL:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = "10.30.0.0/16"

  tags = {
    Name = "platform-network"
  }
}

resource "aws_subnet" "application" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.30.1.0/24"
}
~~~

HCL is designed to describe configuration with a clear structure. Readers can identify resource types, local names, and attributes without reading a long program. The reference aws_vpc.main.id also informs the tool that the subnet depends on the VPC.

Other DSLs or infrastructure description languages include Bicep for Azure, the AWS CloudFormation template language, and configuration languages built for specific systems or platforms. Each tool has its own resource model, syntax, data types, and limitations. A CloudFormation template cannot automatically be understood as HCL, even though both can describe a network and servers.

DSLs typically narrow expressive scope to make configuration easier to read, parse, and validate according to domain rules. In return, complex calculations or algorithms may need to be expressed through variables, modules, built-in functions, or supporting tools rather than arbitrary code as in a general-purpose language.

### General-Purpose Languages (GPLs)

A General-Purpose Language (GPL) is designed to solve many types of problems, not only infrastructure. TypeScript, JavaScript, Python, Go, and C# are common examples.

An IaC framework can provide libraries so a program uses classes, functions, or objects to represent resources. Pulumi allows declaring infrastructure in TypeScript, Python, Go, C#, and several other languages. AWS CDK allows defining AWS resources in supported programming languages and then synthesizing them into CloudFormation templates.

TypeScript example with Pulumi:

~~~typescript
import * as aws from "@pulumi/aws";

const network = new aws.ec2.Vpc("platform-network", {
    cidrBlock: "10.30.0.0/16",
    tags: {
        Name: "platform-network",
    },
});

const applicationSubnet = new aws.ec2.Subnet("application-subnet", {
    vpcId: network.id,
    cidrBlock: "10.30.1.0/24",
});

export const vpcId = network.id;
export const subnetId = applicationSubnet.id;
~~~

In this example, the TypeScript program uses Pulumi resource classes. The value network.id is tracked by the framework as an output that may not yet be available until the resource is created. Pulumi constructs dependency relationships from the use of that output and manages resource lifecycles through its engine and providers.

GPLs allow using functions, loops, conditionals, data types, packages, testing, and development tools from the language ecosystem. This is useful when configurations have many resource generation rules, need library abstractions, or must integrate logic with existing software systems.

However, greater expressive power also brings additional responsibility. Programs can contain conditional branches, calculations, loops, and function calls that make the resulting infrastructure hard to inspect if logic is scattered. Teams need to design clear module APIs, limit side effects, and ensure the same inputs produce consistent descriptions.

## 2. Distinguishing Data Formats from Description Languages

A data format specifies how structures and values are represented. A description language also defines rules for what those structures mean and how tools process them.

| Concept | What Does It Provide? | Examples in IaC |
|---|---|---|
| Serialization format | How to represent data as structured text | YAML, JSON |
| DSL | Syntax and concepts dedicated to a specific domain | HCL, Bicep |
| GPL | Programming constructs and capabilities for many problem domains | TypeScript, Python, Go |
| Schema | Specifies valid fields, types, constraints, and data structures | Kubernetes OpenAPI schema, provider resource schemas |
| IaC framework or engine | Interprets description code, builds plans, and manages lifecycles | Terraform, Pulumi, AWS CDK with CloudFormation |

These concepts can be combined. For instance, AWS CDK uses TypeScript as the input language, CDK libraries provide infrastructure abstractions, and synthesis generates a CloudFormation template. That template can be represented in JSON or YAML. The input language and output format play different roles in the same processing chain.

Similarly, Kubernetes accepts YAML or JSON manifests, validates them against the API schema, and stores the declared objects. Controllers in the cluster watch those objects and adjust running resources. Therefore, when someone says a system "uses YAML," it is necessary to identify which tool's configuration format YAML is representing and which component is responsible for interpreting it.

## 3. Comparing DSLs and GPLs in Infrastructure Description

| Criterion | DSL for IaC | GPL with IaC Framework |
|---|---|---|
| Design goal | Focused on configuration and resources of a single domain | Solving a wide range of problem types |
| Description style | Resource blocks, attributes, variables, and references | Functions, classes, objects, types, and libraries |
| Expressiveness | Intentional and bounded by the DSL | Broad, capable of general programming logic |
| Readability and review | Usually easy to recognize resources and attributes directly | May require understanding program flow and abstractions |
| Reusability | Modules, variables, locals, and built-in DSL features | Functions, classes, packages, modules, and custom abstractions |
| Testing | Formatting, validation, plan, policy, and configuration checks | Can add unit tests, type checking, linting, and integration tests |
| Tooling dependencies | DSL syntax and engine | Runtime, packages, compiler or interpreter, and IaC framework |
| Key risks | Limited expressiveness or configuration duplication when abstractions fall short | Hidden logic, software dependencies, and hard-to-review abstractions if overly complex |

You cannot conclude that DSLs are always declarative and GPLs are always imperative. Terraform HCL is typically used to describe desired state declaratively. A GPL can also produce a declarative model through Pulumi or CDK APIs. Conversely, a DSL can provide expressions or procedural control mechanisms. You must look at the semantics of the specific tool and framework rather than relying solely on the language category.

## 4. Processing Flow from Description Code to Infrastructure

Different representations still generally pass through a processing chain with similar stages:

~~~mermaid
flowchart TD
    A["Developer writes description"] --> B{"Input form"}
    B --> C["YAML / JSON"]
    B --> D["DSL: HCL, Bicep"]
    B --> E["GPL: TypeScript, Python"]
    C --> F["Parser and schema"]
    D --> F
    E --> G["Runtime and IaC framework"]
    G --> H["Resource model"]
    F --> H
    H --> I["Dependency graph and plan"]
    I --> J["Provider / API"]
    J --> K["Target system"]
    K --> L["Read state and update state"]
~~~

At a high level:

1. **Write description:** developers declare resources and attributes in a format or language supported by the tool.
2. **Parse input:** a parser reads syntax; a schema or compiler validates structure, types, and constraints.
3. **Build model:** the framework or engine converts content into a processable resource model.
4. **Build relationships:** the tool determines dependencies between resources from references and explicit dependency declarations.
5. **Plan:** the engine compares the desired model against state and information read from the platform to determine operations.
6. **Execute:** the provider or API sends requests to the target system.
7. **Record:** the tool updates state or tracking status and returns results.

Details may vary. Some tools compile source code into templates before deployment; some engines evaluate programs and build a resource graph directly. Pipelines may also add formatting, linting, security checks, policy checks, and approvals before applying.

## 5. Example of the Same Intent Across Different Forms

Suppose the requirement is to create a private network with the address range 10.30.0.0/16. A YAML representation could be:

~~~yaml
network:
  name: platform-network
  cidr: 10.30.0.0/16
~~~

This is merely descriptive data under a hypothetical schema. It can create a network only if there is a tool or program that knows how to read the network field, validate values, and call the appropriate API.

With Terraform HCL, a concrete AWS resource can be declared:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = "10.30.0.0/16"
}
~~~

With Pulumi TypeScript, the same intent is represented by a resource object:

~~~typescript
import * as aws from "@pulumi/aws";

const network = new aws.ec2.Vpc("platform-network", {
    cidrBlock: "10.30.0.0/16",
});

export const networkId = network.id;
~~~

The three snippets are not directly interchangeable. The YAML snippet needs a program with a matching schema; HCL needs Terraform and the AWS provider; TypeScript needs a runtime, Pulumi packages, and the appropriate provider. Each form has its own input contract and execution model, even though the infrastructure goal is similar.

This example also illustrates differing levels of abstraction. YAML contains only data under a tool-defined schema. HCL directly represents the AWS resource type. TypeScript represents the resource through a Pulumi library API and can be combined with other programming constructs.

## 6. Choosing a Description Form Based on Work Characteristics

### When Configuration Files or YAML/JSON Fit

Data formats fit well when:

- The target tool already has a stable schema and natively supports YAML or JSON.
- Configuration is primarily data with little need for computation or conditional logic.
- Multiple systems need to exchange configurations in a common format.
- The team wants to generate, validate, or transform data using standard tools.

For example, Kubernetes manifests fit YAML because the Kubernetes API already defines field meanings and controllers reconcile state. CloudFormation templates in YAML or JSON also fit when a team uses CloudFormation as the deployment engine.

When YAML/JSON configurations grow large, validate schemas and reference rules with appropriate tools. YAML has syntactic features such as indentation sensitivity, implicit type inference, and anchors/aliases; these can cause subtle errors if a team lacks shared conventions. JSON has stricter structure but does not support comments in standard JSON, making inline documentation less convenient.

### When a DSL Fits

A DSL typically fits when:

- The work mainly involves declaring resources, attributes, and dependencies.
- The tool provides clear schemas, modules, and planning mechanisms.
- Configurations need to be reviewed by many people without requiring them to read application programs.
- The team wants to bound expressiveness to keep configurations consistent.

Terraform HCL is a common choice when teams need to manage diverse resource types via providers and state. Bicep fits when infrastructure is centered on Azure. The CloudFormation template language fits workflows built around AWS CloudFormation.

### When a GPL Fits

A GPL can be useful when:

- Configurations must generate many resources based on complex data or rules.
- The team needs abstractions, helper libraries, or strong typing to reduce duplication.
- There is a need to test logic using the language's testing framework.
- Infrastructure must integrate with existing software, data, or automation systems.
- The team already has skills and dependency management workflows for that language.

Pulumi or AWS CDK can fit software engineering teams that want to use TypeScript, Python, or other framework-supported languages to model infrastructure. However, avoid building an overly generic internal framework that makes it hard for readers to trace actual resources and changes the engine will execute.

## 7. Factors to Evaluate Before Deciding

Choosing a representation should be based on the following factors:

| Factor | Questions to Answer |
|---|---|
| Platform ecosystem | Does the tool fully support the services and resource lifecycles that need to be managed? |
| Team skills | Can team members read, write, review, and troubleshoot the chosen language? |
| Reusability | Do modules, libraries, or schemas reduce configuration duplication while remaining understandable? |
| Determinism | Do identical inputs produce consistent resource models and plans? |
| Testability | Can formatting, linting, validation, unit tests, plans, and policy checks run in the pipeline? |
| Observability | Can reviewers identify resources, dependencies, and change impact from tool outputs? |
| Dependency management | Can provider, package, runtime, and module versions be pinned and upgraded in a controlled manner? |
| State operations | Does the tool provide state mechanisms, locking, import, backup, and access control suitable for the organization? |

Determinism is especially important. A GPL program can read the system clock, call external APIs, generate random values, or depend on the runner environment. If those values change between evaluations, infrastructure plans can become unstable. Pass required values as explicit inputs, pin dependencies, and avoid side effects during the description phase.

Testability should also be viewed across multiple layers. Unit tests can verify configuration-building functions or sizing rules; validation checks syntax and schema; plans show intended infrastructure operations; policy tests verify requirements such as encryption or network restrictions. No single layer replaces all others.

## 8. Combining Multiple Forms While Keeping Clear Boundaries

A real-world system can use multiple forms:

- HCL manages cloud resources and state.
- YAML describes Kubernetes manifests or configuration management playbooks.
- TypeScript or Python generates templates, produces input data, or automates workflows.
- JSON exchanges data among APIs, pipelines, and tools.

Combining multiple forms does not mean multiple tools should manage the same resource. Define the source of truth and ownership for each object. For example, Terraform can create a Kubernetes cluster and expose its endpoint; Kubernetes tooling uses YAML manifests to manage Deployments inside the cluster. Terraform and Kubernetes tooling manage different resource layers, connected via defined outputs and inputs.

If a GPL program generates YAML or JSON files, review the generation workflow and validate the artifact. Produce reproducible outputs from identical inputs, log tool versions, and inspect artifacts before deployment. Do not manually edit generated outputs if subsequent runs will overwrite those changes.

## 9. Common Mistakes When Choosing and Using Languages

- **Treating YAML or JSON as an IaC engine:** formats only represent data; you need a tool that knows the schema and how to apply it.
- **Confusing DSLs with GPLs:** DSLs target a single domain; GPLs offer broader programming capability, yet the IaC framework still determines resource management semantics.
- **Assuming every language is inherently declarative or imperative:** style depends on the tool's API and execution model.
- **Overusing dynamic logic:** complex conditionals and loops can make generated resources difficult to review.
- **Creating overly deep abstractions:** multiple wrapper layers prevent operators from clearly seeing resource attributes and behavior.
- **Failing to pin dependencies:** provider or package changes can unexpectedly alter schemas and plans.
- **Skipping schema and policy checks:** a configuration can be syntactically valid yet violate operational or security requirements.
- **Failing to govern generated outputs:** artifacts can differ between local machines and pipelines if inputs or tool versions are uncontrolled.

## 10. Principles for Organizing Infrastructure Description Code

A maintainable IaC project should:

- Choose a description form suited to the platform, complexity, and team skills.
- Use schemas or data types to validate inputs as early as possible.
- Keep resource, variable, and output names consistent and reflective of their purpose.
- Separate configurations into modules or components with clear ownership boundaries.
- Use references and module interfaces to express dependencies instead of copying IDs.
- Minimize hidden logic, side effects, and external data access during model generation.
- Pin tool, provider, package, and module versions; upgrade through tested workflows.
- Integrate formatting, linting, validation, testing, planning, and policy checks into CI/CD.
- Review artifacts and change plans before applying to target environments.

Configuration files, DSLs, and GPLs are different representations for turning infrastructure requirements into models that tools can process. Understanding the distinct roles of data formats, languages, and engines helps teams select appropriate tooling, keep configurations readable and testable, and maintain predictable infrastructure changes.
