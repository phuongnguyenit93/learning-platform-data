# Writing Null Values and Primitive Types Explicitly

## 1. Streaming JSON Output with JsonGenerator

Jackson Streaming API allows a program to emit JSON token by token in the exact order required. The component used for writing is **JsonGenerator**, which belongs to Jackson Core. Instead of building an object graph or a JsonNode tree beforehand, we invoke explicitly typed methods to write field names, values, and structure end markers.

Common method groups:

- **writeStartObject()** and **writeEndObject()** to open and close an object.
- **writeStartArray()** and **writeEndArray()** to open and close an array.
- **writeFieldName(...)** to write a field name inside an object.
- **writeString(...)**, **writeNumber(...)**, **writeBoolean(...)**, and **writeNull()** to write basic JSON values.
- Convenience methods such as **writeStringField(...)**, **writeNumberField(...)**, **writeBooleanField(...)**, and **writeNullField(...)** to write both the field name and value in a single call.

JSON has six value categories: object, array, string, number, boolean, and null. Java has many distinct numeric types, yet when written to JSON they are encoded using JSON's number syntax; the specific Java type determines which overload is called and the precision of the value.

## 2. Creating a JsonGenerator and Writing the First Object

You can create a generator directly from JsonFactory, or obtain the factory from ObjectMapper. The following example writes to a StringWriter to retrieve the JSON as a string:

    import com.fasterxml.jackson.core.JsonGenerator;
    import com.fasterxml.jackson.databind.ObjectMapper;
    import java.io.StringWriter;

    public class BasicGeneratorExample {
        public static void main(String[] args) throws Exception {
            ObjectMapper mapper = new ObjectMapper();
            StringWriter output = new StringWriter();

            try (JsonGenerator generator = mapper.getFactory()
                    .createGenerator(output)) {
                generator.writeStartObject();
                generator.writeStringField("name", "Lan");
                generator.writeNumberField("age", 28);
                generator.writeBooleanField("active", true);
                generator.writeEndObject();
            }

            System.out.println(output);
        }
    }

The written JSON looks like:

    {"name":"Lan","age":28,"active":true}

writeStartObject() starts an object. The write...Field calls sequentially write names and values. writeEndObject() finishes the object. The generator manages brackets, commas, quotes, and string escaping; the program does not have to concatenate those characters manually.

When using try-with-resources, the generator is closed upon completion. Closing the generator finalizes the output and releases associated resources. In the example, StringWriter retains the written content for the program to read afterward.

## 3. Writing JSON Null Explicitly

JSON null is a valid value, distinct from an absent property. In the Streaming API, the method to write a null value is:

    generator.writeNull();

If writing an object and wanting to emit a property with a null value, use the convenience method:

    generator.writeNullField("middleName");

Example:

    StringWriter output = new StringWriter();

    try (JsonGenerator generator = mapper.getFactory().createGenerator(output)) {
        generator.writeStartObject();
        generator.writeStringField("name", "Lan");
        generator.writeNullField("middleName");
        generator.writeEndObject();
    }

Result:

    {"name":"Lan","middleName":null}

The middleName property is present in the object, and its value is JSON null. This clearly expresses the intent when the data contract requires sending a field with a null value.

### Distinguishing Null from Omitting a Property

If you want the property not to appear, simply do not call any write method for that field:

    generator.writeStartObject();
    generator.writeStringField("name", "Lan");
    // Do not call writeNullField or writeStringField for middleName.
    generator.writeEndObject();

The result contains only name. Comparison:

| Intent | How to write | Result |
|---|---|---|
| Send a null value | writeNullField("middleName") | {"middleName":null} |
| Omit the property | Write neither field name nor value | {} if the object has no other fields |
| Send an empty string | writeStringField("middleName", "") | {"middleName":""} |

These three outcomes carry different meanings. In partial-update APIs, a missing property often means "no change"; null can mean "clear value"; an empty string is a string value of length zero. Business rules must be defined in the API contract.

### Null in Arrays

