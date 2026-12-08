# tomcat-users.xml and Scope of Use

`tomcat-users.xml` is an XML file that can be used as a source for declaring users and roles for Apache Tomcat's authentication mechanism. In common default configurations, Tomcat exposes this file as a `UserDatabase` resource, which `UserDatabaseRealm` then reads to authenticate identities and check roles. Applications such as Manager and Host Manager use roles to restrict administrative functions.

This file only takes effect when a Realm configuration and corresponding resource reference it. Creating a user in `tomcat-users.xml` does not automatically grant permissions to all applications, nor does it turn the file into a business user store for Java applications. Its effective scope depends on where the Realm is attached in Tomcat's structure and on the security constraints of web applications.

## 1. What Is `tomcat-users.xml` Used For?

Tomcat needs to determine two pieces of information when a user accesses a protected resource:

- **Authentication:** who is the user and are their credentials valid?
- **Authorization:** does the user have the required role to access the resource or perform that action?

`tomcat-users.xml` can contain `<user>` and `<role>` declarations. The Realm uses `UserDatabase` to look up users, verify credentials, and return the user's roles. The security component of the application or administrative app then matches those roles against its access policy.

Common use cases:

- Creating accounts with permission to access Tomcat Web Application Manager.
- Creating accounts for Host Manager to manage virtual hosts.
- Providing roles for a Java web application using container-managed security.
- Using a simple file-based user/role source in development environments or a small-scale Tomcat instance.

This is a file-based user database mechanism suited for simple setups. For multi-server systems requiring centralized management, account lifecycle, MFA, auditing, or identity synchronization, consider LDAP, JDBC Realm, JAAS, SSO, or an appropriate IAM system.

## 2. File Location and Relationship to `CATALINA_BASE`

In standard Tomcat installations, the file is located at:

```text
$CATALINA_BASE/conf/tomcat-users.xml
```

Example for an instance:

```text
/srv/tomcat/orders/
├── conf/
│   ├── server.xml
│   ├── context.xml
│   └── tomcat-users.xml
├── logs/
├── webapps/
└── ...
```

The default path is usually declared in `GlobalNamingResources` with `pathname="conf/tomcat-users.xml"`. This relative path is resolved against `CATALINA_BASE`. Consequently, if multiple instances share `CATALINA_HOME` while having separate `CATALINA_BASE` directories, each instance can have its own user database file.

Do not assume the file always resides in `CATALINA_HOME/conf`. When inspecting a running instance, identify the exact `CATALINA_BASE` and check `pathname` in the `UserDatabase` resource configuration.

## 3. XML Structure: Users and Roles

A simple file can declare roles first and then users:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<tomcat-users xmlns="http://tomcat.apache.org/xml"
              xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
              xsi:schemaLocation="http://tomcat.apache.org/xml tomcat-users.xsd"
              version="1.0">

    <role rolename="manager-gui" />
    <role rolename="manager-status" />
    <role rolename="APP_SUPPORT" />

    <user username="ops-gui"
          password="CHANGE_ME_USE_A_SECURE_CREDENTIAL"
          roles="manager-gui,manager-status" />

    <user username="support-reader"
          password="CHANGE_ME_USE_A_SECURE_CREDENTIAL"
          roles="APP_SUPPORT" />
</tomcat-users>
```

This is a structural example for learning, not credentials suitable for production. Replace them with securely managed credentials, restrict file read permissions, and configure an appropriate credential mechanism. Do not commit real passwords to Git or share this file over insecure channels.

Key elements:

| Element / attribute | Meaning |
|---|---|
| `<tomcat-users>` | Root element of the user database file |
| `<role rolename="..." />` | Declares a role with a specific name |
| `<user>` | Declares an account |
| `username` | Login username |
| `password` | Credential stored in a format supported by the configured Realm/CredentialHandler |
| `roles` | Comma-separated list of roles assigned to the user |

A role is an identifier string. Tomcat does not automatically infer that `admin`, `operator`, or `readOnly` carries a fixed set of permissions. Actual permissions are determined by which role the application or administrative component requires in its security constraints.

## 4. How Tomcat Reads the File via `UserDatabase` and `UserDatabaseRealm`

In common configurations, there are two linked steps:

1. `GlobalNamingResources` creates a resource named `UserDatabase`, using `MemoryUserDatabaseFactory` to read the XML data.
2. `UserDatabaseRealm` references that resource via the `resourceName` attribute and uses the users/roles in the database during authentication.

Abbreviated configuration example in `conf/server.xml`:

```xml
<Server port="8005" shutdown="SHUTDOWN">

    <GlobalNamingResources>
        <Resource name="UserDatabase"
                  auth="Container"
                  type="org.apache.catalina.UserDatabase"
                  description="User database for Tomcat"
                  factory="org.apache.catalina.users.MemoryUserDatabaseFactory"
                  pathname="conf/tomcat-users.xml" />
    </GlobalNamingResources>

    <Service name="Catalina">
        <Engine name="Catalina" defaultHost="localhost">
            <Realm className="org.apache.catalina.realm.LockOutRealm">
                <Realm className="org.apache.catalina.realm.UserDatabaseRealm"
                       resourceName="UserDatabase" />
            </Realm>

            <Host name="localhost" appBase="webapps">
            </Host>
        </Engine>
    </Service>
