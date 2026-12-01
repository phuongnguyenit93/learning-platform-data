# Running Liquibase with Docker and Mounting the Changelog Directory

## 1. Objectives and Context

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, Liquibase manages schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history. When running via Docker, a development team can execute Liquibase inside a container pinned to a chosen tool version while keeping changelog code in the repository on the host or inside a pipeline workspace.

This lesson explains how to prepare Docker, pull a Liquibase image, mount a changelog directory from the host into the container, connect to a database, run validation and deployment commands, and organize configuration with Docker Compose. The focus is on making file paths, networking, and connection details explicit so the same migration suite can run reliably in both development and CI/CD.

After completing this lesson, you will be able to:

- Select and pin a Liquibase container image version appropriate for your project.
- Map a host changelog directory to a deterministic path inside the container.
- Ensure the master changelog, included files, SQL scripts, and reference data are all accessible inside the container.
- Connect the Liquibase container to a database container or an external database.
- Run `validate`, `status`, `update-sql`, and `update` in a controlled manner.
- Distinguish bind mounts from named volumes, handle file read permissions, and avoid exposing credentials.

## 2. Why Run Liquibase in a Container?

Liquibase is a Java tool. Installing it directly on every developer machine requires synchronizing Java, Liquibase CLI, and JDBC driver versions across the team. A container packages the runtime alongside the exact tool version, helping commands behave consistently across personal machines and pipelines.

A common model consists of three components:

1. **Repository** containing the changelog and related assets such as SQL, CSV, or configuration files.
2. **Liquibase container** reading the changelog from a mounted directory and connecting to the database via JDBC.
3. **Database** running in its own container or hosted on a database server.

The Liquibase container is typically a one-shot container: it runs `validate`, generates preview SQL, or executes `update`, and then exits. The database has its own lifecycle and persists data in its own volume. Because the changelog directory is version-controlled source code, it is usually bind-mounted from the host into the container as read-only.

Data flow diagram:

~~~mermaid
flowchart LR
    A["Repository on host<br/>db/changelog"] -->|"Bind mount, read-only"| B["Liquibase container"]
    B -->|"JDBC over Docker network"| C["Database container or DB server"]
    B --> D["Logs and command output"]
~~~

Containers do not automatically see all files on the host. Only explicitly mounted paths appear inside the container filesystem. Therefore, the changelog path passed to Liquibase must be the path inside the container, not the path on the host machine.

## 3. Preparing the Project Structure

A simple structure might look like:

~~~text
my-service/
├── compose.yaml
├── .env
├── .gitignore
├── db/
│   └── changelog/
│       ├── db.changelog-master.yaml
│       ├── changes/
│       │   ├── 001-create-customer.yaml
│       │   └── 002-add-customer-status.yaml
│       └── data/
│           └── reference-countries.csv
└── src/
    └── main/
        └── java/
~~~

The master changelog loads child files using relative paths:

~~~yaml
databaseChangeLog:
  - include:
      file: changes/001-create-customer.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/002-add-customer-status.yaml
      relativeToChangelogFile: true
~~~

A changeset can reference SQL or CSV files. For example, a changeset using `loadData` may point to a data file inside the `data` directory. In that case, mounting only the master changelog without the `changes` or `data` directories will prevent Liquibase from finding referenced files.

The practical rule is to mount the entire root directory containing the master changelog and every resource referenced by it. Preserve the directory structure when mapping into the container. If you change the layout, re-check all `include`, `sqlFile`, `loadData`, and other file references.

## 4. Choosing the Image and Liquibase Version

The official image is typically named **liquibase/liquibase**. Choose a specific version tag rather than relying on a floating tag like `latest`. Pinning the tag lets the team know the exact Liquibase version used in each run, supporting reproducible results and easier investigation of differences between deployments.

Example pulling an image with a specific tag:

~~~bash
docker pull liquibase/liquibase:4.31.1
~~~

The tag `4.31.1` here is only an illustration. Choose a version approved by your project and verify compatibility with existing changelogs, Java runtime, JDBC driver, and DBMS. In pipelines, pin both the image tag and pull policy so runs do not silently switch versions.

Inspect the image:

~~~bash
docker image inspect liquibase/liquibase:4.31.1
docker run --rm liquibase/liquibase:4.31.1 --version
~~~

Liquibase requires a JDBC driver matching your DBMS. Some images bundle drivers for popular databases, but never assume every driver or driver version is included in your chosen tag. Check the documentation for the selected image and test connectivity against your exact DBMS. If a driver is missing, you can build a custom image extending the pinned Liquibase base image and add the driver JAR to the classpath as documented by the image.

Example Dockerfile for a custom image:

