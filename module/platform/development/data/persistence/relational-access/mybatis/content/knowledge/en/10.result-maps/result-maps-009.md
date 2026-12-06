# Selecting Result Structures with discriminator and case

A table or query can return rows belonging to multiple data varieties. For instance, an email message has a recipient and subject, whereas an SMS message has a phone number and short body text. Their identifiers may look alike, yet the suitable Java structure for each row differs.

In the **resultMap** chapter of MYBATIS, `discriminator` lets you read a column value and choose a resultMap across `case` branches. The application still writes SQL explicitly; MyBatis uses the matching result configuration to map each JDBC row to Java objects.

This lesson builds a multi-channel message example, clarifying how to reuse shared field mappings, handle unmatched values, and control the mapper return type. The main examples use JavaBeans and a single table without subqueries or nested collection mappings.

## 1. discriminator is a decision about how to read a row

Consider a rule:

```text
Read delivery_channel
    EMAIL → create EmailMessageView
    SMS   → create SmsMessageView
    other → use base configuration per the chosen contract
```

XML form:

```xml
<discriminator column="delivery_channel"
               javaType="java.lang.String">
    <case value="EMAIL" resultMap="emailMessageMap"/>
    <case value="SMS" resultMap="smsMessageMap"/>
</discriminator>
```

`discriminator` is not a `WHERE` filter. It does not exclude unmatched rows, does not re-execute queries automatically, and does not make the database return different columns for each branch.

SQL still determines which rows and columns are returned. `discriminator` decides how to map a row already present in the result.

## 2. Configuration components

| Component | Role |
|---|---|
| `column` on discriminator | Result column holding the branch-selection value |
| `javaType` on discriminator | Java type used to read the discriminating value |
| `jdbcType` if declared | JDBC type metadata participating in type handling |
| `typeHandler` if declared | Custom reading/conversion for the discriminating value |
| `case value` | Value to match against the discriminating result |
| `case resultMap` | ResultMap chosen when the branch matches |
| `case resultType` | Inline form declaring the branch's result type |

The main example uses named resultMaps referenced by `resultMap`. That keeps each type's configuration readable and reusable.

`case` values in XML are strings. Reading the column value is affected by `javaType` and handlers, after which MyBatis uses that value's representation to match a branch. Keep types and representations consistent rather than looking only at raw display values in a database tool.

## 3. Practice schema

A table storing outbox messages ready to send:

```sql
CREATE TABLE message_outbox (
    outbox_id BIGINT PRIMARY KEY,
    message_code VARCHAR(40) NOT NULL,
    delivery_channel VARCHAR(16) NOT NULL,
    email_address VARCHAR(200),
    email_subject VARCHAR(200),
    phone_number VARCHAR(32),
    sms_text VARCHAR(500)
);

INSERT INTO message_outbox (
    outbox_id, message_code, delivery_channel,
    email_address, email_subject, phone_number, sms_text
)
VALUES (
    101, 'WELCOME-101', 'EMAIL',
    'an@example.test', 'Chào mừng bạn', NULL, NULL
);

INSERT INTO message_outbox (
    outbox_id, message_code, delivery_channel,
    email_address, email_subject, phone_number, sms_text
)
VALUES (
    102, 'ORDER-102', 'SMS',
    NULL, NULL, '0900000000', 'Đơn hàng của bạn đã được tiếp nhận'
);

INSERT INTO message_outbox (
    outbox_id, message_code, delivery_channel,
    email_address, email_subject, phone_number, sms_text
)
VALUES (
    103, 'NOTICE-103', 'PUSH',
    NULL, NULL, NULL, NULL
);
```

The `PUSH` row intentionally has no specific branch mapping yet so we can observe unmatched behavior. In real applications, valid values and required columns per channel should be governed by appropriate data and business rules.

Having `delivery_channel='EMAIL'` on a row does not guarantee `email_address` is populated. `discriminator` chooses a structure; it does not validate every message invariant.

## 4. Java model with a shared base type

### 4.1. MessageView