</Server>
```

This example illustrates component placement and relationships; keep Connectors, Hosts, listeners, and other attributes appropriate for your actual instance when applying. Do not replace an entire production `server.xml` with this abbreviated snippet.

Role of each component:

- `GlobalNamingResources` declares the resource at the Server scope.
- `MemoryUserDatabaseFactory` creates the `UserDatabase` from the specified XML file.
- `UserDatabaseRealm` uses `UserDatabase` to look up users and roles.
- `LockOutRealm` wraps the inner Realm and can temporarily lock accounts after multiple failed authentication attempts per its configuration.

The `UserDatabase` name in `resourceName` must match the resource name. If the resource is renamed while the Realm still references the old name, the Realm cannot initialize the user database source properly.

`UserDatabaseRealm` is one type of Realm. A Realm is the component that authenticates and provides role principals to the container; it does not directly dictate the entire UI or feature set a user sees. The application itself still needs to declare resource protection policies.

## 5. Effective Scope of a Realm

An important point is that where a Realm is attached determines the scope of applications that use it. In Tomcat's architecture, a Realm can be configured at Container levels such as Engine, Host, or Context.

| Where Realm is attached | Typical effective authentication scope |
|---|---|
| `Engine` | Hosts and Contexts under the Engine, except where overridden by a specific Realm |
| `Host` | Contexts under the Host, except Contexts with their own Realm |
| `Context` | Only the corresponding web application |

For example, when `UserDatabaseRealm` is attached inside `Engine`, applications on Hosts belonging to that Engine can use the same user database source via Realm inheritance. If a Realm is attached only inside a single Context, it is restricted to that application.

This explains why a user may be able to authenticate across multiple applications yet only be allowed to perform specific functions. The Realm provides identity and roles; each application decides which roles are accepted for its URLs or operations.

A `tomcat-users.xml` file does not automatically become the account store for the entire JVM simply by existing on disk. There must be a `UserDatabase` resource and a Realm referencing the right file, and the application must use container-managed security or a corresponding integration mechanism.

## 6. Roles for Tomcat Manager

Tomcat Web Application Manager is the administrative application for managing web applications deployed on an instance. Common roles:

| Role | Primary permission |
|---|---|
| `manager-gui` | Access the Manager HTML interface |
| `manager-script` | Use the Manager text/script interface |
| `manager-jmx` | Use the Manager JMX proxy interface |
| `manager-status` | View the Manager status page |

Example creating a GUI-only account:

```xml
<role rolename="manager-gui" />
<user username="tomcat-operator"
      password="REPLACE_WITH_SECURE_CREDENTIAL"
      roles="manager-gui" />
```

An automation account may need `manager-script` to call text endpoints, but a separate account should be used:

```xml
<role rolename="manager-script" />
<user username="deployment-bot"
      password="REPLACE_WITH_SECRET_FROM_VAULT"
      roles="manager-script" />
```

Do not assign `manager-gui` and `manager-script` to the same user. The GUI interface has CSRF protection; granting the script role to the same identity can weaken that protective boundary. Separating GUI and automation accounts limits privileges and provides clearer auditing.

`manager-status` is suitable for accounts that only need to view status. Do not grant `manager-script` or `manager-jmx` if the task does not require those interfaces. Manager permissions are highly sensitive because they can deploy, stop, reload, or manipulate applications.

## 7. Roles for Host Manager

Host Manager is the application for managing virtual hosts in Tomcat. Common roles:

| Role | Primary permission |
|---|---|
| `admin-gui` | Access the Host Manager HTML interface |
| `admin-script` | Use the Host Manager text/script interface |

Example:

```xml
<role rolename="admin-gui" />
<user username="host-admin"
      password="REPLACE_WITH_SECURE_CREDENTIAL"
      roles="admin-gui" />
