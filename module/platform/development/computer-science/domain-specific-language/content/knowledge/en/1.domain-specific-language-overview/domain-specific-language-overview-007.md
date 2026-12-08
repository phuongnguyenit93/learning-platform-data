# Real-World Examples of DSLs

## 1. Where Do DSLs Appear?

A Domain-Specific Language (DSL) is a language designed to express a set of problems within a specific field. Instead of providing general computational capabilities like a general-purpose programming language, a DSL focuses on the concepts and operations that practitioners in that field use regularly.

We encounter DSLs in almost every software system:

- Data querying and transformation: SQL, Elasticsearch Query DSL, jq.
- Text searching and processing: regular expressions.
- Interface styling: CSS.
- Infrastructure declaration: Terraform's HashiCorp Configuration Language (HCL).
- Development workflow automation: Gradle build configuration DSL and GitHub Actions workflows.

These examples show that a DSL does not have to look like a traditional programming language. A DSL can use keywords, expressions, JSON or YAML structures, or an API designed to read closely to the language of the field.

## 2. SQL: Database Query Language

SQL is a quintessential example of a DSL oriented toward relational data. Users describe the data to retrieve or modify; the database management system is responsible for planning and carrying out the appropriate operation.

Suppose a sales system has two tables:

~~~sql
CREATE TABLE customers (
    id          BIGINT PRIMARY KEY,
    full_name   VARCHAR(200) NOT NULL
);

CREATE TABLE orders (
    id           BIGINT PRIMARY KEY,
    customer_id  BIGINT NOT NULL,
    total_amount DECIMAL(12, 2) NOT NULL,
    status       VARCHAR(30) NOT NULL,
    created_at   TIMESTAMP NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers(id)
);
~~~

The business requirement is to find customers whose total completed order value exceeds 10 million VND in 2026. This can be expressed directly in SQL:

~~~sql
SELECT
    c.id,
    c.full_name,
    SUM(o.total_amount) AS completed_revenue
FROM customers AS c
JOIN orders AS o ON o.customer_id = c.id
WHERE o.status = 'COMPLETED'
  AND o.created_at >= TIMESTAMP '2026-01-01 00:00:00'
  AND o.created_at <  TIMESTAMP '2027-01-01 00:00:00'
GROUP BY c.id, c.full_name
HAVING SUM(o.total_amount) > 10000000
ORDER BY completed_revenue DESC;
~~~

Reading the query in business language:

- FROM and JOIN identify the data sources and the relationship between customers and orders.
- WHERE filters individual order rows by status and time range.
- GROUP BY groups orders by customer.
- SUM calculates total revenue for each group.
- HAVING filters results after grouping.
- ORDER BY sorts customers by revenue in descending order.

SQL is declarative: the query states the desired result, while the database optimizer decides how to execute it, such as choosing indexes or table join order. Writers still need to understand the data model, indexes, and query plans to ensure performance.

In applications, input values should be passed via prepared statement parameters or the corresponding parameter-binding mechanism. Do not concatenate user input directly into SQL strings, as that easily causes bugs and SQL injection.

## 3. Regular Expressions: Describing Text Patterns

A regular expression (commonly abbreviated as regex) is a small DSL for describing character patterns. It is commonly used to validate formats, search, extract, or replace text.

For example, a system has order codes following the convention ORD- + four digits + hyphen + two uppercase letters. The following pattern describes that convention:

~~~regex
^ORD-\d{4}-[A-Z]{2}$
~~~

Meaning of each part:

| Component | Meaning |
|---|---|
| ^ | Start of string |
| ORD- | Literal character sequence |
| \d{4} | Exactly four digits |
| - | Hyphen |
| [A-Z]{2} | Exactly two uppercase letters from A to Z |
| $ | End of string |

With this pattern, ORD-2048-HN matches, whereas ORD-248-HN and xORD-2048-HN do not match. In Java, regex can be used as follows:

~~~java
import java.util.regex.Pattern;

public class OrderCodeValidator {
    private static final Pattern ORDER_CODE =
            Pattern.compile("^ORD-\\d{4}-[A-Z]{2}$");

    public static boolean isValid(String value) {
        return value != null && ORDER_CODE.matcher(value).matches();
    }
}
~~~

Regex is useful when rules can be expressed concisely as character patterns. However, long regexes with many branches can be hard to read and maintain. For nested data structures or complex business rules, use a parser or validation code with clearly named functions. Regex syntax also varies across environments such as Java, JavaScript, .NET, and PCRE; verify the exact engine in use.

## 4. CSS: Describing Document Presentation