```java
package example.messages;

public class MessageView {
    private Long id;
    private String code;
    private String channel;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getCode() {
        return code;
    }

    public void setCode(String code) {
        this.code = code;
    }

    public String getChannel() {
        return channel;
    }

    public void setChannel(String channel) {
        this.channel = channel;
    }
}
```

The base class is kept instantiable. That allows the example to receive a base object for channels without a specific branch. This is a contract choice, not a requirement that every system accept unknown channels.

### 4.2. EmailMessageView

```java
package example.messages;

public class EmailMessageView extends MessageView {
    private String recipient;
    private String subject;

    public String getRecipient() {
        return recipient;
    }

    public void setRecipient(String recipient) {
        this.recipient = recipient;
    }

    public String getSubject() {
        return subject;
    }

    public void setSubject(String subject) {
        this.subject = subject;
    }
}
```

### 4.3. SmsMessageView

```java
package example.messages;

public class SmsMessageView extends MessageView {
    private String phone;
    private String text;

    public String getPhone() {
        return phone;
    }

    public void setPhone(String phone) {
        this.phone = phone;
    }

    public String getText() {
        return text;
    }

    public void setText(String text) {
        this.text = text;
    }
}
```

Both `EmailMessageView` and `SmsMessageView` can be handled through the `MessageView` type. That fits a mapper returning a polymorphic result set.

## 5. Base resultMap selecting child resultMaps

Interface:

```java
package example.messages;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface MessageMapper {
    List<MessageView> findAll();

    MessageView findById(@Param("id") Long id);
}
```

Mapper XML:

```xml
<mapper namespace="example.messages.MessageMapper">
    <resultMap id="messageBaseMap"
               type="example.messages.MessageView"
               autoMapping="false">
        <id property="id" column="outbox_id"/>
        <result property="code" column="message_code"/>
        <result property="channel" column="delivery_channel"/>

        <discriminator column="delivery_channel"
                       javaType="java.lang.String">
            <case value="EMAIL" resultMap="emailMessageMap"/>
            <case value="SMS" resultMap="smsMessageMap"/>
        </discriminator>
    </resultMap>

    <resultMap id="emailMessageMap"
               type="example.messages.EmailMessageView"
               extends="messageBaseMap"
               autoMapping="false">
        <result property="recipient" column="email_address"/>
        <result property="subject" column="email_subject"/>
    </resultMap>

    <resultMap id="smsMessageMap"
               type="example.messages.SmsMessageView"
               extends="messageBaseMap"
               autoMapping="false">
        <result property="phone" column="phone_number"/>
        <result property="text" column="sms_text"/>
    </resultMap>

    <select id="findAll" resultMap="messageBaseMap">
        SELECT
            outbox_id,
            message_code,
            delivery_channel,
            email_address,
            email_subject,
            phone_number,
            sms_text
        FROM message_outbox
        ORDER BY outbox_id
    </select>

    <select id="findById" resultMap="messageBaseMap">
        SELECT
            outbox_id,
            message_code,
            delivery_channel,
            email_address,
            email_subject,
            phone_number,
            sms_text
        FROM message_outbox
        WHERE outbox_id = #{id}
    </select>
</mapper>
```

Place discriminator after property mappings inside resultMap per MyBatis XML schema. The configuration sets `autoMapping="false"` on each resultMap so every populated field has an explicit source.

### Why do the branches use extends?

A `case` referencing a separate resultMap selects that configuration to map the row. Do not assume that because an outer configuration selected the branch, all outer property mappings will merge automatically into that separate resultMap.

`extends="messageBaseMap"` makes explicit that `id`, `code`, and `channel` are reused across each subtype. Child mappings add the email- or SMS-specific fields.

Mapping configuration inheritance and Java class inheritance are separate things. In this example, both are declared so types and data align cleanly.

## 6. How does a row flow through processing?

For row ID `101`:

```text
delivery_channel = EMAIL
    → select emailMessageMap
    → instantiate EmailMessageView
    → assign id, code, channel from shared mappings
    → assign recipient, subject from specific mappings
```

For row ID `102`:

```text
delivery_channel = SMS
    → select smsMessageMap
    → instantiate SmsMessageView
    → assign id, code, channel from shared mappings
    → assign phone, text from specific mappings
```

MyBatis does not instantiate a `MessageView` first and mutate the existing Java object's class. The chosen resultMap dictates how the appropriate object is instantiated and populated for that row.

Nor is any extra SQL statement executed simply because two `case` branches exist. Whether query count increases depends on other mappings like nested queries; branch selection itself requires no second query.

## 7. Unmatched values and the base type

For the `PUSH` row, there is no `case value="PUSH"`. MyBatis continues using the configuration that did not switch to a specific branch—here `messageBaseMap`.

The example result is:

```text
MessageView {
    id      = 103
    code    = NOTICE-103
    channel = PUSH
}
```

The shared fields still map cleanly. No `PushMessageView` class is generated automatically.

### No Java switch-style default syntax

A branch like:

```xml
<case value="DEFAULT" resultMap="someMap"/>
```

only matches values whose actual representation is `DEFAULT`. It does not act as a catch-all branch for every remaining value.

If you need a generic structure on mismatch, design the base resultMap appropriately. If you need to reject unknown data, enforce validation at the database or application layer rather than expecting discriminator to throw on every unknown channel.

### When the base class is abstract or an interface

You can design a model with a base type that cannot be instantiated directly as long as every valid row selects a concrete subtype. However, if an unexpected or NULL value causes no branch to match, an uninstantiable base type can cause mapping to fail.

Therefore, decide your strategy upfront: accept a base object, map another explicit subtype, or reject invalid data.

### NULL differs from type-conversion failure

A NULL discriminator value may simply match none of the declared branches and follow unmatched behavior. By contrast, if configuration attempts to read the text `EMAIL` as a numeric type, a conversion error can occur before any branch decision happens.

Do not assume every data issue can be handled by leaving a `case` empty.

## 8. Keeping case values and read types consistent

With `javaType="java.lang.String"`, keep codes consistent such as:

```text
EMAIL
SMS
PUSH
```

Values like `email`, `EMAIL `, or a renamed code are not guaranteed to match `EMAIL`. Matching after reading is not a SQL query relying on collation to ignore differences automatically.

If data requires normalization, define that rule explicitly at write time, in SQL, or in an appropriate handler. Do not mutate data silently just to make a branch appear to work.

For numeric code columns, declare the corresponding numeric Java type and branches like `case value="1"`, `case value="2"`. Understand what representation the handler produces when reading; do not use arbitrary formatting symbols if the read type does not produce them.

In all cases, pick a discriminator column with stable semantics. If business terminology changes, review both stored data and active mapping branches together.

## 9. Aliases and discriminator columns computed in SQL

The `column` of a discriminator follows the same result-column contract as property mappings.

If SQL returns:

```sql
SELECT
    outbox_id,
    delivery_channel AS channel_key
FROM message_outbox;
```

the corresponding discriminator needs to read `channel_key` under standard column-label configuration. Leaving `column="delivery_channel"` when the result only exposes a different alias can break reading.

The Java class is not required to have a property with the same name as the discriminator column. MyBatis reads the column to select the mapping; whether that value is also mapped into a property like `channel` is an independent decision.

If structural selection depends on multiple conditions, SQL can compute a single classification label using `CASE` with a clear alias, and the discriminator can read that alias. Keep classification rules consistent with data semantics and avoid picking a subtype solely because a column happens to be NULL.

A discriminator does not replace a multi-step business rule engine. It should express a result-shape decision explainable from the column value being read.

## 10. Inline case declarations

Besides referencing a named resultMap, a branch can be declared inline using `resultType` and specific mappings:

```xml
<case value="EMAIL" resultType="example.messages.EmailMessageView">
    <result property="recipient" column="email_address"/>
    <result property="subject" column="email_subject"/>
</case>
```

This goes inside a resultMap's discriminator, not as a standalone element at mapper level. MyBatis constructs the inline branch mapping from the enclosing context and added fields.

