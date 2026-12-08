# JNDIRealm and Identity System Integration

## 1. Learning objectives

Apache Tomcat can use accounts and groups from an enterprise identity system to authenticate users of Java web applications. Instead of managing separate passwords inside each WAR, Tomcat can connect to an LDAP directory or Microsoft Active Directory (AD), verify login credentials, and translate group memberships into roles for container-managed authorization.

This lesson focuses on `JNDIRealm`, an implementation of the `org.apache.catalina.Realm` interface in Tomcat. It is a component that integrates LDAP via the Java Naming and Directory Interface (JNDI)—not a full Single Sign-On (SSO) system and not synonymous with a JNDI DataSource.

After this lesson, you will be able to:

- Distinguish between a Realm, Authenticator, Principal, roles, and Servlet security constraints.
- Describe the flow by which Tomcat authenticates a username/password via LDAP bind and queries groups.
- Read and write `JNDIRealm` configurations for OpenLDAP or AD using `userPattern` or `userSearch`.
- Map LDAP groups to roles and use `request.isUserInRole`, `getUserPrincipal`, or `web.xml` to enforce permissions.
- Choose Realm placement at Engine, Host, or Context and handle multiple applications sharing a directory.
- Protect Tomcat–LDAP connections with LDAPS/StartTLS, truststores, service accounts, and secret management.
- Recognize the limits of `JNDIRealm` regarding SSO, OIDC, SAML, MFA, and immediate permission revocation.
- Diagnose bad DNs, failed binds, mismatched search filters, empty roles, TLS certificate errors, and LDAP timeouts.
- Design rollouts, high availability, testing, and monitoring in production environments.

The examples use Tomcat 10.1, Java 17, and Jakarta Servlet API 6.0. Do not use real passwords, real enterprise DNs, or real personal information in documentation. The `example.internal` domain names are illustrative.

## 2. Five concepts to keep separate

| Concept | Responsibility | Example |
|---|---|---|
| Authenticator | Handles HTTP/Servlet login flows, collects credentials from the client, and calls the Realm | BASIC, FORM, CLIENT-CERT |
| Realm | Authenticates identity and supplies the role set for Tomcat access decisions | `JNDIRealm`, `DataSourceRealm` |
| JNDI | Java API for accessing naming/directory services and resources | LDAP directory via JNDI provider |
| Directory / IdP | Authoritative store for users, groups, credentials, and account policies | OpenLDAP, Microsoft AD |
| Security constraint | Rules protecting URLs/HTTP methods in `web.xml` | Only `APP_ADMIN` may access `/admin/*` |

`JNDIRealm` is a Realm implementation; it does not provide login pages itself, does not set up client HTTPS on its own, and does not define all application authorization rules. The Authenticator, security constraints, and Servlet APIs make up the rest of container-managed security.

A common confusion is using the term `JNDIRealm` as if it were a `java:comp/env` JNDI resource. `JNDIRealm` uses the JNDI API to connect to LDAP. By contrast, JNDI resources like `jdbc/MyDataSource` are published by Tomcat for applications via `Context`/`GlobalNamingResources`. The two mechanisms share the JNDI name, but their purpose, loading model, and authorization model differ.

## 3. Authentication and authorization flow

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant T as Tomcat Authenticator
    participant R as JNDIRealm
    participant L as LDAP / AD
    participant A as Servlet / JSP
    B->>T: GET /portal/admin
    T-->>B: Request login (BASIC or FORM)
    B->>T: Username + password over HTTPS
    T->>R: authenticate(username, password)
    R->>L: Look up user DN (if using userSearch)
    L-->>R: User DN / attributes
    R->>L: Bind with user DN and password
    L-->>R: Success or failure
    opt Bind succeeded
        R->>L: Search groups / roles
        L-->>R: Matching roles
    end
    R-->>T: Principal and role set, or authentication failure
    T->>T: Evaluate security constraint
    alt Sufficient role
        T->>A: Forward authenticated request
        A-->>B: HTTP 200
    else Insufficient role
        T-->>B: HTTP 403
    end
~~~

In container-managed security:

1. A request arrives at a resource protected by a `security-constraint`.
2. The Authenticator obtains credentials per `login-config` and invokes the Realm.
3. `JNDIRealm` locates the user entry—either constructing the DN from `userPattern` or searching via `userSearch`.
4. In the default mode, `JNDIRealm` verifies credentials by performing an LDAP bind using the user's DN and supplied password.
5. If the bind succeeds, `JNDIRealm` retrieves roles from group entries or user attributes.
6. Tomcat creates/associates the `Principal` and evaluates role constraints on the request.
7. Servlets can access `request.getUserPrincipal()` and `request.isUserInRole(...)` once the request has been container-authenticated.

LDAP bind and group search are two independent logical steps. A user can authenticate successfully yet receive HTTP 403 because `JNDIRealm` failed to find the group required by `security-constraint`.

### 3.1. Authentication differs from authorization

- Authentication: who is the user, and are their credentials valid?
- Authorization: is the authenticated `Principal` allowed to perform a specific action or read a specific resource?

For example, logging in successfully as `alice` with only the `APP_VIEWER` role: if `/admin/*` requires `APP_ADMIN`, Tomcat must deny access even though the password is correct.

Do not treat every account in AD as an application administrator. Establish explicit group-to-role rules, deny by default, and enforce business-layer permission checks on sensitive resources.

## 4. Basic LDAP data model

LDAP organizes records into a Directory Information Tree. Each entry has a distinguished name (DN), `objectClass` values, and other attributes.

Hypothetical OpenLDAP example:

~~~text
dc=example,dc=internal
├── ou=people
│   ├── uid=alice
│   └── uid=bob
└── ou=groups
    ├── cn=APP_VIEWER
    └── cn=APP_ADMIN
~~~

A user entry:

~~~ldif
dn: uid=alice,ou=people,dc=example,dc=internal
objectClass: inetOrgPerson
uid: alice
cn: Alice Example
sn: Example
mail: alice@example.internal
~~~

A group entry:

~~~ldif
dn: cn=APP_ADMIN,ou=groups,dc=example,dc=internal
objectClass: groupOfUniqueNames
cn: APP_ADMIN
uniqueMember: uid=alice,ou=people,dc=example,dc=internal
~~~

Explanation:

- `uid` is the login username in this example.
- The DN uniquely identifies the entry's location in the directory.
- `cn` on the group holds the role name that Tomcat can extract.
- `uniqueMember` on the group holds the DNs of member users.
- LDAP directories vary in schema: AD commonly uses `sAMAccountName`, `userPrincipalName`, `member`, or `memberOf`; OpenLDAP may use `uid`, `uniqueMember`, or `memberUid`.

Do not copy `userSearch`/`roleSearch` verbatim from one directory to another without inspecting the actual schema and sample entries. A syntactically valid filter with the wrong attribute returns an empty result set, creating subtle authorization failures.

### 4.1. Distinguishing LDAP DN from login username

The username typed into a form may be `alice` or `alice@example.internal`. The actual DN may be `uid=alice,ou=people,dc=example,dc=internal`. The two do not have to look alike.

- `userPattern` works well when DNs follow a fixed rule derived from the username.
- `userSearch` works well when usernames are not directly embedded in the DN, when users span multiple OUs, or when the app allows logging in with email/UPN.

Do not force usernames as LDAP DNs if the directory lacks that structure; choose a search filter based on an attribute that uniquely identifies each user.

## 5. Where does JNDIRealm sit in Tomcat configuration?

A Realm is a component of the Catalina container. In Tomcat configuration, a Realm can sit under `Engine`, `Host`, or `Context`:

| Location | Scope | When to use |
|---|---|---|
| `Engine` | Default for child Hosts and Contexts unless overridden | Instance-wide shared identity policy |
| `Host` | Default for Contexts under that virtual Host unless overridden | Apps under the same hostname/tenant sharing a directory |
| `Context` | That specific web application only | App with its own base DN, groups, and policy |

Example Host-level Realm in `CATALINA_BASE/conf/server.xml`:

~~~xml
<Engine name="Catalina" defaultHost="localhost">
    <Host name="localhost" appBase="webapps">
        <Realm className="org.apache.catalina.realm.JNDIRealm"
               connectionURL="ldaps://ldap.example.internal:636"
               userPattern="uid={0},ou=people,dc=example,dc=internal"
               roleBase="ou=groups,dc=example,dc=internal"
               roleName="cn"
               roleSearch="(uniqueMember={0})"
               roleSubtree="true" />
    </Host>
</Engine>
~~~

This snippet illustrates placement inside `server.xml`, not a full file replacing a running config. For directories or service accounts disallowing anonymous search, add the appropriate search bind settings. LDAPS requires the JVM to trust the directory server's certificate chain and pass hostname verification.

To attach a dedicated Realm to one application, place an external Context descriptor at:

~~~text
CATALINA_BASE/conf/Catalina/localhost/portal.xml
~~~

Contents:

~~~xml
<Context>
    <Realm className="org.apache.catalina.realm.JNDIRealm"
           connectionURL="ldaps://ldap.example.internal:636"
           userPattern="uid={0},ou=people,dc=example,dc=internal"
           roleBase="ou=groups,dc=example,dc=internal"
           roleName="cn"
           roleSearch="(uniqueMember={0})" />
</Context>
~~~

The descriptor filename `portal.xml` corresponds to Context `/portal` under standard auto-deployment conventions. A Context-level Realm overrides any Realm inherited from Host/Engine for that web application.

### 5.1. A container can have at most one direct Realm

Each Engine, Host, or Context accepts only one direct Realm. Use `CombinedRealm` or `LockOutRealm` to wrap multiple child Realms when genuinely required. Never insert two independent sibling Realms at the same level expecting Tomcat to choose based on username.

If `JNDIRealm` is placed on the Engine for the whole instance, changing a bind account or LDAP server affects multiple WARs at once. Choose the narrowest scope fitting your requirements, and verify administrative apps protected by inherited Realms too.

## 6. Two ways to locate users: userPattern and userSearch

### 6.1. Approach 1: DN can be derived via userPattern

If all users share the same DN template:

~~~text
uid=alice,ou=people,dc=example,dc=internal
uid=bob,ou=people,dc=example,dc=internal
~~~

then configure:

~~~xml
<Realm className="org.apache.catalina.realm.JNDIRealm"
       connectionURL="ldaps://ldap.example.internal:636"
       userPattern="uid={0},ou=people,dc=example,dc=internal"
       roleBase="ou=groups,dc=example,dc=internal"
       roleSearch="(uniqueMember={0})"
       roleName="cn" />
~~~

When a user enters `alice`, `JNDIRealm` substitutes `{0}` in `userPattern` to form the corresponding DN. If the directory allows binding with that DN, the Realm can authenticate without searching for the user first.

Limitation: if users reside in multiple different OUs or DNs do not contain a stable username, this pattern no longer works.

### 6.2. Approach 2: locate the entry via userSearch

For complex user trees or email-based logins:

~~~xml
<Realm className="org.apache.catalina.realm.JNDIRealm"
       connectionURL="ldaps://ldap.example.internal:636"
       userBase="ou=people,dc=example,dc=internal"
       userSearch="(mail={0})"
       userSubtree="true"
       roleBase="ou=groups,dc=example,dc=internal"
       roleSearch="(uniqueMember={0})"
       roleSubtree="true"
       roleName="cn" />
~~~

Explanation:

| Attribute | Role |
|---|---|
| `userBase` | Base DN for user searches |
| `userSearch` | LDAP filter; `{0}` is the client-supplied username |
| `userSubtree` | `true` to search the entire subtree instead of one level |
| `userPattern` | Direct DN pattern, normally chosen instead of `userSearch` |
| `connectionName` | DN or account name used to bind for searches |
| `connectionPassword` | Secret for the search/bind account, if required by the directory |

When using `userSearch`, ensure search results uniquely identify a single user entry. Overly broad filters both slow down LDAP and risk matching the wrong user or making login behavior unpredictable.

### 6.3. LDAP filters and XML escaping

Example filter combining `objectClass` and `uid`:

~~~xml
userSearch="(&amp;(objectClass=person)(uid={0}))"
~~~

The `&` character in an LDAP filter must be escaped as `&amp;` inside an XML attribute. Otherwise `server.xml` may fail to parse and Tomcat may refuse to start.

Never construct arbitrary LDAP filters by concatenating request strings inside application code. Use Realm placeholders and search facilities, verify how your Tomcat version handles escaping, and validate username inputs against account policies. In custom LDAP integrations, escape filter values per RFC 4515.