```

If automating Host Manager operations, create a separate account with `admin-script` and restrict caller sources to an administrative network or trusted deployment system. Do not assign both `admin-gui` and `admin-script` to the same account; preserve the GUI/script separation per Tomcat's security guidelines.

Manager and Host Manager roles do not substitute for one another. `manager-gui` does not automatically grant permission to manage Host Manager; `admin-gui` does not automatically grant permission to deploy applications in Manager.

## 8. Using Roles in a Java Web Application

A Java web application can declare its roles in `WEB-INF/web.xml` and use container-managed security. The Realm authenticates the user, and then the container compares the user's roles against requirements in security constraints.

Example protecting the URL `/admin/*` with role `APP_ADMIN`:

```xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Admin area</web-resource-name>
        <url-pattern>/admin/*</url-pattern>
    </web-resource-collection>
    <auth-constraint>
        <role-name>APP_ADMIN</role-name>
    </auth-constraint>
</security-constraint>

<login-config>
    <auth-method>BASIC</auth-method>
    <realm-name>Orders Application</realm-name>
</login-config>

<security-role>
    <role-name>APP_ADMIN</role-name>
</security-role>
```

The user is declared with the corresponding role in `tomcat-users.xml`:

```xml
<role rolename="APP_ADMIN" />
<user username="orders-admin"
      password="REPLACE_WITH_SECURE_CREDENTIAL"
      roles="APP_ADMIN" />
```

Role names must match exactly between the user database and the application. If the application requires `APP_ADMIN` while the user only has `ADMIN`, authentication may succeed while authorization is still denied.

The example uses `BASIC` to illustrate configuration. `BASIC` sends credentials in a Base64-encoded header, not encrypted securely. Only use it over TLS and consider `FORM` or modern authentication mechanisms according to application requirements. If the application uses Spring Security with its own user store, `tomcat-users.xml` does not automatically become Spring Security's user source; explicit integration must be configured.

## 9. Credentials and Password Protection

In simple XML examples, the `password` attribute may contain plaintext strings. This poses a risk if the file is read without authorization, committed to a repository, or stored in unprotected backups. Protect the file, parent directory, backups, and access-granting processes.

Tomcat Realms support `CredentialHandler` to verify credentials using a configured mechanism, such as `MessageDigestCredentialHandler`. If using hashed form, the value stored in the user database must be generated with the exact algorithm, salt, iteration count, and format required by the handler. You cannot simply enable the handler while keeping plaintext passwords and expect Tomcat to infer how to convert them.

Example handler placement inside Realm:

```xml
<Realm className="org.apache.catalina.realm.UserDatabaseRealm"
       resourceName="UserDatabase">
    <CredentialHandler
        className="org.apache.catalina.realm.MessageDigestCredentialHandler"
        algorithm="SHA-256" />
</Realm>
```

This is a conceptual configuration example; verify properties and credential-generation tools for your running Tomcat version. A fast hash without proper salting can still be vulnerable to offline cracking if the file is leaked. For production, choose a password hashing mechanism with salt and appropriate computational cost supported by your version, or use a dedicated identity system.

Do not use example strings like `CHANGE_ME` or `REPLACE_WITH...` as real passwords. Do not pass passwords on the command line where they can be captured in process lists or audit logs. Prefer secret managers, least-privilege file permissions, and credential rotation procedures.

## 10. File Management and Updating Users/Roles

When changing users or roles:

1. Identify the actually running instance and `CATALINA_BASE`.
2. Check which file the `UserDatabase` resource points to.
3. Check which Realm references the resource and whether that Realm is attached at Engine, Host, or Context.
4. Back up the file per security policy, then make valid XML edits granting only necessary roles.
5. Check read permissions for the Tomcat service account and write permissions if the database configuration allows saving changes.
6. Apply changes according to the reload/restart mechanism and Tomcat version in use; read logs to confirm `UserDatabase`/Realm loaded cleanly.
7. Test logging in with the provisioned account and verify the account has no unintended roles.

Do not assume every edit to `tomcat-users.xml` takes effect immediately. Reload and save behavior depends on the database type, resource attributes, Realm, and version. When uncertain, use a controlled reload/restart procedure in the appropriate environment and verify with logs plus an actual authentication test.

If `UserDatabase` is configured as writable, certain administrative operations may update the database and write back to the file. If the file or resource is configured as read-only, modifying users via administrative UIs may be rejected. Do not grant write permission to the file just to make an operation succeed without evaluating account-modification risks.

## 11. Distinguishing `tomcat-users.xml` from Other Identity Sources

| Mechanism | Identity source | Best suited when |
|---|---|---|
| `UserDatabaseRealm` | UserDatabase, usually from `tomcat-users.xml` | Simple instance, few users, file configuration needed |
| `MemoryRealm` | XML user file loaded into memory per Realm config | Simple file auth need, no manageable UserDatabase resource required |
| `JDBCRealm` | User/role tables in a relational database | Identities managed in a database |
| `JNDIRealm` | Directory service such as LDAP via JNDI | Centralized identity integration |
| `JAASRealm` | JAAS login module mechanism | Organization already has JAAS LoginModules |
| `CombinedRealm` | Combines multiple Realms | Multiple authentication sources or fallback policy needed |

Realms differ in configuration and capabilities. Choose a Realm based on identity source and governance model; do not use `tomcat-users.xml` as a substitute for LDAP or IAM when the organization needs centralized management, account synchronization, and auditing across multiple systems.

## 12. Scope and Limitations When Running Multiple Instances

If three Tomcat instances share `CATALINA_HOME` while each has its own `CATALINA_BASE`, each instance can point to a different `tomcat-users.xml`. User `ops-gui` on instance A does not automatically exist on instance B if B uses a different database file.

This has several consequences:

- Adding or revoking accounts must be performed on every database source the user accesses.
- Passwords and roles can drift across instances without a synchronization process.
- Administrative accounts on one instance do not implicitly administer other instances.
- If unified identities across multiple instances are needed, switch to a centralized authentication source rather than uncontrolled manual file copying.

Even if instances read the same file on a shared filesystem, evaluate caching, concurrent writes, file locking, permissions, and database save behavior. Do not use a shared file as a distributed identity store without explicit design and support.

## 13. Common Errors and Investigation

| Symptom | Possible cause | Inspection step |
|---|---|---|
| Manager returns 403 after login | User lacks `manager-gui` role or is accessing the wrong interface | Check user roles and roles required by Manager |
| Manager returns 401 or browser keeps prompting for password | Wrong credentials, Realm failed to load user database, or request didn't hit the right instance | Check Realm logs, `resourceName`, `pathname`, username, and target instance |
| Host Manager returns 403 | Missing `admin-gui` or `admin-script` accordingly | Check which interface is used and assigned roles |
| User authenticates but app still returns 403 | Role mismatches security constraint or app requires a different role | Compare role names in `web.xml`, user database, and security config |
| XML edit causes startup failure | Malformed XML, wrong namespace, or unreadable file | Check parse logs, file permissions, and XML structure |
| New user has no effect | Edited wrong `CATALINA_BASE`, Realm uses a different resource, or database not reloaded | Check `pathname`, `resourceName`, Realm scope, and startup logs |
| One instance has the user but another does not | Each instance uses a different `UserDatabase` | Check `CATALINA_BASE` and `pathname` of each instance |
| Cannot update user via admin tool | `UserDatabase` is read-only or file lacks write permission | Check resource attributes, `readonly`, and service account permissions |

During investigation, distinguish authentication errors from authorization errors. HTTP 401 typically relates to unaccepted identity or credentials; HTTP 403 typically indicates the request reached the application but the user lacks necessary permissions or was denied by an access policy. Status codes alone are not always sufficient to conclude the root cause; read logs and inspect actual configuration.

## 14. Security Principles When Using `tomcat-users.xml`

- Remove or disable sample accounts and default credentials before putting an instance into live use.
- Grant only specific required roles; do not assign all administrative roles to one shared account.
- Separate GUI, script, and monitoring accounts; do not share one credential between human operators and automated pipelines.
- Restrict access to Manager and Host Manager via a management network, reverse proxy, or `RemoteAddrValve`/`RemoteCIDRValve` per appropriate configuration.
- Use HTTPS/TLS for administrative interfaces and all credential transmission flows.
- Protect the XML file and backups with least-privilege filesystem permissions; do not commit passwords to Git.
- Configure `CredentialHandler` and hash formats according to the version; test authentication before broad rollout.
- Monitor failed login logs, account lockouts, and administrative actions; rotate credentials upon personnel changes or suspected exposure.
- Do not treat `tomcat-users.xml` as a business user store or organization-wide SSO mechanism.

## 15. Knowledge Self-Check

1. If `tomcat-users.xml` exists, does Tomcat automatically use it? Which configuration components are needed for the file to become an authentication source?
2. How are `GlobalNamingResources`, the `UserDatabase` resource, and `UserDatabaseRealm` linked together?
3. If a Realm is attached at the Engine level, how does its effective scope differ from a Realm attached at a single Context?
4. Why should an account using `manager-gui` be separated from an account using `manager-script`?
5. A user logs in successfully but gets a 403 when accessing `/admin/*`. Which roles and security constraints should be checked?
6. Three Tomcat instances have separate `CATALINA_BASE` directories. How can you determine whether they share the same or use different user databases?
7. Why is storing plaintext passwords in the XML file risky, and what conditions are needed when switching to credential hashes?

## 16. Conclusion

`tomcat-users.xml` supplies users and roles for a `UserDatabase` consumed by a Realm. `GlobalNamingResources` can publish the file via the `UserDatabase` resource; `UserDatabaseRealm` authenticates users and provides roles to the container. Attaching the Realm at Engine, Host, or Context determines the scope of applications using that identity source. Manager and Host Manager require dedicated administrative roles; Java web applications can declare their own roles and security constraints. For secure operation, protect credentials, restrict permissions, verify the target instance, and transition to centralized authentication sources when scale or governance requirements exceed what an XML file can provide.