In an array, each element occupies a position. If an element has a null value, write a null token at that position:

    generator.writeStartArray();
    generator.writeString("admin");
    generator.writeNull();
    generator.writeString("editor");
    generator.writeEndArray();

Result:

    ["admin",null,"editor"]

If the element is omitted instead of writing null, the array becomes shorter and subsequent indices shift. Therefore, inside an array, "no element" and "a null element" are two different structures.

## 4. Writing Strings Explicitly

To write a JSON string value, use writeString(...):

    generator.writeString("Hello Jackson");

Inside an object, you can write both name and value using writeStringField(...):

    generator.writeStringField("message", "Hello Jackson");

The generator automatically escapes required characters within the string. For example, double quotes, backslashes, and newline characters must be validly encoded in JSON:

    generator.writeStringField("message", "He said: \"Hello\"\nWelcome!");

Do not manually replace quotes or build JSON strings via concatenation. Pass the normal Java string and let the generator handle escaping.

### Null Strings and Empty Strings

A Java String can be null or an empty string:

- To write JSON null, call writeNull() or writeNullField(...).
- To write an empty string, call writeString("") or writeStringField(name, "").

For nullable reference values, check beforehand so the intent is explicit:

    String nickname = null;

    if (nickname == null) {
        generator.writeNullField("nickname");
    } else {
        generator.writeStringField("nickname", nickname);
    }

If the property is optional and null means do not send it, you can skip both calls in the null branch. Do not let this behavior happen accidentally; choose between null and omitted according to the data contract.

## 5. Writing Integers and Floating-Point Numbers

JsonGenerator provides writeNumber(...) overloads for common Java numeric types, including int, long, float, double, BigInteger, and BigDecimal. Inside an object, the convenience method writeNumberField(...) writes the field name as well.

    generator.writeStartObject();
    generator.writeNumberField("count", 12);
    generator.writeNumberField("totalBytes", 9876543210L);
    generator.writeNumberField("ratio", 0.75);
    generator.writeEndObject();

Result:

    {"count":12,"totalBytes":9876543210,"ratio":0.75}

byte and short types can be widened to an appropriate integer overload. Jackson writes a JSON number token; JSON does not have separate int, long, float, or double types like Java.

### BigInteger and BigDecimal

When writing very large integers, use BigInteger. When preserving exact decimal values in decimal representation, such as monetary amounts, use BigDecimal:

    import java.math.BigDecimal;
    import java.math.BigInteger;

    generator.writeStartObject();
    generator.writeNumberField(
            "largeId",
            new BigInteger("123456789012345678901234567890")
    );
    generator.writeNumberField(
            "amount",
            new BigDecimal("125000.50")
    );
    generator.writeEndObject();

BigDecimal avoids the binary representation errors inherent when using double for exact decimal calculations. Construct BigDecimal from a string with the desired decimal representation, such as new BigDecimal("125000.50"), rather than from a double value that may already carry representation error.

JSON number does not mandate an exact decimal type across all languages. Even though Jackson can write the exact BigDecimal value, a JavaScript consumer or another system may convert numbers to floating point and round them. For cross-platform financial contracts, sometimes it is preferable to represent monetary amounts as strings with a clear convention, or require consumers to use an exact decimal type.

### Float and Double

float and double are binary floating-point types. They work well for many measurements and scientific calculations, but cannot represent every decimal fraction exactly. When writing these values, Jackson writes a JSON number matching the value held by the Java type.

Standard JSON number syntax does not permit NaN, Infinity, or -Infinity. If the application can produce non-finite values, define how to handle them explicitly—for instance, rejecting them, converting to null, or representing them as strings. Do not assume they are valid JSON numbers.

## 6. Writing Booleans Explicitly

Booleans in JSON have only two values: true and false. Use writeBoolean(...) for a standalone value or writeBooleanField(...) for a property:

    generator.writeStartObject();
    generator.writeBooleanField("enabled", true);
    generator.writeBooleanField("archived", false);
    generator.writeEndObject();

