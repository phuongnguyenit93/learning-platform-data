# Preparing Neo4j with Docker, Local Installation, or Aura

To develop a Spring Data Neo4j application, you first need a running Neo4j DBMS, an accessible database, valid credentials, and a Bolt connection address. There are three common ways to prepare this environment: running Neo4j with Docker, installing Neo4j locally on your machine, or using Neo4j Aura in the cloud. All three options can be accessed by Spring Data Neo4j through Neo4j Java Driver; they differ mainly in operations, connection addresses, security, and data management.

This lesson walks through setting up an environment for learning and development, testing the connection with Neo4j Browser or Cypher Shell, and configuring the Spring Boot application. The examples use the default **neo4j** database. For real-world deployments, choose a Neo4j version that is still supported and compatible with your project's Spring Boot/Spring Data Neo4j version. Pin a specific image tag or installation version in shared environments so team members do not accidentally run different versions.

## Choosing How to Run Neo4j

| Option | Best For | What to Prepare |
|---|---|---|
| Docker | Fast creation, teardown, and reproducible development environments | Docker Engine or Docker Desktop, free host ports, data storage volumes |
| Neo4j Desktop or local Neo4j Server | Managing DBMSs directly on your machine and learning local instance operations | Installer matching your OS, database setup, and password |
| Neo4j Aura | Using a cloud-managed database without operating a Neo4j server yourself | Aura account, running instance, URI, username/password, and network connectivity |

For learners new to Spring Data Neo4j, Docker is a convenient choice so the whole team uses the same setup. Neo4j Desktop fits well when you want a visual interface for multiple local DBMS instances. Aura is useful when the application needs to connect to a remote database or when the team prefers not to manage servers directly.

Whichever option you choose, record four connection details: URI, username, password, and database name. The URI typically uses the Bolt protocol or the Neo4j routing protocol. Do not confuse the Neo4j Browser web interface URL with the Bolt address used by the Java application.

## Preparing with Docker Compose

Docker Compose describes the database along with its ports and volumes in a single configuration file. Whenever the environment needs to be recreated, the team only needs the same configuration and image version.

Create a dedicated working directory, such as **neo4j-local**, and place the following two files inside it.

The **.env** file holds the password used only for the local environment:

~~~dotenv
NEO4J_PASSWORD=ChangeThis_Local_Only_2026
~~~

Change the sample value to your own strong password. Do not commit the **.env** file to Git; add it to your project's **.gitignore** or store it in a local config directory outside the repository.

Create the **compose.yaml** file:

~~~yaml
services:
  neo4j:
    image: neo4j:5-community
    container_name: neo4j-local
    restart: unless-stopped
    environment:
      NEO4J_AUTH: neo4j/${NEO4J_PASSWORD}
    ports:
      - "127.0.0.1:7474:7474"
      - "127.0.0.1:7687:7687"
    volumes:
      - neo4j_data:/data
      - neo4j_logs:/logs

volumes:
  neo4j_data:
  neo4j_logs:
~~~

This example uses the Neo4j 5 Community line for illustration. Check version compatibility with your Spring Boot stack; for long-lived projects, pin a specific version tag rather than letting the tag float over time. Both ports are bound to the **127.0.0.1** loopback address, so only processes on the host machine can access them. The **neo4j_data** volume preserves data after the container stops or is recreated. The logs volume stores DBMS logs.

Start the service from the directory containing **compose.yaml**:

~~~bash
docker compose up -d
docker compose ps
docker compose logs -f neo4j
~~~

The first command pulls the image if it is not yet on your machine and starts the container in detached mode. The second shows whether the container is running; the third follows the logs to inspect startup progress or configuration errors. Wait for the DBMS to finish starting before connecting from your application.

Open Neo4j Browser at **http://localhost:7474**. Sign in with:

- Username: **neo4j**
- Password: the **NEO4J_PASSWORD** value in the **.env** file

In Browser, run a simple query:

~~~cypher
RETURN 1 AS ready;
~~~

If the result returns **ready = 1**, the Browser interface can execute queries against the database.

You can also test from Cypher Shell inside the container:

~~~bash
docker compose exec neo4j cypher-shell -u neo4j
~~~