This form can be convenient when a branch is short and used in one place. When a subtype has many fields or needs reuse, a named resultMap keeps the contract clearer to follow.

Do not specify both `resultMap` and `resultType` on the same branch expecting them to complement each other. Choose either reference or inline declaration and verify all shared and subtype-specific fields each branch must receive.

## 11. Calling the mapper and using polymorphic results

The following code assumes `SqlSessionFactory sqlSessionFactory` is configured and the mapper XML is registered:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    MessageMapper mapper = session.getMapper(MessageMapper.class);
    java.util.List<MessageView> messages = mapper.findAll();

    for (MessageView message : messages) {
        if (message instanceof EmailMessageView) {
            EmailMessageView email = (EmailMessageView) message;
            System.out.println(email.getCode() + ": " + email.getRecipient());
        } else if (message instanceof SmsMessageView) {
            SmsMessageView sms = (SmsMessageView) message;
            System.out.println(sms.getCode() + ": " + sms.getPhone());
        } else {
            System.out.println("Channel without specific structure: " + message.getChannel());
        }
    }
}
```

`List<MessageView>` expresses the shared base type. Each element can carry a different concrete subclass.

Do not declare a method capable of returning both EMAIL and SMS as returning `EmailMessageView` and assume every result fits the email class. If a query must return only emails, the SQL condition and mapper contract should make that explicit.

In larger applications, subtype-specific behavior can also be organized via polymorphism, visitors, or dedicated handlers. That belongs to business-layer design; discriminator is solely responsible for choosing the result configuration.

## 12. Discriminator in join results requires clear identifiers

When used alongside association or collection, keep the requirements of nested resultMaps:

- Columns have unambiguous aliases.
- Each subtype has appropriate identity mappings.
- Shared mappings are explicitly reused.
- SQL provides all columns needed by the chosen branch.
- The discriminating value for the same entity remains consistent across its join rows.

A join can repeat message data across multiple rows. Selecting the right subclass does not guarantee collections merge properly if `<id>` declarations or column labels are wrong.

Do not let a `type` column from another table accidentally act as the discriminator due to colliding labels. As queries grow more complex, names like `message_channel` or object-prefixed labels clarify the data-source contract.

## 13. Common errors

| Symptom | What to check |
|---|---|
| Every row becomes the base type | Do column value, read type, alias, and `case value` match |
| Correct branch, but ID or code is missing | Did the subtype resultMap inherit shared mappings via `extends` or declare them explicitly |
| Unknown channel causes instantiation error | Can the base type be instantiated; what is the strategy for unmatched values |
| Error before branch selection | Can `javaType` or the handler read the actual discriminator value |
| Branch selected, but specific fields are NULL | Does SQL return the needed columns; does the data actually match the selected subtype |
| Changing alias breaks or misroutes classification | Was the discriminator's `column` updated |
| Correct runtime class, but caller fails with cast error | Do the return type and handling logic support all classes that can be produced |
| Join creates wrong objects or misses elements | Are identity mappings, aliases, and relationship structures correct |

Do not conclude a configuration is right just because the concrete class has the expected name. Verify ID, shared fields, subtype-specific fields, and classification values for every branch.

## 14. Practice exercises

Using the schema and mapper in this lesson:

1. Read the three sample rows via `findAll`; record the concrete class of each element and the populated fields.
2. Read IDs `101` and `102` individually; compare shared mappings with email/SMS mappings.
3. Explain why row `103` is not excluded from the list despite lacking a `case value="PUSH"`.
4. In a separate practice configuration, remove `extends` from one branch resultMap and identify which shared mappings are no longer declared for that branch.
5. Test a differently cased code like `email` and choose an appropriate normalization or rejection policy.
6. Rename the discriminator column label via an alias and update the configuration; explain why renaming the label does not automatically rename Java properties.
7. Design one additional channel: Java type, columns to read, resultMap and corresponding case, plus behavior when required fields are missing.

A clear discriminator configuration needs stable classification values, complete branch mappings, and a strategy for unmatched cases. SQL still decides what data is supplied; each branch's resultMap decides how that data becomes a Java structure callers can use with the right types.