Result:

    {"enabled":true,"archived":false}

Do not put quotes around a boolean if the API requires a boolean type. "true" is a JSON string, whereas true is a JSON boolean. The two types are not equivalent.

### Nullable Boolean Wrapper

A Java primitive boolean is always true or false. Boolean is a reference type, so it can be true, false, or null. When writing a Boolean, check for null before auto-unboxing:

    Boolean verified = null;

    if (verified == null) {
        generator.writeNullField("verified");
    } else {
        generator.writeBooleanField("verified", verified);
    }

If a null Boolean is passed where a primitive boolean is expected, Java can throw a NullPointerException due to auto-unboxing. Checking explicitly for null prevents the error and expresses the intended JSON semantics.

## 7. Writing Each Type in an Object Using Convenience Methods

Jackson provides writeXxxField(name, value) methods to write a field-value pair inside an object:

| Method | JSON value written |
|---|---|
| writeStringField(name, value) | String |
| writeNumberField(name, value) | Number |
| writeBooleanField(name, value) | Boolean |
| writeNullField(name) | Null |
| writeObjectField(name, value) | Value serialized via the codec attached to the generator |
| writeBinaryField(name, data) | Byte array encoded in the binary format supported by the generator; for text JSON, typically a Base64 string |

When explicit control over the JSON type is required, prefer typed methods such as writeStringField, writeNumberField, writeBooleanField, and writeNullField. writeObjectField delegates value serialization to the codec/ObjectMapper; it is convenient for writing a complex Java object, though not the clearest option when the task calls for emitting individual primitive types explicitly.

## 8. Writing Arrays Containing Primitive Types

Inside an array, invoke value-writing methods directly because elements have no field names:

    generator.writeStartArray();
    generator.writeString("reader");
    generator.writeString("editor");
    generator.writeEndArray();

With other types:

    generator.writeStartArray();
    generator.writeNumber(10);
    generator.writeNumber(20L);
    generator.writeBoolean(true);
    generator.writeNull();
    generator.writeEndArray();

Result:

    [10,20,true,null]

Inside an object, writeNumberField("age", 28) is semantically equivalent to calling writeFieldName("age") followed by writeNumber(28). Inside an array, there is no field name, so only writeNumber(28) is called.

## 9. Writing Nested Structures and Primitive Values

The following complete example combines objects, arrays, strings, numbers, booleans, and null:

    import com.fasterxml.jackson.core.JsonGenerator;
    import com.fasterxml.jackson.databind.ObjectMapper;
    import java.io.StringWriter;
    import java.math.BigDecimal;

    public class ExplicitValueTypes {
        public static void main(String[] args) throws Exception {
            ObjectMapper mapper = new ObjectMapper();
            StringWriter output = new StringWriter();

            String middleName = null;
            Integer loginCount = 7;
            Boolean verified = null;

            try (JsonGenerator generator = mapper.getFactory()
                    .createGenerator(output)) {
                generator.useDefaultPrettyPrinter();

                generator.writeStartObject();
                generator.writeStringField("username", "lan");

                if (middleName == null) {
                    generator.writeNullField("middleName");
                } else {
                    generator.writeStringField("middleName", middleName);
                }

                if (loginCount == null) {
                    generator.writeNullField("loginCount");
                } else {
                    generator.writeNumberField("loginCount", loginCount);
                }

                if (verified == null) {
                    generator.writeNullField("verified");
                } else {
                    generator.writeBooleanField("verified", verified);
                }

                generator.writeNumberField(
                        "balance",
                        new BigDecimal("1250.50")
                );

                generator.writeObjectFieldStart("address");
                generator.writeStringField("city", "Da Nang");
                generator.writeStringField("country", "Vietnam");
                generator.writeEndObject();

                generator.writeArrayFieldStart("roles");
                generator.writeString("reader");
                generator.writeString("editor");
                generator.writeEndArray();

                generator.writeEndObject();
            }

            System.out.println(output);
        }
    }