Cypher Shell will prompt for a password. Enter the **NEO4J_PASSWORD** value, then run **RETURN 1 AS ready;** and exit with **:exit**. This helps distinguish login failures or DBMS issues from Java application connection configuration errors.

Common management commands:

~~~bash
docker compose stop
docker compose start
docker compose restart neo4j
docker compose logs --tail=100 neo4j
docker compose down
~~~

The **docker compose down** command stops and removes the container while keeping named volumes, so data remains intact for the next run. Only use the command below when you intentionally want to delete local data as well:

~~~bash
docker compose down -v
~~~

The **down -v** command deletes volumes managed by Compose, including database data in this example. Make sure the data is no longer needed before running it.

If the Spring Boot application also runs inside a container on the same Compose network, Neo4j's host address is the service name **neo4j** and port **7687**, for example **bolt://neo4j:7687**. Inside a container, **localhost** points to the application container itself, not the Neo4j container. If the application runs directly on the host machine, use **bolt://localhost:7687**.

## Installing Neo4j Locally

You can run Neo4j via Neo4j Desktop or install Neo4j Server for your operating system. Desktop provides a GUI to create DBMS instances, select versions, start databases, and open Neo4j Browser. Installing Server directly is suitable when you want to become familiar with operating the DBMS as a standalone service or process.

### Using Neo4j Desktop

1. Download and install Neo4j Desktop from Neo4j's official distribution page.
2. Create a project to group the DBMS instances for your lessons.
3. Create a new DBMS and select a Neo4j version compatible with your application.
4. Set a password for the **neo4j** user and store it safely.
5. Start the DBMS, then open Neo4j Browser from the Desktop interface.
6. Run **RETURN 1 AS ready;** to confirm the database responds.

With a local DBMS, the Bolt URI is usually **bolt://localhost:7687** if you keep the default port and run the application on the same machine. If you changed the port or listen address, use the corresponding value from the DBMS configuration.

### Using Neo4j Server

After installing the Neo4j Server package, follow the instructions for your exact version and operating system. For a fresh installation, the command to set the initial password is usually run before starting the DBMS for the first time:

~~~bash
neo4j-admin dbms set-initial-password "YourStrongPassword"
~~~

Then start the DBMS using the mechanism appropriate for your installation. In environments with service management scripts, you can use **neo4j start**, **neo4j status**, and **neo4j stop** if those scripts are in PATH and configured for the system.

Connect with Cypher Shell:

~~~bash
cypher-shell -a bolt://localhost:7687 -u neo4j
~~~

Enter the password when prompted, then run:

~~~cypher
RETURN 1 AS ready;
~~~

The initial password command is not the way to change the password of an already initialized and active database. Once the DBMS already has data, change the password through Neo4j's supported user administration workflow. Also note that changing a container's initialization environment variable does not automatically change the password already stored in an existing data volume.

If the application runs on a different machine, configure the listen address, port, firewall, and encrypted connection according to Neo4j's security guide. Do not expose Bolt directly to the Internet without authentication, TLS, and proper network policies.

## Preparing a Database on Neo4j Aura

Neo4j Aura is a cloud-managed graph database service. You create an instance from the Aura console, while Neo4j operates the underlying database infrastructure. This is convenient when your development machine should not install or run a local DBMS.

General workflow:

1. Sign in or create a Neo4j Aura account.
2. Create a database instance and choose the service tier, deployment region, and configuration suited to your needs.
3. Wait for the instance to transition to the ready state.
4. Save the username, initial password, and connection URI provided by the console.
5. Open Aura Query or Neo4j Browser as guided by the instance and run **RETURN 1 AS ready;**.
6. Check network access policies or the IP allowlist if connections from your application are blocked.

An Aura URI typically looks like **neo4j+s://INSTANCE_ID.databases.neo4j.io**. Copy the actual URI from the instance details page; do not guess the hostname. The **neo4j+s** prefix requires a Bolt connection with TLS and routing; keep the scheme provided by Aura. Do not replace it with **bolt://** or disable TLS verification to bypass certificate errors.

Aura issues instance-specific credentials. Store the password in a secret manager or environment variable on the machine running the application. Do not place passwords, URIs containing secrets, or credential files in Git, screenshots, or logs. If you need to share the database with other team members, grant permissions through supported users and roles rather than sharing an administrator account.

