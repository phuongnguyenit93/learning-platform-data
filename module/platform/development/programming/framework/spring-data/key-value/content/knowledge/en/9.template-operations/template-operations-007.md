# Distinguishing Full-Object Replacement from Field-Level Updates

When using Spring Data KeyValue, an entity is typically stored as a value associated with a `(keyspace, ID)` pair. Therefore, you must distinguish writing a complete entity from the intent of changing only a few properties of that entity. `KeyValueTemplate.update(entity)` takes an object to update in the key-value store; it is not a single-field update statement like `UPDATE ... SET column = ...` in SQL.

If the application wants to change one property while preserving the others, the standard template-layer approach is to read the current entity, modify the needed field on that object, and write the entity back. This is the *read–modify–write* workflow: the changed part may be small, yet the value written is still the modified entity. Understanding this avoids accidentally wiping data, overwriting changes from another request, or making false assumptions about atomicity.

## 1. The Storage Unit Is an Entity in a Keyspace

Spring Data KeyValue maps an entity into the key-value store via metadata. `@KeySpace` specifies the logical region, and `@Id` marks the entity's identifier within that region.

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("profiles")
public class Profile {

    @Id
    private String id;

    private String displayName;
    private String email;
    private String phone;

    protected Profile() {
    }

    public Profile(String id, String displayName, String email, String phone) {
        this.id = id;
        this.displayName = displayName;
        this.email = email;
        this.phone = phone;
    }