The output looks like:

    {
      "username" : "lan",
      "middleName" : null,
      "loginCount" : 7,
      "verified" : null,
      "balance" : 1250.50,
      "address" : {
        "city" : "Da Nang",
        "country" : "Vietnam"
      },
      "roles" : [ "reader", "editor" ]
    }

Here, each data type is written with its corresponding method. middleName and verified are written as null because the Java variables are null. loginCount is checked before auto-unboxing to an integer. balance uses BigDecimal to preserve the decimal value in decimal form.

## 10. Writing Byte Arrays and Characters

JSON does not have a dedicated byte array type or single-character type. When binary data must be written into text JSON, Jackson typically encodes byte arrays as Base64 strings:

    byte[] payload = new byte[] { 1, 2, 3, 4 };
    generator.writeBinaryField("payload", payload);

The consumer must decode Base64 to restore the byte array. If the contract requires another encoding, choose an explicit encoder and convention.

For Java char, JSON has no character scalar type. It is usually written as a one-character string:

    char grade = 'A';
    generator.writeStringField("grade", String.valueOf(grade));

Do not write the character's Unicode numeric code with writeNumber unless the API contract genuinely defines that field as a numeric code point. "A" and 65 are two different JSON types and two different meanings.

## 11. Writing Field Name and Value Step by Step

Convenience methods like writeXxxField combine writing the name and value. If the value type must be determined at runtime, write the field name first and then write the corresponding token:

    generator.writeStartObject();

    generator.writeFieldName("value");
    if (value == null) {
        generator.writeNull();
    } else if (value instanceof String text) {
        generator.writeString(text);
    } else if (value instanceof Integer number) {
        generator.writeNumber(number);
    } else if (value instanceof Long number) {
        generator.writeNumber(number);
    } else if (value instanceof BigDecimal decimal) {
        generator.writeNumber(decimal);
    } else if (value instanceof Boolean flag) {
        generator.writeBoolean(flag);
    } else {
        throw new IllegalArgumentException("Unsupported JSON value type");
    }

    generator.writeEndObject();

After writeFieldName, the generator expects a value. Exactly one value token must be written before moving to the next field or ending the object. The example uses modern Java instanceof pattern matching; on older Java versions, use explicit type checks and casts.

If the data can be an object or array, add corresponding handling branches or use writeObject(...) when delegating serialization of complex objects to a codec. Do not silently call toString() on unsupported types, because the result may be a JSON string rather than the JSON structure expected by the consumer.

## 12. Maintaining Valid Token Structure

The generator tracks the current context to ensure tokens are written in valid positions. Basic rules:

- After writeStartObject(), values inside the object must appear as field name and value pairs.
- After writeStartArray(), multiple values may be written consecutively.
- Every object must have a matching writeEndObject(); every array must have a matching writeEndArray().
- writeNull() writes a value; inside an object it must be preceded by a field name.
- Do not write field names inside an array because array elements are unnamed.

Sequence for an object with a child array:

    writeStartObject
      writeStringField("name", ...)
      writeArrayFieldStart("scores")
        writeNumber(...)
        writeNumber(...)
      writeEndArray
    writeEndObject

Convenience methods like writeArrayFieldStart and writeObjectFieldStart write the field name and open the child structure. Once opened, the program must still close the child structure before continuing to write sibling fields.

Do not rely on auto-closing behavior when the generator closes as a substitute for explicitly writing writeEndObject or writeEndArray. Close every structure explicitly so the JSON has the expected shape and token-position bugs are easier to catch.

## 13. Writing JSON to an OutputStream or File

