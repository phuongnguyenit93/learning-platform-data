# Distinguishing Identification, Authentication, and Authorization

Identification, authentication, and authorization are three related steps that answer three different questions in a security system:

- **Identification:** Who does the subject requesting access claim to be?
- **Authentication:** What evidence shows that the subject is truly the person, device, or service they claim to be?
- **Authorization:** What actions is the authenticated subject allowed to perform on which resources?

An account having a username does not mean the person entering that name is the account owner. Successful authentication also does not mean the subject has permission to read all data or perform every operation. A secure system must clearly distinguish these three questions, apply them in the proper order, and check permissions at each protected access attempt.

This lesson presents the concepts at a general system security level, independent of any specific programming language. Digital certificates are used as an example of authentication credentials: a certificate can bind an identity to a public key, while proving control of the private key and deciding access rights are separate steps.

## Objectives

After this lesson, learners will be able to:

- Distinguish identification, authentication, and authorization by the question each step answers.
- Explain why identification is not proof of identity.
- Distinguish authentication credentials from access permissions.
- Describe how digital certificates support authentication and why possessing only a certificate file is insufficient to prove control of the private key.
- Recognize design flaws such as skipping authentication, granting overly broad permissions, or using an unverified identity to make decisions.

## 1. Three Concepts and Three Questions

### Identification: The Subject Declares Who They Are

Identification is the step in which a subject provides information so the system recognizes the account, user, device, or service they wish to represent. That information can be an account name, identifier, email address, device ID, or service name.

Identification tells the system which record to look up. It does not prove that the party providing the information has the right to use that record. Account names can often be known or guessed by others; therefore, usernames or identifiers should not be treated as authentication secrets.

Example: a person enters an account ID to open a service portal. The system can use that ID to locate the profile and associated policies. At this point, the system only knows which identity the requester wants to access under; that identity has not yet been proven.

### Authentication: Checking Evidence of Identity

Authentication is the process of verifying evidence to determine whether the subject truly controls one or more factors bound to the declared identity.

Common categories of authentication factors:

- **Something the subject knows:** a password, secret code, or secret answer.
- **Something the subject has:** a device, smart card, security key, or private key corresponding to a digital certificate.
- **Something the subject is:** a biometric characteristic supported by the system.

A single factor can be leaked, stolen, copied, or forged. Multi-factor authentication combines independent factor categories to increase assurance. Two different passwords still belong to the same "something the subject knows" category, so by themselves they do not constitute multi-factor authentication.

The authentication outcome typically tells the system which subject has been verified, by which method, and at what assurance level. This outcome serves as input to the access decision step.

### Authorization: Deciding What the Subject Is Allowed to Do

Authorization is the process of deciding whether an identified and authenticated subject is permitted to perform a specific action on a resource in a given context.

An authorization decision typically considers:

- Subject identity or type: user, group, device, or service.
- Resource: record, file, data, function, or service to be accessed.
- Action: view, create, modify, delete, approve, export data, or administer.
- Context: time, device, location, risk level, session state, or business purpose.
- Policy: allow rules, deny rules, and accompanying conditions.

Example: an employee who has logged in successfully may view records belonging to their department, but may not approve expenditures exceeding their authority. Authentication confirms who the person is; authorization decides which actions that person is allowed to perform.

## 2. Direct Comparison

| Aspect | Identification | Authentication | Authorization |
|---|---|---|---|
| Question | Who do you claim to be? | Does the evidence confirm that claim? | What are you allowed to do? |
| Common inputs | Account name, subject ID, device ID | Password, possession factor, biometrics, certificate and proof of private key control | Authenticated identity, resource, action, context, and policy |
| Result | Reference to an identity or profile | Authentication result and assurance level | Allow, deny, or require additional conditions |
| Risk if done wrong | Looking up the wrong profile or spoofing a subject name | Accepting a party without the right identity | Granting excessive permissions or wrongly denying valid requests |
| Example | Entering an account ID | Proving control of an authentication factor | Allowed to view a report, but not edit the report |

The three steps are interdependent. If the system does not know which identity's request it is evaluating, it cannot authenticate the right subject. Without a trustworthy authentication result, the system may grant permissions based on a forged identity. If authorization is omitted, everyone who has logged in risks receiving the same level of access.

## 3. Access Workflow from Request to Decision

A typical access workflow can be described as follows:

~~~text
Subject sends request
        |
        v
Identification: declare account or identity
        |
        v
Authentication: verify evidence
        |
        v
Bind result to verified identity
        |
        v