    public String getId() {
        return id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public String getEmail() {
        return email;
    }

    public String getPhone() {
        return phone;
    }

    public void changeEmail(String email) {
        this.email = email;
    }

    public void changePhone(String phone) {
        this.phone = phone;
    }

    public void rename(String displayName) {
        this.displayName = displayName;
    }
}
```

The logical address of a profile looks like this:

```text
keyspace = profiles
key       = profile-101
value     = Profile(id, displayName, email, phone)
```

When storing a profile, the template uses metadata to determine the `profiles` keyspace and the object's ID. The adapter receives the value to store at that address. With the Map adapter, the value can be held in the Map corresponding to the keyspace; with other adapters, the value may be converted or serialized according to the implementation.

## 2. Full-Object Replacement

Full-object replacement means the application creates a new representation of the entity and writes that representation at the same `(keyspace, ID)` address. Example:

```java
Profile replacement = new Profile(
    "profile-101",
    "An Nguyen",
    "an.new@example.test",
    "0900000000"
);

keyValueTemplate.update(replacement);
```

The `replacement` object holds the values the application wants stored for the profile. Properties left unset or assigned `null` can become the stored data in the value, depending on how mapping and the adapter handle them. If the old profile had a `phone` but the new object only carries `id`, `displayName`, and `email`, the application must not assume the old `phone` is automatically preserved.

Conceptually, this operation is equivalent to replacing the value at the key:

```text
Before:
profiles[profile-101] -> {
    displayName: "An Nguyen",
    email: "an@example.test",
    phone: "0900000000"
}

Write new value:
profiles[profile-101] -> {
    displayName: "An Nguyen",
    email: "an.new@example.test",
    phone: "0900000000"
}
```

Remember: the API accepts an entity as input. Modifying only one field before calling `update` in the application does not mean the adapter only writes that field.

### When Is Full Replacement Appropriate?

- When the client sends a complete and authoritative representation of the entity.
- When a business workflow recomputes the entire state of the object.
- When creating a new snapshot or writing back a fully modified aggregate.
- When the adapter is designed to store complete values by ID.

Before writing, clearly identify which data source has authority over each property's value. An object constructed from a request missing fields is not always a complete representation.

## 3. Updating One Property via Read–Modify–Write

If the use case only wants to change the email, load the current entity and invoke the email-changing behavior on that same object:

```java
public void changeEmail(String profileId, String newEmail) {
    Profile profile = keyValueTemplate.findById(profileId, Profile.class);

    if (profile == null) {
        throw new IllegalArgumentException("Profile not found");
    }

    profile.changeEmail(newEmail);
    keyValueTemplate.update(profile);
}
```

The workflow consists of three steps:

1. Read the current value by keyspace and ID.
2. Modify the needed property while retaining the other properties on the loaded object.
3. Write the modified entity back to the same address.

Before-and-after example:

| Property | Before | After changing email |
|---|---|---|
| `displayName` | `An Nguyen` | `An Nguyen` |
| `email` | `an@example.test` | `an.new@example.test` |
| `phone` | `0900000000` | `0900000000` |

The business change is only `email`, yet the template still receives a complete `Profile` entity. The remaining properties are preserved because they remain present on the object that was just read.

## 4. The Same Pattern Through a Repository

A repository provides an entity-oriented API. Updating a single property also involves loading the entity, modifying the object, and calling `save`:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProfileRepository extends KeyValueRepository<Profile, String> {
}
```

```java
public void changePhone(String profileId, String newPhone) {
    Profile profile = profileRepository.findById(profileId)
        .orElseThrow(() -> new IllegalArgumentException("Profile not found"));

    profile.changePhone(newPhone);
    profileRepository.save(profile);
}
```

`save` works with the entity managed by the repository. Do not view `save` as a patch command that automatically detects which field changed. With Map-backed storage, both repository and template ultimately operate on the value by keyspace and ID.

Choosing a repository or `KeyValueTemplate` is mainly a decision about abstraction and code organization. Neither changes the fundamental nature of the property-update workflow above.

## 5. Why You Should Not Send an Object Containing Only the Changed Field

A common mistake is creating a new entity with only the ID and the updated field:

```java
// Unsafe if the intent is only to change the email.
Profile partial = new Profile(
    "profile-101",
    null,
    "an.new@example.test",
    null
);

keyValueTemplate.update(partial);
```

The `partial` object does not carry the existing `displayName` and `phone`. If the adapter writes a new value from this entity, old values may be replaced by `null` or default values. The result can be unintended data loss.

For property-level update requests, use a DTO expressing the update intent, then apply that DTO onto the loaded entity:

```java
public record ChangeEmailRequest(String email) {
}

public void apply(ChangeEmailRequest request, String profileId) {
    Profile profile = profileRepository.findById(profileId)
        .orElseThrow(() -> new IllegalArgumentException("Profile not found"));

    profile.changeEmail(request.email());
    profileRepository.save(profile);
}
```

The DTO describes the input data for the use case; the entity holds the current domain state being updated. This separation prevents an incomplete object from accidentally becoming a replacement value.

## 6. Distinguishing Omitted Fields from Fields Meant to Be Cleared

In property-level update APIs, `null` can carry multiple meanings:

- The client did not send the field because it does not want to change it.
- The client sent the field with `null` to request clearing the current value.
- The client sent an empty string or default value as an actual value.

Do not collapse these cases into a single rule. The DTO must be able to represent the client's intent. With JSON requests, the application can use a wrapper or a structure carrying field-presence metadata to distinguish "absent" from "present with null."

Example of an update contract:

| Input | Chosen Meaning | Behavior on Entity |
|---|---|---|
| `phone` omitted | Keep unchanged | Do not call `changePhone` |
| `phone = null` | Clear phone number | Invoke clear behavior or set null if the domain permits |
| `phone = ""` | Empty value | Validate per business rules |
| `phone = "0900000000"` | Replace with new number | Call `changePhone` |

This rule belongs to the API contract and domain model; it is not inferred automatically from `KeyValueTemplate`.

## 7. Comparison Table of the Two Write Intents

| Criterion | Full-Object Replacement | Field-Level Update |
|---|---|---|
| Intent | Write a complete entity state | Modify part of the current state |
| Input data | Complete entity | DTO/command describing changes |
| Common operation flow | Write new entity at the same ID | Read entity, modify field(s), write entity back |
| Primary risk | Missing or default fields erase old data | Overwriting concurrent updates if read–write is unprotected |
| Preserving unchanged fields | Must be included in the new representation | Preserved from the loaded entity |
| Template API | `update(entity)` | `findById(...)`, modify entity, `update(entity)` |
| Repository API | `save(entity)` | `findById(...)`, modify entity, `save(entity)` |

This is a difference in business intent and data preparation. The key-value abstraction still writes a value tied to a keyspace and ID.

## 8. Updating Nested Objects

If an entity contains a child object, updating a nested property also typically requires reading the current aggregate/entity, modifying the child component, and writing the entity back:

```java
public class ContactInfo {

    private String email;
    private String phone;

    public void changeEmail(String email) {
        this.email = email;
    }
}
```

```java
public class Profile {

    @Id
    private String id;

    private String displayName;
    private ContactInfo contactInfo;

    public void changeContactEmail(String email) {
        contactInfo.changeEmail(email);
    }
}
```

```java
Profile profile = profileRepository.findById(profileId)
    .orElseThrow();

profile.changeContactEmail("new@example.test");
profileRepository.save(profile);
```

If `ContactInfo` is simply part of the profile and has no independent lifecycle, keeping it inside the entity helps maintain model-level consistency. If the child object is large, changes independently, or is frequently accessed separately, evaluate whether it should become its own entity/keyspace.

## 9. Concurrent Updates and Lost Updates

Read–modify–write can suffer from lost updates when multiple requests read the same entity version simultaneously:

```text
Initial: { email = old@example.test, phone = 0900 }

Request A reads the initial version
Request B reads the initial version

A changes email, writes value A
B changes phone on the old version, writes value B

The final result may lose A's new email.
```

Even though the two requests modified two different properties, request B writing back the stale entity can revert the email to its old value. The root cause is that both writes replace the value at the same key rather than updating separate fields independently.

Mitigation approaches depend on the adapter and application requirements:

- Serialize updates for the same ID using application-level synchronization when the deployment scope allows it.
- Use optimistic locking or version checks if the adapter and Spring Data configuration in use fully support that mechanism.
- Use atomic operations provided by the backend if single-field updates without rewriting the whole value are required.
- Split data into independent entities/keyspaces if they have separate lifecycles and update rules, after weighing cross-entity consistency.

Do not assume that a Map adapter using `ConcurrentHashMap` automatically prevents lost updates. `ConcurrentHashMap` protects Map-structural operations under its contract, but does not lock the sequence of reading an entity, modifying a property, and writing the entity back.

## 10. When Are Backend Field-Level Updates Needed?

Some key-value backends provide commands to update part of a value, such as operations on hash fields or document paths. However, that is a capability of a specific backend and adapter, not a general guarantee of `KeyValueTemplate`.

If the application needs direct field updates to reduce data transfer or avoid rewriting large values, you can:

1. Check whether the current adapter exposes a partial-update API.
2. Use the backend's dedicated API through a custom adapter or custom repository.
3. Explicitly define concurrent update handling and error handling.
4. Ensure custom operations do not break mapping, keyspace, ID, and domain rules.

Do not label an operation a "partial update" merely because the request contains a single field. A true partial update requires the storage layer to apply the change to the specified part of the value and preserve the remainder under a defined contract.

## 11. Testing Replacement and Property Updates

At minimum, test the following scenarios against the real adapter:

1. Save a complete entity, replace it with another complete entity having the same ID, and verify the final state matches.
2. Read an existing entity, modify one field, write it back, and verify unchanged fields remain intact.
3. Submit an object missing fields with the same ID and verify the application does not accidentally lose existing values.
4. Distinguish an omitted field, a field set to `null`, and a field set to an empty value.
5. Issue two concurrent updates on the same ID to observe lost-update behavior and verify any required protection mechanism.
6. Test entities with nested objects or collections to verify the write scope matches expectations.

Conceptual test example for updating a single property:

```java
@Test
void changingEmailKeepsOtherProfileFields() {
    Profile original = new Profile(
        "profile-101", "An Nguyen", "an@example.test", "0900000000"
    );
    profileRepository.save(original);

    Profile loaded = profileRepository.findById("profile-101").orElseThrow();
    loaded.changeEmail("an.new@example.test");
    profileRepository.save(loaded);

    Profile result = profileRepository.findById("profile-101").orElseThrow();
    assertThat(result.getEmail()).isEqualTo("an.new@example.test");
    assertThat(result.getDisplayName()).isEqualTo("An Nguyen");
    assertThat(result.getPhone()).isEqualTo("0900000000");
}
```

This illustrative test needs to run in an application context configured with the repository and adapter. When using an in-memory Map, data exists only for the lifetime of the context's store.

## 12. Common Mistakes

**Calling `update` with an object holding only the ID and one field.** Fields missing from the object may be overwritten with `null` or defaults. Load the current entity first if you want to keep the remaining fields.

**Treating `save` as a patch.** Repository `save` takes an entity; it does not automatically know which fields the client sent or which fields must be preserved.

**Using `null` for both "unchanged" and "clear."** These two intents differ. DTOs and validation must distinguish them.

**Assuming writing a single field cannot lose another request's update.** If each request writes back the entire entity, two requests can still overwrite one another.

**Assuming `ConcurrentHashMap` provides transactions.** A concurrent Map does not mean a read–modify–write sequence is atomic.

**Using backend-specific APIs while bypassing mapping.** Custom operations must respect keyspace, ID, data types, and domain rules.

## 13. Checklist for Choosing a Write Approach

- Determined whether the request carries a complete entity or describes a partial change.
- If replacing in full, every field that must be retained has an accurate value in the written entity.
- If updating partially, the application loads the current entity before modifying fields.
- Rules for omitted fields, `null`, and empty strings are clearly defined.
- Mutation behavior is placed in an appropriate service or domain method.
- Lost-update risk has been evaluated when multiple requests update the same ID concurrently.
- If using backend partial updates, the adapter and concurrency contract have been verified.
- Tests verify that unchanged properties remain preserved.

Spring Data KeyValue operates on entities located by keyspace and ID. When you want to change one property, express that intent at the application layer by reading the current entity and modifying the needed field; when writing via template or repository, always be clear about which value will be stored at that key.