When data needs to be sent over the network or written to a file, there is no need to create a StringWriter. You can create a generator directly on an OutputStream:

    import com.fasterxml.jackson.core.JsonEncoding;
    import com.fasterxml.jackson.core.JsonFactory;
    import com.fasterxml.jackson.core.JsonGenerator;
    import java.io.OutputStream;
    import java.nio.file.Files;
    import java.nio.file.Path;

    JsonFactory factory = new JsonFactory();

    try (OutputStream output = Files.newOutputStream(Path.of("event.json"));
         JsonGenerator generator = factory.createGenerator(
                 output,
                 JsonEncoding.UTF8
         )) {
        generator.writeStartObject();
        generator.writeStringField("type", "created");
        generator.writeNumberField("version", 1);
        generator.writeNullField("comment");
        generator.writeEndObject();
    }

Writing directly to a stream avoids holding an additional large JSON string in memory. JsonEncoding.UTF8 makes the encoding of the generated JSON explicit. If the output stream is managed by a framework or another component, agree on ownership and closing policy; do not close a stream that the caller still needs to use.

## 14. When to Use writeObject Instead of Typed Methods?

writeObject(value) requires the generator to have a suitable ObjectCodec to serialize Java values. When a generator is created from ObjectMapper.getFactory(), the mapper typically supplies that codec. This method is convenient for writing a POJO, collection, or complex type:

    generator.writeFieldName("customer");
    generator.writeObject(customer);

However, when writing primitive values and wanting to make the JSON tokens explicit, typed methods have advantages:

- Reading the source code immediately shows whether the written value is a string, number, boolean, or null.
- It does not depend on a serializer for a general object type.
- It makes handling nullable wrappers and omitted properties easy to control.
- It aligns with the Streaming API's goal of direct token processing.

The two approaches can be combined: use the generator to control the high-level structure and writeObject for a POJO subtree that already has a suitable serializer.

## 15. Common Pitfalls

### Writing null as the string "null"

writeString("null") produces a JSON string with quotes. writeNull() produces a JSON null token. The two results are not equivalent:

    "null"

versus:

    null

### Unintentionally skipping null

If a Java variable is a nullable wrapper, check it before auto-unboxing or calling a primitive overload. Decide clearly whether to write null or omit the property.

### Writing the wrong JSON type

writeStringField("active", "true") produces a string; writeBooleanField("active", true) produces a boolean. Similarly, writeStringField("age", "28") differs from writeNumberField("age", 28).

### Manually concatenating brackets and commas

Do not concatenate JSON strings manually. Use the generator's structural and value methods to avoid syntax and escaping errors.

### Forgetting to close structures

Every opened object/array must be closed at the right level. With nested structures, close child nodes before parent nodes.

### Using double for monetary values requiring precision

double can suffer from binary rounding errors. Use BigDecimal for exact decimals in Java and align on how consumers handle JSON numbers.

### Writing non-finite numbers as JSON numbers

NaN and infinity are not part of standard JSON syntax. Handle them according to the contract before writing.

## 16. Summary of Basic Write Methods

| Data type | Write a standalone value | Write a field in an object |
|---|---|---|
| String | writeString(value) | writeStringField(name, value) |
| Integer/Long and appropriate integer types | writeNumber(value) | writeNumberField(name, value) |
| Float/Double | writeNumber(value) | writeNumberField(name, value) |
| BigInteger/BigDecimal | writeNumber(value) | writeNumberField(name, value) |
| Boolean | writeBoolean(value) | writeBooleanField(name, value) |
| Null | writeNull() | writeNullField(name) |
| Binary | writeBinary(data) | writeBinaryField(name, data) |

For arrays, use single-value write methods because arrays have no field names. For objects, use ...Field methods to write name-value pairs or write writeFieldName followed by a separate value token.

## 17. Conclusion

When streaming JSON output, JsonGenerator lets you explicitly choose the token type to emit. Use writeNull() or writeNullField() to write JSON null; use writeString, writeNumber, and writeBoolean along with their ...Field variants to write strings, numbers, and booleans with the proper types. Distinguish null from an omitted property, an empty string, and a null array element. For nullable wrappers, check before auto-unboxing; for decimals requiring precision, consider BigDecimal; for large datasets, write directly to a stream. By combining tokens according to valid object/array structure and closing every structure explicitly, the generator produces valid JSON without manual string manipulation.