Authorization: evaluate action, resource, and policy
        |
        +---- Not permitted ----> Deny and log event
        |
        +---- Permitted --------> Perform action within permission scope
                                      |
                                      v
                               Log and monitor
~~~

This workflow is a conceptual model. A real system may use separate identification services, identity/authentication providers, policy services, and resource services. Components may exchange results via protected sessions or messages. Regardless of implementation, the system must maintain a clear boundary between authentication evidence and authorization decisions.

### Example: Employee Accessing a Record

Suppose an employee wants to open a customer record:

1. The employee declares their account. This is identification.
2. The system requests appropriate evidence, such as a password combined with a possession factor. The system verifies the evidence and binds the result to the account. This is authentication.
3. The record service checks the employee's role, assigned data scope, and requested action. This is authorization.
4. If policy permits viewing that record, the system returns data within the approved scope. Otherwise, the request is denied even though login succeeded.

The employee can authenticate successfully and still be denied access to a record outside their job scope. This is the expected behavior of a system with proper authorization.

## 4. Where Do Digital Certificates Fit in the Workflow?

A digital certificate is a data structure issued and digitally signed by an issuing authority, used to bind a public key to information about a subject or intended usage. Depending on the certificate type, the subject may be a person, device, server, or service.

In the public-key model:

- The public key can be shared and is typically included in the certificate.
- The private key must be controlled and protected by the subject.
- The issuer's signature enables the verifying party to verify that the certificate was issued on behalf of that authority and its content has not been altered.

A certificate supports authentication when the requester proves control of the private key corresponding to the public key in the certificate. For example, the verifier sends a fresh challenge; the subject uses the private key to sign the challenge; the verifier uses the public key in the certificate to verify the signature. This approach proves control of the private key without needing to send the private key to the verifier.

**Merely sending a copy of a certificate does not prove that the sender controls the private key.** A certificate contains a public key and signed information, not evidence that the party presenting the certificate can use the corresponding private key. Proof of private key control is an essential part of the authentication process.

### What to Check for a Certificate

When using certificates as the basis for authentication, the system needs to check factors appropriate to the purpose and policy:

- **Signature and trust chain:** the certificate signature is valid and leads to an issuer in the system's trust store.
- **Validity period:** the certificate is within its valid timeframe according to the verifier's clock and policy.
- **Subject identity or name:** the identifying information in the certificate matches the identity or service name expected by the verifier.
- **Intended usage:** fields specifying the certificate's purpose and usage constraints match the authentication activity being performed.
- **Certificate status:** the certificate has not been revoked according to the status-checking mechanism used by the system.
- **Proof of private key control:** the subject completes the challenge or corresponding proof-of-control mechanism.

Certificate validation answers whether the public key is reliably bound to the subject information according to policy. Authentication also requires evidence that the subject controls the private key. Only then does the system map the authenticated identity to access permissions and policies.

### Example: Device Using a Certificate to Connect

A device is issued a certificate during enrollment. When the device requests a connection to a service:

1. The device presents a certificate containing its public key and device identifying information.
2. The service checks the trust chain, validity period, intended usage, and certificate status according to policy.
3. The device proves control of the corresponding private key.
4. The service binds the result to the enrolled device identity.
5. Access policy decides which resources or functions the device is permitted to connect to.

A valid certificate does not automatically grant access to the entire system. A device may authenticate successfully yet only be allowed to access a specific set of services.

## 5. Successful Authentication Does Not Mean Authorization Is Granted

A common design mistake is treating a successful login state as a blanket access right. This blurs the boundary between authentication and authorization.

Consider the following cases:

| Scenario | Authentication | Authorization |
|---|---|---|
| Employee logs in legitimately and views a report within job scope | Succeeded | Allowed |
| Employee logs in legitimately but requests data from another department | Succeeded | Denied |
| Device presents a valid certificate and proves private key control, but requests an administrative function | Succeeded | Denied if the device lacks administrative rights |
| Stranger knows an account name but cannot provide valid evidence | Failed | No access granted based on that claim |

An authentication result should be understood as evidence for an identity within a specific context and timeframe. The authorization decision also depends on the specific resource and action. An authenticated session should not be treated as an indefinite license for every operation.

## 6. Common Authorization Models

After authentication, a system can evaluate permissions using several models. These models answer how permissions are assigned and checked.

### Role-Based Access Control

RBAC (Role-Based Access Control) assigns permissions to roles; users or subjects are assigned one or more roles. For example, a "viewer" role has permission to read reports, while an "approver" role additionally has permission to approve within an assigned scope.

Roles help manage permissions by groups of responsibilities, but assigning overly broad roles or leaving stale permissions intact after duties change must be avoided.