## Configuring Spring Boot to Connect to Neo4j

Spring Data Neo4j uses Neo4j Java Driver to communicate with the DBMS. With Spring Boot, the starter dependency configures the driver and compatible Spring Data components according to Spring Boot's dependency management.

With Maven, add the following dependency to **pom.xml**:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-neo4j</artifactId>
</dependency>
~~~

With Gradle:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-neo4j")
}
~~~

When the project uses Spring Boot dependency management or the Spring Boot plugin, do not arbitrarily pin a separate Neo4j Java Driver version without a clear compatibility reason. The starter selects the Spring Data Neo4j and driver versions managed for that Spring Boot line. If the project does not use Spring Boot dependency management, manage the Spring Data and driver component versions according to their compatibility matrix.

In **src/main/resources/application.yml**, declare the connection configuration:

~~~yaml
spring:
  neo4j:
    uri: ${NEO4J_URI:bolt://localhost:7687}
    authentication:
      username: ${NEO4J_USERNAME:neo4j}
      password: ${NEO4J_PASSWORD}
  data:
    neo4j:
      database: ${NEO4J_DATABASE:neo4j}
~~~

Meaning of each property:

| Property | Meaning |
|---|---|
| **spring.neo4j.uri** | Bolt or Neo4j URI used by the driver to connect |
| **spring.neo4j.authentication.username** | Neo4j login username |
| **spring.neo4j.authentication.password** | Password for the account |
| **spring.data.neo4j.database** | Database used by Spring Data Neo4j |

The default URI value in the example assumes a local DBMS exposed on the default Bolt port. Password has no default value; the application must receive **NEO4J_PASSWORD** from the environment. When using Aura, replace the URI with the instance's **neo4j+s://...** URI and set the matching username/password. When the application runs on the same Docker Compose network, set the URI to **bolt://neo4j:7687**.

Example setting environment variables in PowerShell before running the application:

~~~powershell
$env:NEO4J_URI = "bolt://localhost:7687"
$env:NEO4J_USERNAME = "neo4j"
$env:NEO4J_PASSWORD = "your-local-password"
$env:NEO4J_DATABASE = "neo4j"
./mvnw spring-boot:run
~~~

On macOS or Linux, you can export environment variables in the terminal:

~~~bash
export NEO4J_URI="bolt://localhost:7687"
export NEO4J_USERNAME="neo4j"
export NEO4J_PASSWORD="your-local-password"
export NEO4J_DATABASE="neo4j"
./mvnw spring-boot:run
~~~

Replace the password value with the actual credentials for your environment. Do not store real passwords in committed configuration files. For deployment environments, use a secret manager or the secret management mechanism of your runtime platform.

Spring Boot typically auto-configures Neo4j Driver, Neo4jClient, and repository scanning based on your configuration and application packages. Only declare extra configuration such as **@EnableNeo4jRepositories** when you need to customize scan packages or application structure; there is no need to add this annotation mechanically to a standard project.

## Verifying Connectivity from the Application

Before building entities and repositories, verify that the application can send queries to the database. You can use the Neo4jClient bean auto-configured by Spring Boot:

~~~java
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Component;

@Component
public class Neo4jConnectionCheck implements ApplicationRunner {

    private final Neo4jClient neo4jClient;

    public Neo4jConnectionCheck(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    @Override
    public void run(ApplicationArguments args) {
        long result = neo4jClient.query("RETURN 1 AS ready")
            .fetchAs(Long.class)
            .one()
            .orElseThrow(() -> new IllegalStateException("Neo4j returned no result"));

        if (result != 1) {
            throw new IllegalStateException("Neo4j connection check failed");
        }
    }
}
~~~

When the application starts, Spring injects the configured Neo4jClient. The client runs a simple read query against the database selected in the Spring Data Neo4j configuration. In a real application, you can turn this check into a health indicator or integration test instead of running it on every startup.

After verifying the connection succeeds, you can use Browser to confirm the database and data:

~~~cypher
RETURN 1 AS ready;
SHOW DATABASES;
~~~

If you have access to the default database, the first query confirms Cypher execution; the second query lists the databases the account is permitted to view. Output depends on the account's privileges and DBMS configuration.

## Choosing the Right Connection URI per Environment

| Environment | Typical URI | Notes |
|---|---|---|
| Docker, application running on host | **bolt://localhost:7687** | The Bolt port must be published to the host |
| Docker, application on the same Compose network | **bolt://neo4j:7687** | **neo4j** is the service name in the Compose example |
| Neo4j Desktop or Server on the same machine | **bolt://localhost:7687** | Use the actual port if changed |
| Neo4j Aura | **neo4j+s://INSTANCE_ID.databases.neo4j.io** | Use the URI issued by Aura and keep TLS enabled |

**bolt://** is usually appropriate for a local DBMS on a development machine. **neo4j://** uses the driver's routing mechanism. Schemes with the **+s** suffix require TLS encryption and certificate verification; the **+ssc** suffix accepts self-signed certificates and should only be considered in controlled testing scenarios. With Aura, use the provided TLS URI.

If the application runs in the cloud or on a different machine from a local DBMS, **localhost** refers to the machine running the application. Use a hostname resolvable from that environment and configure networking accordingly. Opening a port on the host machine does not automatically make the database reachable from the Internet.

## Troubleshooting Common Connection Errors

| Symptom | Possible Cause | How to Check and Fix |
|---|---|---|
| Connection refused | DBMS is not started, wrong port, or port not published | Check container/DBMS status, logs, and port mappings |
| Authentication failed | Wrong username/password or password was changed | Re-verify via Browser or Cypher Shell; update application secrets |
| Application in container cannot reach **localhost:7687** | **localhost** points to the application container | Use the service hostname, such as **neo4j**, on the same Compose network |
| Cannot connect to Aura | Wrong URI, instance not ready, network access blocked, or TLS error | Re-copy the URI from Aura, check instance status and network policy; keep TLS enabled |
| Database not found | Wrong database name in config or account lacks permissions | Check **spring.data.neo4j.database** and user privileges |
| Container restarted but login still uses old password | Data volume was initialized earlier | Change the password via Neo4j admin workflow; **NEO4J_AUTH** only sets the password for fresh data |
| Port already allocated | Another process is already occupying port 7474 or 7687 | Stop the process using the port or change the host port in Compose |

When investigating errors, check in order: whether the DBMS is running, whether the port is listening, whether you can log in using a Neo4j tool, whether the URI from the application points to the right host and port, and finally the Spring Boot configuration. This isolates issues at the operations, network, authentication, or application layer.

## Security Principles for Development and Deployment Environments

- Change initial passwords and do not reuse sample passwords across environments.
- Never commit passwords, **.env** files, credentials, or URIs containing secrets.
- Only publish Neo4j ports to necessary addresses. For local databases, bind to loopback as shown in the Docker Compose example.
- Use TLS when connecting over untrusted networks. With Aura, keep the TLS URI provided by the service.
- Grant the application a user with the least required privileges; avoid using the admin account for all workloads if your operational model supports dedicated users.
- Never disable authentication or open the database publicly as a quick fix for connection errors.
- Use volumes or persistent storage for local databases; back up important data before deleting or upgrading environments.
- Pin the Neo4j version and verify compatibility with Spring Boot/Spring Data Neo4j before upgrading.

## Hands-On Exercise

Follow these steps in order to confirm your environment is ready:

1. Choose Docker, Neo4j Desktop/Server, or Aura and create an accessible database.
2. Sign in with Neo4j Browser or Cypher Shell and run **RETURN 1 AS ready;**.
3. Record the URI, username, database name, and where secrets are stored; do not put the password in Git.
4. Add **spring-boot-starter-data-neo4j** to your Spring Boot application.
5. Declare the **spring.neo4j** and **spring.data.neo4j.database** properties using environment variables.
6. Run the application and perform a connection check via Neo4jClient.
7. If the application and Neo4j both run via Docker Compose, try configuring the URI with the service name instead of **localhost**.

You have completed the setup step when the DBMS is ready, Cypher queries execute in Neo4j tools, and the Spring Boot application opens a connection to the right database. From there, you can proceed to declaring node entities, relationships, repositories, and Cypher queries in the application's data layer.