~~~dockerfile
FROM liquibase/liquibase:4.31.1
COPY drivers/postgresql-42.7.4.jar /liquibase/lib/
~~~

Store drivers in your repository or build context according to project policy. Do not download unverified drivers at container runtime. When upgrading a driver, verify compatibility with Java, Liquibase, and the database server version.

## 5. Bind Mount: Exposing the Host Changelog to the Container

A **Bind mount** maps a real directory or file on the host to a path inside the container. This is well suited for letting Liquibase read changelogs managed by the development team in Git.

General syntax:

~~~bash
docker run --rm \
  --mount type=bind,source=/absolute/path/to/db/changelog,target=/liquibase/changelog,readonly \
  liquibase/liquibase:4.31.1 \
  --version
~~~

In this example:

- `source` is the absolute path on the host.
- `target` is the path that appears inside the container.
- `readonly` mounts the directory in read-only mode.
- `--rm` removes the temporary container once the command exits; the image and host files remain intact.

When the project directory is mounted, the master changelog inside the container has the path:

~~~text
/liquibase/changelog/db.changelog-master.yaml
~~~

Accordingly, the Liquibase command must reference this path or a path relative to the container's working directory. For example:

~~~bash
--changelog-file=/liquibase/changelog/db.changelog-master.yaml
~~~

Never pass a host path such as `/home/user/project/db/changelog/db.changelog-master.yaml` to the CLI if that path does not exist inside the container.

### 5.1. Running on Linux or macOS

Assuming the terminal is at the project root directory, you can run:

~~~bash
docker run --rm \
  --mount "type=bind,source=$PWD/db/changelog,target=/liquibase/changelog,readonly" \
  liquibase/liquibase:4.31.1 \
  --changelog-file=/liquibase/changelog/db.changelog-master.yaml \
  validate
~~~

The command above only checks the changelog with `validate`. To connect to a database, supply the JDBC URL and credentials via secure configuration. The example below illustrates passing them as environment variables into the container:

~~~bash
docker run --rm \
  --mount "type=bind,source=$PWD/db/changelog,target=/liquibase/changelog,readonly" \
  -e LIQUIBASE_COMMAND_URL="$LIQUIBASE_URL" \
  -e LIQUIBASE_COMMAND_USERNAME="$LIQUIBASE_USERNAME" \
  -e LIQUIBASE_COMMAND_PASSWORD="$LIQUIBASE_PASSWORD" \
  liquibase/liquibase:4.31.1 \
  --changelog-file=/liquibase/changelog/db.changelog-master.yaml \
  status --verbose
~~~

`LIQUIBASE_COMMAND_URL`, `LIQUIBASE_COMMAND_USERNAME`, and `LIQUIBASE_COMMAND_PASSWORD` are the environment variable conventions used to configure command parameters in the official Liquibase image. Check the environment variable conventions for the exact image version you use. Never hardcode passwords directly into the repository or committed compose files.

### 5.2. Running on Windows PowerShell

With Docker Desktop, use the absolute path provided by PowerShell to avoid slash and drive-letter mistakes:

~~~powershell
docker run --rm --mount "type=bind,source=$($PWD.Path)\db\changelog,target=/liquibase/changelog,readonly" liquibase/liquibase:4.31.1 --changelog-file=/liquibase/changelog/db.changelog-master.yaml validate
~~~

If the project resides on a drive or in a directory containing spaces, keep the entire mount value inside double quotes as shown. Docker Desktop must be configured to allow file sharing for that drive or directory. If the mount fails, check the host path, Docker Desktop file-sharing settings, and the Docker error message.

### 5.3. Mounting Other Resources

If the changelog references SQL, CSV, or additional YAML files, mount the parent directory containing all of them. For instance, mounting only the master changelog without the `changes` directory lets Liquibase read the root file, only to fail when resolving includes.

If Liquibase needs to write reports or output files, create a separate writable mount specifically for the output directory. Do not grant write access to the entire changelog directory just because one task outputs a report. Keep read-only inputs strictly separated from writable output directories.

## 6. Connecting to a Database from the Liquibase Container

Liquibase connects to the database via a JDBC URL. The server address must resolve from inside the container's network namespace.

- If the database runs in another service of the same Docker Compose stack, use the service name as the hostname, e.g., `jdbc:postgresql://db:5432/app`.
- If the database runs directly on the host machine, `localhost` inside the Liquibase container points to the container itself. On Docker Desktop, `host.docker.internal` can typically be used to reach the host.
- If the database runs on an external host, use a hostname/IP and port reachable from the Docker network; verify DNS, firewalls, TLS, and access privileges.
- If two containers are started separately with `docker run`, they must share a Docker network to reach each other by container name or alias.