### Attribute-Based Access Control

ABAC (Attribute-Based Access Control) evaluates attributes of the subject, resource, action, and environment. For example, an employee can only view a record if the record belongs to their unit, the request comes from a compliant device, and the action is read.

ABAC fits when decisions depend on multiple conditions. However, policies must be carefully designed, tested, and monitored to avoid conflicting or hard-to-explain rules.

### Ownership- or Relationship-Based Access Control

Some systems allow resource owners to decide who else can view or modify a resource. Others evaluate relationships between subject and object, such as the person assigned to a record or a member of a project team.

Models can be combined. Whichever model is chosen, the final decision must still tie to a specific authenticated subject, action, resource, and context.

## 7. Design Principles for Safe Coordination of the Three Steps

### Do Not Treat Identification as a Secret

Account names, employee IDs, email addresses, or device names often need to be shared for the system to route requests. They help locate the right profile but are not authentication evidence. Never grant permissions solely because a request contains a valid identifier.

### Choose Authentication Strength Proportional to Risk

Resources and actions carry different levels of risk. Viewing ordinary information may require a different authentication level than changing payment details or administering the system. Step-up authentication may be required when risk changes, but activation conditions and validity durations must be clearly defined.

### Grant Least Privilege

Subjects should receive only the permissions needed for their duties. Scoping permissions by resource, action, and time limits damage if an account, device, or session is compromised. When a task ends, temporary permissions must be revoked.

### Enforce Authorization at the Point of Resource Access

Permissions should not be checked only in the user interface or at login. Every resource access request needs to be checked against the appropriate policy. A person may be allowed to open a feature yet not allowed to read every record that feature can access.

### Default to Deny When Evidence or Policy Is Missing

If identity cannot be authenticated, required status cannot be verified, or no explicit allow policy exists, the system should deny the request under the default-deny principle. Permissions must not be inferred from the absence of information.

### Maintain the Lifecycle of Identities and Credentials

Identities, accounts, devices, certificates, and permissions all have lifecycles. When a user leaves the organization, a device is lost, a private key is compromised, or a certificate is revoked, the system needs procedures to update status, revoke credentials, and re-evaluate associated permissions.

### Log Meaningful Events

Logs should distinguish events such as identity not found, authentication failed, invalid certificate, permission denied, and action permitted. Logging the right event types aids incident investigation and detects misconfigurations. Logs must also avoid storing authentication secrets or unnecessary sensitive data.

## 8. Common Misconceptions

- **"Knowing an account name means being authenticated."** False. An account name only serves to declare or look up an identity.
- **"Logging in successfully grants access to all features."** False. Authentication confirms identity; authorization decides specific actions.
- **"Having a certificate proves control of the private key."** False. The certificate must be verified and corresponding proof of private key control must be required.
- **"A valid certificate automatically grants access rights."** False. A certificate is part of the authentication mechanism; access rights are determined by authorization policy.
- **"A user with a role does not need resource checks."** False. Roles are a policy input; resource scope, actions, and context can still restrict permissions.
- **"Once authenticated, permissions remain valid forever."** False. Permissions can change, sessions can expire, credentials can be revoked, or request risk can increase.
- **"If there is no deny rule, access can be allowed."** This is a dangerous choice. Policies should explicitly define permitted actions and default to deny when grounds are insufficient.

## 9. Self-Check Exercises

1. A person enters a valid account ID but fails to provide authentication evidence. Which step has the system completed, and which step is missing?
2. An employee authenticates successfully but is denied when opening a record outside their work scope. Explain why this is not an authentication bug.
3. A device sends a valid digital certificate but fails to prove control of the private key. Does the system have sufficient grounds to authenticate the device? Why or why not?
4. A device has been authenticated with a certificate and is allowed to connect to a monitoring service. Is the device automatically authorized to change the service configuration? Identify the inputs required for the authorization decision.
5. Classify each of the following pieces of information by its primary role: user ID, password, private key, job role, resource name, and the "delete" action. Explain which information is used for identification, authentication, or authorization.
6. Design an access workflow for an internal document, specifying identification data, authentication evidence, authorization policy, and events to log.

## Conclusion

Identification tells you who the subject claims to be; authentication checks the evidence for that claim; authorization decides what the subject is allowed to do with a specific resource. Digital certificates can support authentication by binding a public key to an identity, but the subject must also prove control of the private key. After the identity is authenticated, the system must still enforce authorization policies based on action, resource, and context. Maintaining a clear boundary among these three steps is the foundation for building trustworthy access control.