CSS (Cascading Style Sheets) is a specialized language for describing how browsers present elements of a document, typically HTML. CSS focuses on selectors, properties, and display values.

For example, an e-commerce page wants to display product cards with proper spacing, a hover effect, and a single-column layout on narrow screens:

~~~css
.product-grid {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 1.5rem;
}

.product-card {
    padding: 1rem;
    border: 1px solid #d8dee8;
    border-radius: 0.75rem;
    background: white;
    transition: box-shadow 160ms ease;
}

.product-card:hover {
    box-shadow: 0 0.5rem 1.5rem rgb(0 0 0 / 12%);
}

@media (max-width: 640px) {
    .product-grid {
        grid-template-columns: 1fr;
    }
}
~~~

In the example:

- .product-grid selects elements with class product-grid and arranges child elements using CSS Grid.
- .product-card describes padding, border, border radius, and background color of the card.
- :hover applies rules when the pointer is over the card.
- @media scopes a group of rules based on screen size conditions.

CSS does not describe order-processing algorithms or data storage rules. It only describes presentation. The browser combines rules via the cascade, specificity, declaration order, and inheritance to determine an element's final style.

## 5. Terraform HCL: Declaring Infrastructure

Terraform uses HashiCorp Configuration Language (HCL) to describe infrastructure resources such as networks, virtual machines, databases, and access permissions. Operators declare the desired state; Terraform compares the configuration with the current state and generates a change plan.

A simple example declaring an AWS security group:

~~~hcl
variable "vpc_id" {
  description = "ID of the VPC network to attach the security group to"
  type        = string
}

resource "aws_security_group" "web" {
  name        = "web-server"
  description = "Allow incoming HTTPS traffic"
  vpc_id      = var.vpc_id

  ingress {
    description = "HTTPS"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

output "security_group_id" {
  value = aws_security_group.web.id
}
~~~

The variable, resource, and output blocks are HCL constructs interpreted by Terraform in the infrastructure-management domain. `resource` describes a resource to manage, while `output` exposes a value for other configurations or operators to use.

A common workflow is formatting and validating the configuration, running `terraform plan` to preview changes, and only then running `terraform apply` once the plan has been reviewed. Infrastructure configurations should be version-controlled; secrets should be provided through an appropriate mechanism rather than hardcoded in configuration files.

## 6. Gradle Kotlin DSL: Describing Build Processes

Gradle provides a DSL to declare plugins, dependencies, and build tasks. When using the Kotlin DSL, configuration files typically carry the `.gradle.kts` extension; Kotlin code calls Gradle APIs designed for the software build domain.

Example of a Java module:

~~~kotlin
plugins {
    java
}

group = "com.example"
version = "1.0.0"

repositories {
    mavenCentral()
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.0")
}

tasks.test {
    useJUnitPlatform()
}
~~~

The configuration snippet declares the Java plugin, version metadata, library repository, testing dependency, and JUnit test platform. Gradle reads the configuration to construct the build model and run the corresponding tasks.

This is an example of an embedded DSL: the Kotlin syntax is still Kotlin, but functions and blocks like `plugins`, `repositories`, and `dependencies` are provided to express Gradle concepts. Because IDEs understand Kotlin, developers get code completion and type checking while writing configurations.

## 7. Elasticsearch Query DSL: Structured Document Search

Elasticsearch provides a JSON-based Query DSL to describe search criteria. It suits product search, log analysis, or document search systems with multiple filtering criteria.

Example finding orders with status `completed`, total amount of 1 million or more, and created in October 2026:

~~~json
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "completed" } },
        { "range": { "total_amount": { "gte": 1000000 } } },
        {
          "range": {
            "created_at": {
              "gte": "2026-10-01T00:00:00",
              "lt": "2026-11-01T00:00:00"
            }
          }
        }
      ]
    }
  },
  "sort": [
    { "created_at": { "order": "desc" } }
  ]
}
~~~

`bool.filter` combines filter conditions; `term` matches an indexed value; `range` restricts a value range; `sort` defines result order. Query DSL uses JSON as its representation format, while the meaning of keys like `bool`, `filter`, `term`, and `range` comes from Elasticsearch's query model.

When building queries from user input, applications should restrict which fields users are permitted to filter and sort on. This helps prevent unintended queries and keeps performance stable.

## 8. GitHub Actions: Describing CI/CD Workflows

GitHub Actions uses YAML files to declare automation workflows, such as running tests on pull requests or building on releases. YAML is a general-purpose data serialization format; workflow semantics come from GitHub Actions' schema and rules. Thus, workflow configurations can be viewed as a YAML-based DSL.

Example running tests for a Java project on pull requests targeting the `main` branch:

~~~yaml
name: Java CI

on:
  pull_request:
    branches: [main]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout source
        uses: actions/checkout@v4

      - name: Set up Java
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - name: Run tests
        run: ./gradlew test
~~~

A workflow has these main components:

- `on` specifies the events that trigger the workflow.
- `jobs` contains the jobs to run.
- `runs-on` selects the runner execution environment.
- `steps` lists the sequential steps in a job.
- `uses` invokes a reusable action; `run` executes a command in the runner environment.

Because configurations are stored alongside source code, the development team can review CI/CD changes via pull requests and reuse workflows across runs. When a workflow needs sensitive information, use GitHub Secrets or an appropriate credential-provisioning mechanism.

## 9. jq: Filtering and Transforming JSON

`jq` is a small language for querying and transforming JSON data. This tool is useful when handling API responses, configuration files, or log data on the command line.

Suppose `orders.json` contains:

~~~json
{
  "orders": [
    { "id": 101, "status": "completed", "total": 250000 },
    { "id": 102, "status": "pending", "total": 90000 },
    { "id": 103, "status": "completed", "total": 450000 }
  ]
}
~~~

The following command extracts the ID and total of completed orders:

~~~bash
jq '.orders[] | select(.status == "completed") | {id, total}' orders.json
~~~

In the `jq` expression, `.orders[]` iterates through elements in the `orders` array; `select(...)` retains elements satisfying the condition; `{id, total}` constructs a new object with only the two required fields. Filters and transformations can be chained into a short pipeline without writing a separate program.

## 10. Embedded and External DSLs in the Examples

The DSLs above can be classified by how they are integrated into applications:

| Type | Characteristics | Examples |
|---|---|---|
| External DSL | Has its own syntax and parsing method; usually written in standalone files or strings | SQL, regex, jq, HCL |
| Embedded DSL | Based on the syntax and ecosystem of a host language; a library provides specialized APIs | Gradle Kotlin DSL |
| Data-format-based declarative DSL | Uses formats like JSON or YAML, where the tool's schema and rules create specialized meaning | Elasticsearch Query DSL, GitHub Actions workflow |

Boundaries between groups can depend on perspective. For example, CSS has its own syntax and is usually viewed as an external DSL; GitHub Actions workflows use YAML, yet not every YAML file is a DSL. It is the context and rule set applied by the tool that create the domain meaning.

HTML is also frequently mentioned among web-specialized languages because it describes document structure with elements like `header`, `main`, `article`, and `form`. However, HTML is more accurately a markup language, not a programming language. Whether classification is broad or narrow varies across references; in technical discussions, clarify when using the term DSL in the broader sense.

## 11. How to Choose the Right DSL for a Task

When choosing a DSL, start from the type of problem to solve and who will read, write, and maintain the configuration:

1. **Is the problem domain clear?** SQL fits relational data queries; CSS fits presentation; HCL fits infrastructure declaration.
2. **Will target users understand the syntax?** A good DSL lets domain experts express work using familiar concepts.
3. **Is tooling support sufficient?** Consider IDE support, error checking, documentation, formatting, debugging, testing, and integration into existing workflows.
4. **Can rules be controlled?** A DSL can limit allowed operations, but the system still needs input validation, authorization, and resource limits.
5. **Are learning and maintenance costs reasonable?** If a new DSL only solves a small case, a clear API or simple configuration may be easier to maintain than creating a dedicated language.

A well-suited DSL usually makes expressions more concise, reduces duplicate code, and makes configuration intent easy to understand. Conversely, a DSL with overly complex syntax, cryptic error messages, or lacking tooling support will increase costs for both writers and operators.

## 12. Summary Through a Real-World Scenario

Imagine a development team building an e-commerce service. Within the same system, the team might use:

- SQL to retrieve revenue per customer from a relational database.
- Regex to validate order codes against conventions.
- CSS to style product listings in the browser.
- Elasticsearch Query DSL to search orders by multiple criteria.
- `jq` to quickly filter JSON responses while investigating bugs.
- Gradle Kotlin DSL to declare libraries and build tasks.
- Terraform HCL to describe infrastructure resources.
- GitHub Actions workflows to automate running tests and builds.

Each DSL solves one part of the work with vocabulary and rules tailored to its domain. A real-world system typically combines multiple DSLs; developers need to understand the DSL in use, its limitations, and how it interacts with surrounding source code, data, or infrastructure.

When encountering a new syntax, ask yourself: which domain does it describe, which tool interprets it, and what behavior does that configuration produce? Answering these three questions helps you read documentation, write configurations, and troubleshoot errors more effectively.