Do not use `localhost` in the JDBC URL when the database runs in another container. For example, with a Compose service named `db`, the correct URL typically looks like:

~~~text
jdbc:postgresql://db:5432/app
~~~

Port 5432 is the port inside the Compose network. Even if Compose publishes the database port to the host as `5433:5432`, the Liquibase container still uses internal port `5432` when connecting to service `db`. Port `5433` is only for applications running directly on the host.

The Liquibase account should have only the privileges needed to create or modify schemas and data. Avoid using a database-wide superuser account across all environments. In production, enforce least privilege, centralized secret management, and strict controls over who is permitted to run migrations.

## 7. Running with Docker Compose

Docker Compose lets you declare the database, Liquibase, networks, volumes, and environment variables in a single configuration. The example below creates PostgreSQL for development and an on-demand Liquibase service.

~~~yaml
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_DB: app
      POSTGRES_USER: app_migrator
      POSTGRES_PASSWORD: $DB_PASSWORD
    ports:
      - "5432:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app_migrator -d app"]
      interval: 5s
      timeout: 3s
      retries: 20
    volumes:
      - postgres-data:/var/lib/postgresql/data

  liquibase:
    image: liquibase/liquibase:4.31.1
    profiles: ["migration"]
    depends_on:
      db:
        condition: service_healthy
    environment:
      LIQUIBASE_COMMAND_URL: jdbc:postgresql://db:5432/app
      LIQUIBASE_COMMAND_USERNAME: app_migrator
      LIQUIBASE_COMMAND_PASSWORD: $DB_PASSWORD
    volumes:
      - type: bind
        source: ./db/changelog
        target: /liquibase/changelog
        read_only: true

volumes:
  postgres-data:
~~~

Create a `.env` file in the same directory as `compose.yaml` to supply `DB_PASSWORD` to Compose:

~~~text
DB_PASSWORD=replace-with-a-local-development-secret
~~~

Never commit a `.env` file containing real passwords. Add `.env` to `.gitignore` and use a secret manager or proper secrets mechanism when deploying to shared environments. Environment variables are convenient for local development but can show up in container metadata or diagnostic dumps; do not treat them as a secure secret store for every environment.

The Liquibase service uses the `migration` profile so it does not automatically launch as a long-running service when starting the whole stack. It waits until the database is healthy, runs a single command, and exits. Example commands:

~~~bash
docker compose up -d db
docker compose run --rm liquibase --changelog-file=/liquibase/changelog/db.changelog-master.yaml validate
docker compose run --rm liquibase --changelog-file=/liquibase/changelog/db.changelog-master.yaml status --verbose
docker compose run --rm liquibase --changelog-file=/liquibase/changelog/db.changelog-master.yaml update-sql
docker compose run --rm liquibase --changelog-file=/liquibase/changelog/db.changelog-master.yaml update
~~~

`update-sql` generates preview SQL for review, while `update` actually applies the migration. Before running `update` on a shared environment, review the generated SQL, verify the target database, contexts/labels, account privileges, and rollback plan. For PostgreSQL in this example, the `postgres-data` volume preserves database data when containers are replaced; the changelog bind mount only supplies migration code and is not where database data is stored.

## 8. Distinguishing Bind Mounts and Named Volumes

| Criterion | Bind Mount | Named Volume |
|---|---|---|
| Data source | A specific path on the host | Storage area managed by Docker |
| Common use case | Sharing source code, changelogs, configuration, or outputs | Persisting database and application data long term |
| Host synchronization | Files are directly visible in the host directory | No corresponding project directory on host for direct editing |
| Access mode | Can be mounted read-only | Can be configured read-only or read/write |
| Lifecycle | Depends on host files/directories | Independent of containers; persists across container recreations |

Changelogs should be bind-mounted because they are source files requiring code review and Git tracking. PostgreSQL data should reside in a named volume so it is not lost when the database container is recreated. Never use a named volume as a substitute for a changelog repository if the team needs to edit files directly on the host and review changes via Git.

One important distinction: `--rm` only deletes the container after the command finishes, not named volumes. `docker compose down` also does not remove named volumes unless explicitly requested with `-v`. Be careful when deleting volumes, as database volumes may contain data that must be preserved.

## 9. Safe Verification and Deployment Workflow

You can structure a Liquibase container workflow in these steps:

1. **Verify the image:** confirm the pinned Liquibase tag, JDBC driver, and compatibility with the database.
2. **Verify mounts:** confirm the master changelog and all included, SQL, and CSV files are readable at their container paths.
3. **Verify connectivity:** confirm the JDBC URL uses the right hostname/port on the container network and the account has appropriate privileges.
4. **Validate:** run `liquibase validate` to catch changelog structural issues before deployment.
5. **Check status:** run `status --verbose` to see which changesets are pending and inspect active contexts/labels.
6. **Review SQL:** run `update-sql`, and save or inspect the planned SQL per your project's review process.
7. **Deploy:** run `update` only after confirming the target database and having an incident recovery plan.
8. **Verify outcome:** inspect container logs, DATABASECHANGELOG, actual schema, and post-migration application behavior.