## 7. Authentication via LDAP bind vs. password comparison

`JNDIRealm` supports two main mechanisms:

### 7.1. Bind mode: the preferred choice

If `userPassword` is not configured, `JNDIRealm` defaults to authenticating by binding to LDAP with the user's DN and entered password. The LDAP server verifies the credential and returns success/failure.

~~~mermaid
flowchart TD
    A[Username + password] --> B[Locate user DN]
    B --> C[LDAP bind with user DN and password]
    C --> D{Bind succeeded?}
    D -->|No| E[Reject authentication]
    D -->|Yes| F[Search groups and roles]
    F --> G[Principal + role set]
~~~

In bind mode, Tomcat does not need to read password hashes from the LDAP directory. The directory can store hashes or use internal mechanisms; `JNDIRealm` simply receives the bind result. This is generally safer and more compatible than granting a service account read access to `userPassword`.

Note that passwords still travel from the browser to Tomcat via the HTTP login mechanism and from Tomcat to LDAP over the directory connection. Both legs must be protected with TLS; LDAPS/StartTLS does not replace browser-side HTTPS.

### 7.2. Comparison mode: only for specific reasons

If `userPassword` is configured, `JNDIRealm` reads a password attribute from the user entry and compares credentials on the Realm side. This approach has drawbacks:

- The LDAP service account must have read permission on the password attribute, which many directories forbid.
- The application/Realm must understand the exact hash format and algorithm.
- Expands exposure surface for password data.

Do not set `userPassword` in standard bind configurations. Never switch to comparison mode just to "fix invalid credentials" without first checking DN, password, search permissions, and LDAP policies.

## 8. Retrieving roles from LDAP groups

Tomcat authorization operates on string role names. `JNDIRealm` can translate directory group memberships into those roles.

Suppose:

~~~ldif
dn: cn=APP_ADMIN,ou=groups,dc=example,dc=internal
objectClass: groupOfUniqueNames
cn: APP_ADMIN
uniqueMember: uid=alice,ou=people,dc=example,dc=internal
~~~

Configuration:

~~~xml
roleBase="ou=groups,dc=example,dc=internal"
roleSearch="(uniqueMember={0})"
roleName="cn"
roleSubtree="true"
~~~

Here:

- `roleBase` is the starting point for group searches.
- `roleSearch` finds groups containing the authenticating member.
- `{0}` in `roleSearch` is the user's DN.
- `roleName` specifies the attribute read as the role name, e.g., `APP_ADMIN`.
- `roleSubtree` controls searching the whole subtree vs. a single level.

If a user belongs to both `APP_VIEWER` and `APP_ADMIN`, Tomcat can assign both role names to the `Principal` after the query.

### 8.1. Placeholders in roleSearch

| Placeholder | Substituted value |
|---|---|
| `{0}` | User's distinguished name (DN) |
| `{1}` | User's login username |
| `{2}` | Value of the user attribute specified by `userRoleAttribute` |

Example directory following RFC 2307 using `posixGroup` where `memberUid` holds the username rather than a DN:

~~~xml
<Realm className="org.apache.catalina.realm.JNDIRealm"
       connectionURL="ldaps://ldap.example.internal:636"
       userBase="ou=people,dc=example,dc=internal"
       userSearch="(uid={0})"
       userSubtree="true"
       roleBase="ou=groups,dc=example,dc=internal"
       roleSearch="(memberUid={1})"
       roleName="cn"
       roleSubtree="true" />
~~~

If the directory uses another attribute to match membership, `userRoleAttribute` lets you extract that attribute's value as `{2}`. When `roleNested=true` is configured, placeholder substitution on nested group iterations differs from direct group lookups; check the actual schema and documentation for your exact Tomcat version.

### 8.2. Roles directly on the user entry

Some directories store roles in a multi-valued attribute on the user entry itself. `userRoleName` can extract roles without a group search, or combined with a group search.

Example:

~~~xml
userRoleName="applicationRoles"
~~~

The user entry must genuinely hold `applicationRoles` with appropriate values such as `APP_VIEWER`. Never assume Active Directory's `memberOf` always contains plain `cn` role names expected by the application; `memberOf` values are typically group DNs and require evaluating how they are mapped before use.

### 8.3. Nested groups

If group `APP_ADMIN` is a member of `APP_OPERATORS`, a user may inherit indirect roles per organizational policy. `JNDIRealm` supports `roleNested=true` to traverse nested groups recursively.

~~~xml
roleNested="true"
~~~

In return, nested searches can issue additional queries, increase login latency, and risk cycles or deep recursion in complex directory hierarchies. Make sure to:

1. Confirm the actual group schema and required nesting depth.
2. Measure query counts and latency for users belonging to many groups.
3. Test role resolution when groups change or nest multiple levels deep.
4. Configure appropriate timeouts and monitor LDAP load.

Do not enable nested groups system-wide if business needs only require direct groups.

## 9. Combining JNDIRealm with security-constraint and BASIC authentication

Declaring a Realm alone does not protect URLs. The web application must use container-managed security in `WEB-INF/web.xml` or an equivalent API. Example with `portal.war` and role `APP_ADMIN`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee
                             https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">

    <security-constraint>
        <web-resource-collection>
            <web-resource-name>Admin endpoints</web-resource-name>
            <url-pattern>/admin/*</url-pattern>
        </web-resource-collection>
        <auth-constraint>
            <role-name>APP_ADMIN</role-name>
        </auth-constraint>
        <user-data-constraint>
            <transport-guarantee>CONFIDENTIAL</transport-guarantee>
        </user-data-constraint>
    </security-constraint>

    <login-config>
        <auth-method>BASIC</auth-method>
        <realm-name>Corporate Directory</realm-name>
    </login-config>

    <security-role>
        <role-name>APP_ADMIN</role-name>
    </security-role>
</web-app>
~~~

When a client accesses `/portal/admin/report`:

- Without valid credentials: Tomcat may return 401 with `WWW-Authenticate: Basic realm="Corporate Directory"`.
- With valid username/password lacking `APP_ADMIN`: Tomcat returns 403.
- With valid credentials and `APP_ADMIN`: the request is dispatched to the target Servlet/JSP.

HTTP Basic only Base64-encodes `username:password`—it does not encrypt secrets. Therefore, BASIC authentication must be protected by HTTPS from the browser to the TLS termination point.

`transport-guarantee CONFIDENTIAL` states the Servlet's transport requirement. When Tomcat sits behind a TLS reverse proxy, configure forwarded scheme, redirect ports, and block Internet clients from hitting backend HTTP directly. Do not treat this XML snippet alone as securing the entire network path.

### 9.1. Distinguishing realm-name in BASIC from JNDIRealm

`realm-name` in `login-config` is the protection-space label presented to HTTP Basic clients; it is not the LDAP address, the Realm class name, or the service account DN. `JNDIRealm` is configured on Tomcat's Context/Host/Engine, while `login-config` in the WAR defines how credentials are collected from clients.

Do not type an LDAP hostname into `realm-name` expecting Tomcat to connect to LDAP automatically. Without `JNDIRealm` or a suitable Realm configured in Catalina, BASIC still activates, yet authentication data will not come from the intended directory.

### 9.2. Using Principal and roles in a Servlet

Once the container authenticates the request, the application can inspect:

~~~java
package com.example.portal;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.security.Principal;

@WebServlet("/admin/whoami")
public class WhoAmIServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws IOException {
        Principal principal = request.getUserPrincipal();

        response.setContentType("application/json;charset=UTF-8");
        response.setHeader("Cache-Control", "no-store");
        response.getWriter().write(
                "{\"authenticated\":" + (principal != null)
                + ",\"isAdmin\":" + request.isUserInRole("APP_ADMIN")
                + "}");
    }
}
~~~

This is a learning example outputting only boolean flags and protected by `web.xml` above; never reflect unescaped usernames or DNs into JSON via string concatenation. In real applications, use a JSON serializer to avoid encoding/escaping bugs. Never expose internal roles or organizational metadata to unauthorized users.

`request.isUserInRole` evaluates based on the `Principal`/roles assigned by the Realm and Servlet role-reference rules. If it returns false when the account is definitely in the AD group, inspect the exact role strings returned by `JNDIRealm` rather than checking password login alone.

### 9.3. Controlling by method and business logic

A `security-constraint` can protect a URL pattern or set of HTTP methods. However, URL-level role checks do not solve object-level permissions:

- An `APP_VIEWER` user may view the order list, but only orders belonging to their tenant.
- An `APP_ADMIN` in one department is not necessarily permitted to modify data in another department.
- An endpoint may require permissions based on owner, workflow state, or data scope.

Therefore, alongside Tomcat roles, the service layer must enforce permissions on resources and business context. Never turn an overly broad LDAP group into unrestricted admin access across every feature.

## 10. FORM authentication with JNDIRealm

For web applications needing a custom login page rather than the browser's Basic prompt, container-managed FORM authentication can be used.

Example `web.xml`:

~~~xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Internal portal</web-resource-name>
        <url-pattern>/internal/*</url-pattern>
    </web-resource-collection>
    <auth-constraint>
        <role-name>APP_EMPLOYEE</role-name>
    </auth-constraint>
    <user-data-constraint>
        <transport-guarantee>CONFIDENTIAL</transport-guarantee>
    </user-data-constraint>
</security-constraint>

<login-config>
    <auth-method>FORM</auth-method>
    <form-login-config>
        <form-login-page>/login.jsp</form-login-page>
        <form-error-page>/login-error.jsp</form-error-page>
    </form-login-config>
</login-config>

<security-role>
    <role-name>APP_EMPLOYEE</role-name>
</security-role>
~~~

`login.jsp` with a Servlet-convention form:

~~~jsp
<%@ page contentType="text/html;charset=UTF-8" pageEncoding="UTF-8" %>
<!doctype html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Internal Portal Sign In</title>
</head>
<body>
    <form method="post" action="j_security_check">
        <label for="username">Username</label>
        <input id="username" name="j_username" autocomplete="username" required>

        <label for="password">Password</label>
        <input id="password" name="j_password" type="password"
               autocomplete="current-password" required>

        <button type="submit">Sign In</button>
    </form>
</body>
</html>
~~~

The names `j_username`, `j_password`, and action `j_security_check` belong to the Servlet FORM authentication contract. Do not write a custom Servlet handling `POST /j_security_check` when intending to use the container's standard Authenticator. Generate the form path using the context path and actual login page location to avoid posting into a different Context.

When a user accesses a protected resource, Tomcat can save the original request, send the user to the login page, authenticate via the Realm, and resume the request afterward. Verify session cookies, HTTPS, timeouts, and session fixation protection. Authenticating via LDAP does not make the form immune to CSRF or XSS.

### 10.1. Choosing BASIC or FORM

| Aspect | BASIC | FORM |
|---|---|---|
| Interface | Browser/client displays HTTP Basic challenge | Application-owned login page |
| Credentials | `Authorization` header whenever required | `j_security_check` form; container manages auth state |
| Logout experience | Difficult to clear browser-cached credentials | Can integrate application session logout |
| HTTPS requirement | Mandatory in practice | Mandatory in practice |
| `JNDIRealm` integration | Yes | Yes |

Choose based on client type and UX. Either way, the Realm governs authentication/roles, and Servlet role checks remain active.

## 11. Microsoft Active Directory integration

AD is an LDAP-compatible directory, though user/group layouts and login names often differ from OpenLDAP. Two common patterns:

- Users log in with `sAMAccountName`, such as `alice`.
- Users log in with `userPrincipalName` (UPN), such as `alice@corp.example.internal`.

Example locating users by `sAMAccountName` and groups by `member`:

~~~xml
<Realm className="org.apache.catalina.realm.JNDIRealm"
       connectionURL="ldaps://ad.corp.example.internal:636"
       connectionName="CN=svc-tomcat,OU=Service Accounts,DC=corp,DC=example,DC=internal"
       connectionPassword="REPLACE_WITH_SECRET_AT_DEPLOYMENT"
       userBase="DC=corp,DC=example,DC=internal"
       userSearch="(sAMAccountName={0})"
       userSubtree="true"
       roleBase="OU=App Groups,DC=corp,DC=example,DC=internal"
       roleSearch="(member={0})"
       roleName="cn"
       roleSubtree="true"
       connectionTimeout="5000"
       readTimeout="5000" />
~~~

This illustrates structure only; `REPLACE_WITH_SECRET_AT_DEPLOYMENT` is not a usable password. In production, supply secrets via managed configuration mechanisms, restrict read access on files/variables holding credentials, and keep passwords out of source control.

Verify all of the following:

1. The service account DN is exact and allowed to bind.
2. The account has permission to search users under `userBase` and read required attributes.
3. `roleBase` actually contains the application's groups.
4. The group's `member` attribute holds user DNs rather than another format.
5. Returned `cn` role names match `APP_ADMIN`, `APP_EMPLOYEE` in `web.xml` exactly.
6. Whether nested groups are required.
7. The LDAPS certificate chain is trusted and the hostname matches the certificate.

If AD groups live outside `OU=App Groups`, an overly narrow `roleBase` will miss them. Do not open the entire directory unrestricted just to fix that; pick the proper OU or create dedicated application groups.

### 11.1. AD memberOf and nested groups

A user's `memberOf` attribute usually holds group DNs rather than normalized role names. It may not reflect all nested groups or primary group memberships the way an application expects.

`JNDIRealm` `roleSearch` with `member={0}` and `roleNested=true` can resolve direct and parent groups per the Realm's algorithm. Still, test against real AD, measure performance, check service account permissions, and check schema differences; never assume `memberOf` alone covers every case.

### 11.2. Translating directory groups into application roles

If an AD group is named `CN=CN-IT-Operators,OU=Groups,...`, that name may not suit application roles directly.

Two common options:

- Create application-specific groups with clean `cn` names such as `APP_ADMIN` and `APP_SUPPORT`; `JNDIRealm` reads `cn` directly as roles.
- If complex mapping from multiple groups to business permissions is needed, implement an intentional mapping/authorization layer in the application or use an appropriate IAM/IdP solution.

Do not assume `JNDIRealm` has a built-in rule language to transform arbitrary AD group names into custom roles. It primarily extracts role strings from directory attributes per Realm settings.

## 12. LDAP connections must be secured

Two independent TLS legs matter:

~~~mermaid
flowchart LR
    U[User browser] -->|HTTPS| P[Reverse proxy / Tomcat]
    P -->|HTTPS or trusted HTTP| T[Tomcat web application]
    T -->|LDAPS or LDAP + StartTLS| L[LDAP / AD]
~~~

HTTPS protects credentials and session cookies from the browser to the application. LDAPS/StartTLS protects LDAP bind passwords, group data, and query results between Tomcat and the directory. Securing one leg does not protect the other.

### 12.1. LDAPS

Typically:

~~~xml
connectionURL="ldaps://ldap.example.internal:636"
~~~

LDAPS initiates TLS immediately upon connecting to the directory. The Java TLS stack must trust the CA that signed the LDAP server certificate. The certificate must be valid, match the hostname, and avoid deprecated TLS configurations.

Never disable hostname verification or install a trust-all trust manager just to make a connection "work." Resolve certificate errors using valid CAs/truststores and proper certificates.

### 12.2. StartTLS

Another option is opening an LDAP connection and upgrading it to TLS:

~~~xml
<Realm className="org.apache.catalina.realm.JNDIRealm"
       connectionURL="ldap://ldap.example.internal:389"
       useStartTls="true"
       userPattern="uid={0},ou=people,dc=example,dc=internal"
       roleBase="ou=groups,dc=example,dc=internal"
       roleSearch="(uniqueMember={0})"
       roleName="cn" />
~~~

`useStartTls=true` requires both the LDAP server and network path to support StartTLS. Do not confuse LDAP on port 389 with StartTLS with plaintext LDAP. Never permit silent fallback to plaintext if the server rejects TLS while continuing to send credentials.

Avoid routinely combining `ldaps://` and `useStartTls=true`; pick one transport-security method and verify it with LDAP client tools and system logs.

### 12.3. Truststore for Tomcat's JVM

If the LDAP server uses an internal CA, the JDK may not trust that CA out of the box. Administrators can deploy a PKCS12 truststore containing the CA certificate and configure JSSE for the JVM.

Common Java system properties:

~~~text
-Djavax.net.ssl.trustStore=/path/to/ldap-truststore.p12
-Djavax.net.ssl.trustStoreType=PKCS12
~~~

If the truststore has a password, supply it via a managed secret mechanism—never commit it in Git or public examples. A JVM-wide truststore affects all TLS connections in that process, so test shared HTTP/JDBC/TLS clients too.

Messages like `PKIX path building failed`, `SSLHandshakeException`, hostname mismatch, or expired certificate usually point to truststore/certificate issues rather than wrong `userSearch` or `roleSearch`.

### 12.4. Keep real secrets out of server.xml in source control

`connectionPassword`, when required for searching, should hold the runtime credential of a least-privilege service account. Recommendations:

- Create a dedicated account for Tomcat; never use a domain admin account.
- Limit read permissions strictly to required users/groups and OUs.
- Do not grant write/modify rights on users, passwords, or groups unless needed.
- Inject secrets through a secret management system and controlled deployment workflow.
- Restrict read permissions on config files, backups, and logs on Tomcat hosts.
- Rotate credentials periodically and test zero-downtime rollover.

Tomcat supports property substitution in XML configs depending on the configured property source. If using a placeholder:

~~~xml
connectionPassword="${ldap.bind.password}"
~~~

ensure the `ldap.bind.password` property source is configured before Tomcat parses `server.xml`. It is not magic syntax that queries an arbitrary secret manager on its own. Avoid passing secrets on command lines or in logs where other accounts could read argv/process environments. Exact secret provisioning details must follow organizational standards and your Tomcat release.

## 13. Distinguishing JNDIRealm from SSO systems and identity providers

In enterprises, "identity system" can refer to a directory, an identity provider (IdP), identity governance, or an SSO service. `JNDIRealm` addresses only one slice of that picture.

| Need | Does JNDIRealm fit directly? | Implementation direction |
|---|---|---|
| Authenticate username/password against LDAP/AD | Yes | LDAP bind and user DN/search |
| Read LDAP groups as Servlet roles | Yes | `roleSearch`, `roleName`, `userRoleName` |
| Use container-managed BASIC/FORM security | Yes | `web.xml` + Authenticator + Realm |
| Browser SSO via OIDC | Not built into `JNDIRealm` | OIDC client in framework or identity-aware gateway |
| Enterprise IdP login via SAML 2.0 | Not built into `JNDIRealm` | Supported SAML service provider/component |
| MFA challenges (TOTP/WebAuthn/push) | Not orchestrated by `JNDIRealm` | IdP/MFA service and corresponding auth flow |
| Account provisioning/deprovisioning, SCIM | No | IAM/identity governance service |
| Object-, tenant-, and data-level authorization | Incomplete | Service/application policy layer |
| OAuth2 access token/JWT validation | No | Security framework/API gateway and token verification |

### 13.1. A directory differs from browser SSO

`JNDIRealm` normally receives usernames/passwords via FORM or BASIC and checks them against LDAP. Users may have to re-enter passwords at each FORM-protected application even when all apps share one directory.

Browser SSO via OIDC or SAML works by redirecting to an IdP, authenticating there, and receiving signed tokens/assertions checked for signature, issuer, audience, expiration, and state/nonce. That is a different protocol and threat model; you cannot turn `JNDIRealm` into OIDC by pointing it at an IdP URL.

If your organization already operates a standard IdP, evaluate OIDC/SAML instead of having apps handle LDAP passwords directly. That simplifies MFA, centralizes login policies, reduces password handling in apps, and supports consistent SSO flows.

### 13.2. Tomcat SingleSignOn Valve is not an OIDC provider

Tomcat offers `SingleSignOn` Valve to share container authentication state across Contexts on the same Host. It does not turn an LDAP directory into an OIDC/SAML identity provider, nor does it provide cross-domain or cross-device federated SSO.

Do not drop in `SingleSignOn` Valve and assume you have modern multi-app enterprise SSO. When integrating centralized identity systems, explicitly define federation protocols, session management, logout, revocation, and trust boundaries.

### 13.3. Never accept identity from arbitrary headers

In an identity-aware proxy setup, a gateway may forward headers carrying username/roles to the app. If the backend trusts headers from arbitrary Internet clients, attackers can spoof identities.

Ensure that:

- The backend accepts traffic exclusively from the trusted gateway.
- The gateway strips client-supplied identity headers and sets verified ones.
- Gateway-to-backend connectivity/identity is verified per threat model.
- The app does not confuse forwarded headers with a Realm-authenticated `Principal`.

Never mix LDAP roles with proxy-forwarded role headers without explicit verification and precedence rules.

## 14. Group changes and active login sessions

A major operational risk is assuming LDAP updates immediately alter permissions on active Tomcat sessions.

Per Tomcat's Realm Configuration How-To, `Principal` and role data may be cached for the duration of a login session. With FORM authentication, auth state can persist until the session expires or is invalidated; with BASIC, browser and container caching behave according to their respective mechanisms.

Example:

1. Alice holds `APP_ADMIN` when logging in at 09:00.
2. Directory admin removes Alice from `APP_ADMIN` at 09:05.
3. Active FORM session in Tomcat may still hold the old `Principal`/roles.
4. Alice's next request may not reflect the group change immediately without a re-check mechanism.

Therefore, requirements to revoke permissions within seconds cannot rely solely on editing an LDAP group. Establish procedures to:

- Invalidate user sessions upon privilege revocation where supported.
- Shorten session lifetimes for sensitive resources.
- Require reauthentication or query live policy sources for high-risk actions.
- Propagate account-lock/revocation events from IAM to applications when required.
- Monitor active sessions remaining open after a user is disabled.

Do not mistake a prior request's successful LDAP bind for a guarantee that the account remains authorized right now.

## 15. Availability, timeouts, and LDAP connection pooling

The login path depends on LDAP/AD. If the directory slows down or becomes unreachable, logins can hang, time out, or fail. Even unauthenticated APIs can suffer if synchronous LDAP operations tie up shared container worker threads.

Notable Tomcat 10.1 attributes:

| Attribute | Purpose | Default noted in Tomcat 10.1 docs |
|---|---|---|
| `connectionURL` | Primary LDAP URL | Required |
| `alternateURL` | Fallback LDAP URL when socket connection to primary fails | None |
| `connectionTimeout` | Timeout for establishing LDAP connection | 5,000 ms |
| `readTimeout` | Timeout for reading from LDAP connection | 5,000 ms |
| `connectionPoolSize` | Maximum directory connection pool size used by Realm | 1 |
| `userSubtree` | Allow searching users across entire subtree | `false` |
| `roleSubtree` | Allow searching roles across entire subtree | `false` |
| `roleNested` | Allow resolving nested groups | `false` |

Defaults may differ across Tomcat branches or patch updates; check docs for your exact release in production.

Example configuration with two LDAP endpoints and timeouts:

~~~xml
<Realm className="org.apache.catalina.realm.JNDIRealm"
       connectionURL="ldaps://ldap-a.example.internal:636"
       alternateURL="ldaps://ldap-b.example.internal:636"
       connectionTimeout="3000"
       readTimeout="5000"
       connectionPoolSize="8"
       userBase="ou=people,dc=example,dc=internal"
       userSearch="(uid={0})"
       userSubtree="true"
       roleBase="ou=groups,dc=example,dc=internal"
       roleSearch="(uniqueMember={0})"
       roleName="cn"
       roleSubtree="true" />
~~~

These timeout and poolSize numbers are examples, not optimal defaults for all systems. Raising pool size aids concurrent logins yet increases connections to the directory. Measure latency, throughput, and LDAP server limits.

### 15.1. alternateURL is not universal failover

Tomcat may fall back to `alternateURL` when it cannot establish a socket connection to `connectionURL`. Do not assume it switches directories on every error—such as invalid credentials, wrong Base DN, partial directory search results, or permission denied.

If LDAP runs as a cluster, place it behind a controlled HA/virtual endpoint or configure `alternateURL` properly. Both endpoints must share identical directory policy, schema, and replication so users and roles resolve consistently.

### 15.2. Watch out for fail-open behavior

If LDAP times out, never grant temporary access to all requests or turn connection failures into successful logins. Authentication/authorization on sensitive resources must fail closed. However, failing closed does not necessarily mean returning 401 (bad password); the system may return 503 or a service error per design to distinguish directory unavailability.

Manage emergency admin break-glass procedures independently with auditing and time limits; never leave an unrestricted default account inside `web.xml` or `server.xml`.

### 15.3. Operational monitoring

Monitor at minimum:

- Login success/failure rates over time.
- Login latency and LDAP bind/search times.
- Timeouts, TLS handshake errors, and connection resets.
- Role searches returning unexpected empty results.
- LDAP pool usage, active connections, and queued requests.
- Changes to Realm or truststore configuration.
- Account lockouts per directory and application policies.

Metrics and logs must never contain passwords, full session IDs, access tokens, or sensitive DNs without appropriate security justification and access controls. Never log credentials just to distinguish routine authentication errors.

## 16. Defending against brute force and account enumeration

`JNDIRealm` alone is not a complete brute-force defense. Beyond LDAP/AD account lockout policies, Tomcat offers `LockOutRealm` to count failed logins and temporarily lock accounts per configuration.

Conceptual structure:

~~~xml
<Realm className="org.apache.catalina.realm.LockOutRealm"
       failureCount="5"
       lockOutTime="300">
    <Realm className="org.apache.catalina.realm.JNDIRealm"
           connectionURL="ldaps://ldap.example.internal:636"
           userPattern="uid={0},ou=people,dc=example,dc=internal"
           roleBase="ou=groups,dc=example,dc=internal"
           roleSearch="(uniqueMember={0})"
           roleName="cn" />
</Realm>
~~~

This illustrates wrapping a Realm, not a complete rate-limiting strategy. `LockOutRealm` can disrupt legitimate users if attackers deliberately submit bad passwords for their usernames. Coordinate AD account lockout policies, per-IP throttling at proxies/WAFs, and monitoring to avoid lockout denial-of-service.

Avoid revealing overly specific differences between nonexistent usernames and wrong passwords in the login UI. Meanwhile, protected operational logs should still distinguish credential errors, LDAP service outages, and group-mapping bugs.

## 17. Layered integration testing

To avoid confusing issues across layers, verify step-by-step from network/LDAP up to Tomcat and HTTP.

### 17.1. Verify DNS, ports, and certificates

Before configuring the Realm, confirm the LDAP hostname resolves cleanly and the LDAPS/StartTLS port is reachable from the Tomcat host under firewall rules.

Example checking an LDAPS certificate in an authorized environment:

~~~sh
openssl s_client \
  -connect ldap.example.internal:636 \
  -servername ldap.example.internal \
  -showcerts
~~~

This displays the certificate chain and handshake details, though `openssl s_client` succeeding does not prove the Java truststore trusts the CA. Verify from the JVM running Tomcat as well. For LDAP StartTLS, use an LDAP StartTLS-capable tool rather than merely checking whether TCP port 389 is open.

### 17.2. Verify bind and user search with LDAP tools

On an authorized test machine with OpenLDAP command-line tools:

~~~sh
ldapwhoami -x \
  -H ldaps://ldap.example.internal:636 \
  -D "uid=alice,ou=people,dc=example,dc=internal" \
  -W
~~~

`-W` prompts interactively for the password instead of embedding it in a shell-logged command line. With a dedicated test service account:

~~~sh
ldapsearch -x \
  -H ldaps://ldap.example.internal:636 \
  -D "uid=svc-reader,ou=service,dc=example,dc=internal" \
  -W \
  -b "ou=people,dc=example,dc=internal" \
  -s sub \
  "(uid=alice)" dn uid
~~~

When testing `roleSearch`:

~~~sh
ldapsearch -x \
  -H ldaps://ldap.example.internal:636 \
  -D "uid=svc-reader,ou=service,dc=example,dc=internal" \
  -W \
  -b "ou=groups,dc=example,dc=internal" \
  -s sub \
  "(uniqueMember=uid=alice,ou=people,dc=example,dc=internal)" cn
~~~

These tools are examples; your LDAP server may require a different bind DN, custom CA flags, or different schema syntax. Use test accounts only—never dump the entire directory or password attributes. If LDAP returns the user yet group search returns empty, inspect membership attributes and `roleBase` before changing authentication logic.

### 17.3. Verify HTTP BASIC

For protected URL `/portal/admin/whoami`:

~~~sh
curl -i https://portal.example.internal/portal/admin/whoami
~~~

Without credentials, expect HTTP 401 with `WWW-Authenticate`. Next test with a test account:

~~~sh
curl -i --user alice \
  https://portal.example.internal/portal/admin/whoami
~~~

`curl` prompts interactively for the password. Never pass passwords directly after a colon in shared terminals, script logs, or CI outputs.

Test at least:

| Account | Password | Directory group | Expected result |
|---|---|---|---|
| Unauthenticated | None | Unknown | 401 (BASIC challenge) |
| Alice | Valid | `APP_ADMIN` | 200 on admin endpoint |
| Bob | Valid | `APP_VIEWER` only | 403 on admin endpoint |
| Alice | Wrong | Any | Authentication denied |
| Disabled account | Even with old valid password | Any | No permissions granted |

This is a criteria table, not real accounts. If Alice authenticates yet receives empty roles, distinguish group-lookup errors from authentication failures.

### 17.4. Verify FORM login

With FORM authentication, use browser DevTools to trace:

1. Initial request to the protected URL and redirect to the login page.
2. Form `POST` to `j_security_check`.
3. Response and redirect back to the saved request.
4. Session cookie carrying proper `Secure`, `HttpOnly`, and `SameSite` attributes.
5. Subsequent request carrying the expected `Principal`/roles.
6. Whether logout and session expiration revoke access.

Never test form login merely by posting straight to `j_security_check` and skipping the protected-request flow; saved-request mechanics can rely on the session created during the initial challenge.

## 18. Troubleshooting by symptom

| Symptom | Possible cause | How to check |
|---|---|---|
| Tomcat fails to start after adding Realm | XML syntax error, unescaped `&`, wrong Realm placement, or bad `className` | Read Catalina startup logs, check XML and Engine/Host/Context structure |
| All logins rejected | Wrong `connectionURL`, bind DN, truststore, `userPattern`, or `userSearch` | Check network/TLS then standalone LDAP search/bind |
| `javax.naming.AuthenticationException` | Invalid bind credentials or account blocked by directory policy | Verify bind type: service account vs. user bind |
| `CommunicationException` | Cannot reach LDAP, DNS/TCP timeout, or TLS handshake failure | Check DNS, port, timeouts, firewall, certificate |
| `PKIX path building failed` | JVM does not trust LDAP certificate chain | Check truststore and CA; never disable verification |
| `InvalidNameException` | DN contains special characters or bad DN template | Check `userPattern`, DN escaping, and schema |
| Login succeeds yet 403 | `roleSearch` finds no groups or `roleName` mismatches `web.xml` | Check LDAP group entries, `roleBase`, and role names |
| Only some users can log in | Users in other OUs, `userSubtree` false, or username mapping mismatch | Check subtree/base/search filter and uniqueness |
| Nested groups not recognized | `roleNested` false or schema/`roleSearch` mismatch | Check group structure and nested membership |
| After removing group, user keeps privileges | `Principal`/roles cached in active session | Invalidate session or apply intentional revalidation |
| Logins slow under concurrency | Small connection pool, broad role search, nested groups, slow LDAP | Measure latency, `connectionPoolSize`, scope, and LDAP indexes |
| Fails only in production | Different CA, DNS, firewall, bind permissions, or base DN | Compare config points without exposing secrets |
| BASIC gets 401 though user exists in AD | Misentered credentials or wrong auth mode/Realm | Check `WWW-Authenticate`, realm binding, and LDAP bind |
| FORM login loops | Session cookie dropped, wrong proxy scheme, or saved-request failure | Check browser network tab, `SameSite`/`Secure`/`Path`, and reverse proxy |
| One app works, another does not | Context-specific Realm or overridden Host/Engine | Check Realm scope and respective `web.xml` |
| AD password changed yet old info still logs in | Cached credential/session or no fresh login occurred | Inspect session lifecycle, invalidation, and login flow |
| Mass account lockouts | Brute force, overlapping lockout policies, or `LockOutRealm` abuse | Check audits, rate limits, traffic sources, and AD policy |

When troubleshooting, record:

- Tomcat and Java runtime versions.
- Realm `className`, Engine/Host/Context placement, and related security constraints.
- LDAP endpoint, TLS mode, truststore, and timeouts (never record passwords).
- Sample user DN, base DN, user/role filters, and directory schema.
- Test account status and expected roles.
- HTTP 401/403/500 statuses and matching logs.
- Active session state, time of permission change, and how sessions are invalidated.

Never log passwords or full LDAP credentials in debug logs. If enabling JNDI/TLS tracing in staging, bound its duration, restrict log access, and review what gets written beforehand.

## 19. Production deployment checklist

1. Identify the identity system: LDAP/AD directory vs. OIDC/SAML IdP; never pick `JNDIRealm` by generic habit.
2. Place the Realm at the right Engine/Host/Context scope and check which apps inherit it.
3. Define the Authenticator mechanism (BASIC/FORM) and client HTTPS requirements.
4. Use LDAPS or StartTLS from Tomcat to the directory.
5. Configure truststore/CA, hostname verification, and certificate expiration monitoring.
6. Create a least-privilege service account; manage `connectionPassword` outside source control.
7. Choose `userPattern` when DNs are uniform; choose `userSearch` when users span OUs or log in by mail/UPN.
8. Verify LDAP filters and XML escaping; ensure `userSearch` uniquely identifies one user.
9. Select group schema and map `roleName`/`roleSearch`, testing direct and nested roles if needed.
10. Verify casing/format of returned roles matches `security-role` and `role-name` in `web.xml`.
11. Configure `security-constraint` for protected URLs and business authorization in the service layer.
12. Protect FORM/BASIC with HTTPS, secure session cookies, and session fixation defense.
13. Measure LDAP latency; configure timeouts/pooling and failure handling when LDAP is unavailable.
14. Provision directory redundancy and test failover in staging.
15. Protect against brute force, user enumeration, and CSRF per the active login flow.
16. Define role-revocation SLAs and session invalidation steps after account lock/group removal.
17. Test 401, 403, 200, wrong password, locked account, empty groups, and nested groups.
18. Monitor LDAP/TLS errors, login latency, and access denials without leaking credentials.
19. Maintain rollback plans for Realm configuration/truststore and login-path recovery.
20. Never use `JNDIRealm` as a substitute for federated SSO when OIDC, SAML, or centralized MFA is required.

## 20. Conclusion

`JNDIRealm` lets Tomcat integrate directly with LDAP or Active Directory for container-managed authentication and authorization. It locates users via `userPattern` or `userSearch`, verifies passwords via LDAP bind by default, and resolves groups into roles via `roleSearch`, `roleName`, or user role attributes.

For this mechanism to work, applications also need appropriate `login-config` and `security-constraint` declarations. A successfully authenticated account does not gain access to every endpoint automatically; access must be governed by directory roles and business policies at the application layer.

In production, secure both client-facing HTTPS and directory-facing LDAPS/StartTLS, manage secrets with least privilege, avoid overly expensive nested group queries, and account for `Principal`/role caching in active sessions. `JNDIRealm` does not natively provide OIDC/SAML SSO, MFA, or instant permission revocation; those requirements call for complementary IAM/IdP and session management solutions.

## 21. References

- Apache Tomcat 10.1 - Realm Configuration How-To: https://tomcat.apache.org/tomcat-10.1-doc/realm-howto.html
- Apache Tomcat 10.1 - Realm Component: https://tomcat.apache.org/tomcat-10.1-doc/config/realm.html
- Apache Tomcat 10.1 - JNDIRealm API: https://tomcat.apache.org/tomcat-10.1-doc/api/org/apache/catalina/realm/JNDIRealm.html
- Apache Tomcat 10.1 - SSL/TLS Configuration How-To: https://tomcat.apache.org/tomcat-10.1-doc/ssl-howto.html
- Apache Tomcat 10.1 - The Context Container: https://tomcat.apache.org/tomcat-10.1-doc/config/context.html
- Apache Tomcat 10.1 - Manager Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/manager.html
- Apache Tomcat 10.1 - Remote IP Valve: https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html
- Jakarta Servlet 6.0 Specification: https://jakarta.ee/specifications/servlet/6.0/
- RFC 4511 - Lightweight Directory Access Protocol: https://www.rfc-editor.org/rfc/rfc4511
- RFC 4515 - LDAP String Representation of Search Filters: https://www.rfc-editor.org/rfc/rfc4515
- OWASP Authentication Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html
- OWASP Session Management Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html