In a CI/CD pipeline, check out the repository in one step, then run the Liquibase container with the changelog directory mounted from the pipeline workspace. Database secrets are supplied via the CI/CD secret store. Separate privileges between the changelog validation job and the database deployment job if your workflow requires approvals. Pinning the image tag and logging the Liquibase version aids run traceability.

If a Spring Boot application also runs Liquibase on startup, agree on a single owner for executing migrations. When the pipeline already runs migrations via a dedicated container, Spring Boot may need Liquibase auto-run disabled at application startup to avoid two processes sharing deployment responsibility. Conversely, if Spring Boot is the chosen migration runner, do not run an additional standalone Liquibase container for the same release.

## 10. Troubleshooting Common Errors

| Symptom | Common Cause | Where to Check |
|---|---|---|
| Master changelog not found | CLI was passed a host path or mount target is wrong | Run a temporary `docker run` to list files and confirm the file resides under `/liquibase/changelog` |
| Included/SQL/CSV file not found | Only root file was mounted, omitting subdirectories, or relative path is wrong | Mount the root directory preserving structure; check `relativeToChangelogFile` |
| Database connection refused | JDBC URL uses `localhost`, DB is not ready, or wrong port | Use the Compose service name; wait for healthcheck and check internal port |
| Unknown host | Containers are not on the same network or wrong hostname | Check Docker network, service name, DNS, and Compose configuration |
| No suitable driver / driver class not found | JDBC driver is missing from the image or classpath | Verify drivers in the image tag; build a custom image with the compatible driver |
| Permission denied | Docker lacks permission to read host folder or file permissions are wrong | Check drive sharing, ACLs, and read permissions; grant only minimum needed |
| Changelog parse error | Invalid YAML/XML syntax, encoding, or incompatible Liquibase version | Run `validate`, inspect the file and CLI version |
| Update halted | Failed precondition, SQL error, or schema drift | Read logs and DATABASECHANGELOG; compare schemas before retrying |
| Container exits with non-zero code | Liquibase command failed | Check exit code and logs; never treat container exit as migration success |

When debugging paths, you can run a temporary container to list mounted files:

~~~bash
docker run --rm \
  --mount "type=bind,source=$PWD/db/changelog,target=/liquibase/changelog,readonly" \
  --entrypoint sh \
  liquibase/liquibase:4.31.1 \
  -c "find /liquibase/changelog -maxdepth 4 -type f -print"
~~~

If a custom image lacks a shell or `find`, use an equivalent tool available in the image or inspect the mount using a separate diagnostic image. Never install extra debugging tools into production containers temporarily.

When an `update` fails, never delete DATABASECHANGELOG or DATABASECHANGELOGLOCK blindly just to retry. Check whether the command partially applied changes, whether the database supports transactions for those operations, and how Liquibase recorded changesets. Only after understanding the actual state should you decide to fix the root cause, perform a verified rollback, or write a corrective changeset.

## 11. Pre-Flight Checklist for Docker Migrations

- [ ] Liquibase image uses a specific, tested version tag.
- [ ] A JDBC driver compatible with the DBMS is available inside the image.
- [ ] The master changelog directory is bind-mounted to the exact target path.
- [ ] All included files, SQL scripts, and reference data are inside the mount.
- [ ] The changelog is mounted read-only if Liquibase only needs read access.
- [ ] The JDBC URL uses a hostname and port reachable from inside the container.
- [ ] The database is ready before running migration commands.
- [ ] Credentials are supplied via environment variables or a secret manager, never committed to Git.
- [ ] `validate`, `status`, and `update-sql` have been run/reviewed per process.
- [ ] Only one owner is designated to execute migrations per deployment.
- [ ] Outcomes are verified via logs, DATABASECHANGELOG, and the actual schema.

## 12. Key Takeaways

A Docker image provides a version-pinned Liquibase runtime; a bind mount exposes changelogs from your repository into the container filesystem; and the JDBC URL plus Docker network determine which database the container reaches. When you mount the proper root directory, preserve relative paths, and supply the right driver and secrets, the team can run the exact same migration suite across developer machines and pipelines.

Keep changelog code separate from database data: changelogs are version-controlled inputs and usually read-only inside the Liquibase container, whereas databases store data in dedicated volumes or managed storage services. Before running `update`, always verify that files are mounted properly, the connection points to the right database, and the planned SQL has been reviewed.
