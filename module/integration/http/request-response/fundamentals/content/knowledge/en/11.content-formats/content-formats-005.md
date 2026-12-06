# Form Encoding application/x-www-form-urlencoded

When a user clicks **Submit** on an HTML form, or when an HTTP client sends name–value pairs to a server, the data can be represented using the `application/x-www-form-urlencoded` format. This is a familiar encoding for simple forms and many query strings, yet it has specific rules regarding spaces, `+` signs, `&`, `=`, and Unicode characters.

This lesson belongs to the **Content and Formats** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. Along the HTTP request–response journey, the URL and method identify where to send and what operation to perform; `Content-Type` describes the request body; status codes and response headers report the result. This lesson explains how to **serialize and parse form data**, choose between GET and POST, handle UTF-8, test with Java, JavaScript, and `curl`, and analyze common errors and risks.

## 1. What Is application/x-www-form-urlencoded?

The `application/x-www-form-urlencoded` format converts a set of **name = value** pairs into a sequence of bytes according to these rules:

- Each pair has the form `name=value`.
- Pairs are joined together with `&`.
- Names and values are encoded individually: characters outside the unencoded set are converted to `%HH` percent-encoding by byte; spaces become `+`.
- Keys can repeat and appear multiple times; the order of pairs is preserved on the wire.

Example of original data:

| Field name | Value |
|---|---|
| `name` | `Nguyễn An` |
| `city` | `Hà Nội` |
| `note` | `a+b & c=d` |

The corresponding `application/x-www-form-urlencoded` representation in UTF-8 is:

```text
name=Nguy%E1%BB%85n+An&city=H%C3%A0+N%E1%BB%99i&note=a%2Bb+%26+c%3Dd
```

This is **encoded content**, not ordinary prose. Client and server must agree on how to interpret it to recover the original names and values.

Example of an HTTP POST request (omitting length headers since HTTP libraries usually calculate them automatically):

```http
POST /contacts HTTP/1.1
Host: api.example.test
Content-Type: application/x-www-form-urlencoded
Accept: application/json

name=Nguy%E1%BB%85n+An&city=H%C3%A0+N%E1%BB%99i&note=a%2Bb+%26+c%3Dd
```

Here `Content-Type` specifies **the request body format**; `Accept: application/json` states that the client wants a JSON response. These two headers serve different purposes.

## 2. Delimiters and Character Encoding Rules

General syntax:

```text
name1=value1&name2=value2&name3=value3
  │      │   │
  │      │   └─ Start of the next pair
  │      └─ Value of the current pair
  └─ Field name
```

Distinguish **syntax control characters** from characters that are **data inside a value**:

| Original character in name/value | Form-encoded representation (UTF-8) | Explanation |
|---|---|---|
| `A`, `z`, `7` | `A`, `z`, `7` | ASCII digits and letters are normally preserved verbatim |
| Space | `+` | Specific rule of form-url-encoding |
| `+` sign | `%2B` | Avoids being mistaken for a space |
| `&` sign | `%26` | Avoids being treated as a field separator |
| `=` sign | `%3D` | Avoids being treated as a name–value delimiter |
| `%` sign | `%25` | Avoids being treated as the start of a `%HH` sequence |
| `/` sign | `%2F` | Not preserved verbatim as in certain URL components |
| `~` sign | `%7E` | Form encoding has its own preserved character set |
| `*` sign | `*` | May be preserved verbatim per the form-url-encoding algorithm |
| `à` | `%C3%A0` | Unicode character UTF-8 encoded into two bytes `C3 A0` |
| `🍵` | `%F0%9F%8D%B5` | A single Unicode code point can become four UTF-8 bytes |

In UTF-8-based form-url-encoding rules, the ASCII characters normally preserved verbatim are letters, digits, `*`, `-`, `.`, and `_`. Other bytes are percent-encoded as `%HH` with two hex digits.

**Seeing `%20` or `+` does not mean every part of a URL interprets them identically.** The `+` sign specifically means *space* when using an `application/x-www-form-urlencoded` parser, whereas in a **URL path**, `+` is ordinarily a literal plus character. `%20` also represents a space under percent-encoding, though standard form serializers emit `+`.

### Proper Encoding Sequence

Suppose the value is `Cà phê & trà`. With UTF-8:

1. Take the Unicode string `Cà phê & trà`.
2. Encode into UTF-8 bytes. For instance, `à` → `C3 A0` and `ê` → `C3 AA`.
3. Keep bytes belonging to the allowed unencoded character set.
4. Convert the space byte to `+`; escape remaining bytes as `%HH`.
5. Join name and value with `=`, then join pairs with `&`.

Result:

```text
q=C%C3%A0+ph%C3%AA+%26+tr%C3%A0
```

**Percent-encoding operates on bytes, not by directly replacing a Unicode character with `%` and its code point.** A single character can produce multiple `%HH` triplets.

## 3. Decoding: Reverse the Process in the Right Order

When the server receives:

```text
note=a%2Bb+%26+c%3Dd
```

It needs to recover the name `note` and value `a+b & c=d`.

Logical decoding workflow:

1. Split the string into **pairs** at unencoded `&` characters.
2. For each pair, split **at the first `=`** to obtain the name and value.
3. For each name and value, interpret `+` as a space.
4. Interpret each `%HH` as its corresponding byte.
5. Decode the bytes using the agreed character encoding, usually UTF-8.
6. Store the pairs in an application data structure, **preserving repeated names**.

Do not percent-decode **the entire string before splitting pairs**. Doing so turns `%26` inside a value into `&` and mistakenly splits it into a new parameter; `%3D` could likewise be mistaken for a name–value delimiter.

### Three Classic Traps

| Intended data | Form-encoded string | If decoded improperly |
|---|---|---|
| `a b` | `a+b` | Spaces may be lost |
| `a+b` | `a%2Bb` | Plus sign may be lost |
| `a&b=c` | `a%26b%3Dc` | Phantom fields may appear if split after decoding |

A compliant parser can treat a pair without `=` as a name with an empty value; many libraries also treat `flag` and `flag=` similarly. However, **an absent field**, **a field with an empty value**, and **a field with the string `"null"`** remain distinct business cases.

Invalid percent-escape sequences or invalid bytes for the encoding may trigger **replacement characters** or **rejection**, depending on the parser and API contract. Do not assume all libraries report the exact same error.

## 4. How Do HTML Forms Use This Format?

A simple HTML form:

```html
<form action="/search" method="get" accept-charset="UTF-8">
  <label>
    Từ khóa
    <input type="text" name="q" value="Cà phê & trà">
  </label>
  <input type="hidden" name="page" value="1">
  <button type="submit">Tìm kiếm</button>
</form>
```

With the GET method, the browser can navigate to a URL containing a query:

```text
/search?q=C%C3%A0+ph%C3%AA+%26+tr%C3%A0&page=1
```

The form pairs are placed into the **URL query** instead of being sent as the body of a POST request. The query portion still uses form-url-encoding rules when generated by this form.

If changed to POST:

```html
<form action="/contacts" method="post"
      enctype="application/x-www-form-urlencoded"
      accept-charset="UTF-8">
  <input name="name" value="Nguyễn An">
  <input name="city" value="Hà Nội">
  <button type="submit">Gửi</button>
</form>
```

The browser typically constructs a request like:

```http
POST /contacts HTTP/1.1
Host: api.example.test
Content-Type: application/x-www-form-urlencoded

name=Nguy%E1%BB%85n+An&city=H%C3%A0+N%E1%BB%99i
```

In the example, `api.example.test` and the path are placeholder addresses. `method="post"` or `method="get"` determines where the data lives in HTTP; `enctype` determines **the body representation type when the form is sent as a request with a body**.

### Which Fields Are Sent?

Not every element inside `<form>` becomes a name–value pair. Under HTML form submission rules, only eligible controls contribute data:

- The element needs a proper `name` attribute; an `id` alone does not become a parameter name.
- `disabled` elements are normally not sent.
- **Unchecked** checkboxes/radios usually do not produce a pair.
- A group of checkboxes sharing a name can produce **multiple pairs with the same name**.
- Empty values can still be sent as `name=`.
- A named submit button usually contributes data only when that button itself was used to submit the form.

For example, two checked checkboxes named `tag`:

```text
tag=http&tag=java
```

These are two `tag` values, not a protocol error. Some frameworks map them to a list/array, while others pick the first, last, or apply another policy. Hence the API must specify **whether duplicate names are allowed**.

### How Do GET and POST Differ?

| Property | GET form | POST form using urlencoded |
|---|---|---|
| Location of form data | Query string in target URL | Request body |
| `Content-Type` describing form body | Typically no form body to declare | `application/x-www-form-urlencoded` |
| URL contains parameters | Yes | Not required; URL may still have its own query |
| Bookmark/link accessibility | Suitable for search, filtering, pagination | Does not represent operations purely via bookmarks |
| HTTP semantics | GET is semantically safe, used for retrieval | POST is typically used when submitting data to be processed |
| Sensitivity concerns | Query easily appears in history, logs, shared links | Body also needs HTTPS and proper protection/logging policies |

**Do not use GET to perform state-changing actions** such as transferring money, changing passwords, or deleting data. This stems from **GET's safe method semantics**, not because percent-encoding has any data-protection property.

## 5. Do Not Equate Form-Urlencoded with Query Strings in General

A URL may contain:

```text
https://example.test/search?q=a+b&tag=http
```

When this query is processed by an `application/x-www-form-urlencoded` parser, `q` has the value `a b`. However, `query` in general URI syntax **does not itself mandate** that all programs interpret `+` as a space. That convention is tied to generating and parsing form data, `URLSearchParams`, and many web libraries.

Examples:

| Context | How `+` is read |
|---|---|
| Form-urlencoded value `q=a+b` | `q` = `a b` |
| Form-urlencoded value `q=a%2Bb` | `q` = `a+b` |
| URL path `/files/a+b.txt` | `+` is a literal plus sign in the path |
| Raw URL string handled by a custom parser | Depends on the parser/contract rules |

Do not use a form-decoder function to decode **an entire URL**, especially the path. Java's `URLDecoder` carries `application/x-www-form-urlencoded` semantics, not a general URL decoder for all URI components.

Similarly, Java's `URLEncoder` is not a “encode the whole URL” function: calling it on `https://example.test/a/b` escapes `:` and `/` and alters the URL structure. Use it only on **individual form names/values**, then assemble them into the right URL component.

## 6. UTF-8, Charset, and Vietnamese Characters

When a form contains Unicode, both sides must agree on **the character encoding used to turn strings into bytes before percent-encoding**. For new data, **UTF-8** is the right choice and is how `URLSearchParams` operates per modern URL standards.

Example with `Hà Nội`:

```text
H         à           (space)   N   ộ           i
48        C3 A0       20        4E  E1 BB 99    69    (UTF-8 bytes, hex)
H         %C3%A0      +         N   %E1%BB%99    i    (form-encoded)
```

Result: `H%C3%A0+N%E1%BB%99i`.

### Should `charset=UTF-8` Be Added to Content-Type?

In practice, some HTTP clients send:

```http
Content-Type: application/x-www-form-urlencoded; charset=UTF-8
```

to announce their intent to use UTF-8. Many frameworks understand this parameter; some HTML form workflows send `application/x-www-form-urlencoded` without a charset parameter while the encoding is determined by HTML's submission algorithm. **Do not assume every server determines the charset identically solely from this header.**

What both sides definitely need is **agreeing on the encoding in the API contract**. For new systems, use UTF-8 for form data; when receiving legacy data, check form rules, application configuration, charset declarations, and actual bytes.

In HTML environments, `accept-charset="UTF-8"` specifies the form's encoding and should align with the page encoding; modern browsers prioritize UTF-8. The hidden `_charset_` field may be used by HTML form submission to pass the chosen encoding name in certain contexts; it is not a replacement for configuring encoding properly on both sides.

**Form encoding is different from security encryption.** Percent-encoding does not encrypt secrets, hide passwords or tokens, compress data, or prove integrity. To protect information in transit, use **HTTPS**, authentication, and appropriate logging policies.

## 7. Encoding and Decoding in Java

Java has two classes in `java.net` for form data:

- `URLEncoder`: encodes a **name or value** according to `application/x-www-form-urlencoded` rules.
- `URLDecoder`: decodes a form-encoded name or value.

Java 11+ example:

```java
import java.net.URLEncoder;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;

public class FormEncodingExample {
    public static void main(String[] args) {
        String value = "a+b & Cà phê";

        String encoded = URLEncoder.encode(
            value, StandardCharsets.UTF_8
        );
        String decoded = URLDecoder.decode(
            encoded, StandardCharsets.UTF_8
        );

        System.out.println(encoded);
        // a%2Bb+%26+C%C3%A0+ph%C3%AA
        System.out.println(decoded);
        // a+b & Cà phê
    }
}
```

The snippet clearly distinguishes an original `+` (which becomes `%2B`) from an original space (which becomes `+`). `URLDecoder` decodes `%2B` back to a plus sign and `+` back to a space.

### Building a Form Body with Multiple Pairs

```java
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

public class FormBodyExample {
    static String formPart(String text) {
        return URLEncoder.encode(text, StandardCharsets.UTF_8);
    }

    static String pair(String name, String value) {
        return formPart(name) + "=" + formPart(value);
    }

    public static void main(String[] args) {
        String body =
            pair("name", "Nguyễn An") + "&" +
            pair("city", "Hà Nội") + "&" +
            pair("note", "a+b & c=d");

        System.out.println(body);
        // name=Nguy%E1%BB%85n+An&city=H%C3%A0+N%E1%BB%99i&note=a%2Bb+%26+c%3Dd
    }
}
```

In this example, **encode each name and each value before joining**; do not pass the already-joined body through `URLEncoder.encode` again, because `&` and `=` between fields would be encoded and the server might see only a single value.

### Sending a Form Body via Java HttpClient

```java
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class FormPostExample {
    static String enc(String s) {
        return URLEncoder.encode(s, StandardCharsets.UTF_8);
    }

    public static void main(String[] args) throws Exception {
        String form =
            "name=" + enc("Nguyễn An") +
            "&city=" + enc("Hà Nội");

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/contacts"))
            .header(
                "Content-Type",
                "application/x-www-form-urlencoded; charset=UTF-8"
            )
            .header("Accept", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(
                form, StandardCharsets.US_ASCII
            ))
            .build();

        HttpClient client = HttpClient.newHttpClient();
        HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        System.out.println(response.statusCode());
        System.out.println(response.headers()
            .firstValue("Content-Type").orElse("(none)"));
        System.out.println(response.body());
    }
}
```

Once `form` is UTF-8 encoded by `URLEncoder`, it contains only ASCII characters, so `BodyPublishers.ofString(form, US_ASCII)` preserves the exact bytes of the encoded string. UTF-8 can be used for that ASCII string with identical byte results. Choosing `BodyHandlers.ofString(UTF_8)` in the example is appropriate if **the response is UTF-8 JSON** per RFC 8259; real applications must inspect status and `Content-Type` before handling the response as JSON.

The `example.test` hosts in this lesson are illustrative only and are not live APIs.

## 8. JavaScript: URLSearchParams and fetch

In browsers and modern JavaScript environments, `URLSearchParams` is a convenient tool for building and reading form data:

```javascript
const params = new URLSearchParams();
params.append("name", "Nguyễn An");
params.append("note", "a+b & c=d");
params.append("tag", "http");
params.append("tag", "java");

console.log(params.toString());
// name=Nguy%E1%BB%85n+An&note=a%2Bb+%26+c%3Dd&tag=http&tag=java

console.log(params.get("note"));
// a+b & c=d

console.log(params.getAll("tag"));
// ["http", "java"]
```

`append()` preserves **repeated keys**, whereas `get()` retrieves the first value in this API. If the contract permits multiple values, use `getAll()` or iterate over pairs; do not immediately collapse into an object with one value per key if duplicates must be retained.

### Sending a Form with fetch

```javascript
const form = new URLSearchParams({
  name: "Nguyễn An",
  city: "Hà Nội"
});

const response = await fetch("/api/contacts", {
  method: "POST",
  headers: {
    Accept: "application/json"
  },
  body: form
});

console.log(response.status, response.headers.get("content-type"));
```

When passing a `URLSearchParams` instance as `body`, Fetch serializes it as `application/x-www-form-urlencoded` and automatically sets the appropriate `Content-Type` if the caller has not set one. There is no need to concatenate `&` and `=` manually or percent-encode values passed into `URLSearchParams`.

If data comes from an HTML form:

```javascript
const formElement = document.querySelector("#contact-form");
const params = new URLSearchParams(new FormData(formElement));

await fetch(formElement.action, {
  method: "POST",
  body: params
});
```

This approach works for forms with **text values only**. If the form includes files to upload as bytes, use `FormData` directly with `multipart/form-data` and let the browser set the boundary.

### Double-Encoding Trap

```javascript
const params = new URLSearchParams();

// RIGHT: pass original values to the library:
params.append("q", "Cà phê");

// WRONG: percent-encode manually and let URLSearchParams encode again:
params.append("wrong", "C%C3%A0+ph%C3%AA");

console.log(params.toString());
// q=C%C3%A0+ph%C3%AA&wrong=C%25C3%25A0%2Bph%25C3%25AA
```

Seeing `%` turn into `%25` indicates data may have been encoded **twice**. An application should have **a single layer responsible for properly encoding each component**.

## 9. Practicing with curl

### Sending a POST Form

```bash
curl -i 'https://api.example.test/contacts' \
  -H 'Accept: application/json' \
  --data-urlencode 'name=Nguyễn An' \
  --data-urlencode 'city=Hà Nội' \
  --data-urlencode 'note=a+b & c=d'
```

With `--data-urlencode`, curl encodes the corresponding value per the option's syntax and sends a POST request; data with spaces, plus signs, `&`, and Vietnamese characters is handled based on input bytes. Make sure your shell/terminal passes UTF-8 bytes to curl.

`curl --data-urlencode` does not automatically convert legacy encodings to UTF-8; it encodes **the input bytes**. To send Vietnamese properly, the source data must actually be in the encoding the server expects.

### Sending a GET Form

```bash
curl -i -G 'https://api.example.test/search' \
  --data-urlencode 'q=Cà phê & trà' \
  --data-urlencode 'page=1'
```

The `-G`/`--get` option places the specified pairs into the **URL query** instead of a POST body. `--data-urlencode` continues to handle percent-encoding names/values per curl's rules.

### Sending a Pre-Encoded Body

```bash
curl -i 'https://api.example.test/contacts' \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  --data-binary 'name=Nguy%E1%BB%85n+An&city=H%C3%A0+N%E1%BB%99i'
```

`--data-binary` sends the argument's content as the exact bytes provided; **it does not form-encode data for you**. When constructing the body manually, encoding each name and value properly is the application's responsibility. Do not pass `name=Nguyễn An` to `--data-binary` expecting curl to convert `Nguyễn An` to form-urlencoded.

### Inspecting in the Browser

Open **Developer Tools → Network**, select the request, and check:

- **Request Method**, **Request URL**: did the form go via GET or POST?
- **Request Headers → Content-Type**: is the request body truly `application/x-www-form-urlencoded`?
- **Query String Parameters** or **Form Data/Payload**: is the tool displaying decoded data? When in doubt, view the raw payload or original bytes.
- **Response Status**, **Response Content-Type**, **Response Body**: did the server return JSON, HTML, or an error message?

Developer tools often display **decoded values**, so distinguish what the UI shows from the actual `%HH` sequence sent on the wire.

## 10. How Do urlencoded, JSON, and multipart Differ?

Three formats frequently encountered on the client side:

| Criterion | `application/x-www-form-urlencoded` | `application/json` | `multipart/form-data` |
|---|---|---|---|
| Direct structure | List of name–value pairs | Objects, arrays, and JSON values | Multiple parts, each with its own headers/body |
| Value types | Primarily text strings | Number, boolean, null, string, object, array | Can include text fields and file data |
| Repeated keys | Can appear naturally | Duplicate property names should not be used for multi-value | Can have multiple parts with the same `name` |
| Character encoding | Form encoding and percent-encoding | UTF-8 JSON per RFC 8259 | Encoding rules per part/form |
| Large binary files | Inconvenient | Needs another representation, e.g., base64 (increases size) | Better suited |
| Sample `Content-Type` | `application/x-www-form-urlencoded` | `application/json` | `multipart/form-data; boundary=...` |

Example of the same information:

```text
name=Nguy%E1%BB%85n+An&active=true
```

and:

```json
{"name":"Nguyễn An","active":true}
```

In form-urlencoded, `active=true` is **the string `"true"`** after decoding; the application must convert it to a boolean if required by the contract. In JSON, unquoted `true` is JSON's boolean type. This is an important difference when validating and processing business logic.

### Are Names Like `items[]` Special?

`tags[]=http&tags[]=java` and `tags[0]=http&tags[1]=java` are **conventions** used by certain backends/frameworks to represent arrays or nested objects. `application/x-www-form-urlencoded` itself only describes name–value pairs; it does not define a universal standard that `[]` turns into an array or `user.name` turns into a nested object.

If deeply structured data is needed, consider JSON or define the exact naming convention and parsing rules on both sides.

## 11. Common HTTP Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| `415 Unsupported Media Type` | Endpoint only accepts JSON but client sent form-urlencoded, or vice versa | Check API contract, `Content-Type`, and actual body |
| `400 Bad Request` | Form missing required field, invalid percent-escape, or server cannot parse request | Inspect raw values, parse logs, and server-side validation |
| `413 Content Too Large` | Form body exceeds accepted limit | Reduce payload, raise limit reasonably, or choose an appropriate transfer mechanism |
| `414 URI Too Long` | GET form puts too much data into the URL | Shorten query or switch to POST if semantics/contract allow |
| Vietnamese text is garbled | Mismatched bytes/charset | Check encoding when building the form and when the server decodes |
| `+` turns into a space | Sent literal plus sign in form data | Encode plus signs as `%2B` using a library |
| Only one `tag` value remains | Backend dropped duplicate keys | Use a multi-value API or enforce a single-value rule |
| `%25`, `%2520` appear in data | Encoded multiple times or decoded too few times | Establish a single layer responsible for encoding/decoding |
| API returns HTML instead of JSON | Redirect to login page, proxy error, or server does not support JSON response | Check status, redirects, `Accept`, and response `Content-Type` |
| Form field disappears | Input is disabled, lacks `name`, or checkbox is unchecked | Check HTML successful controls rules and actual payload |

**`Content-Type` declares the format; it does not encode data automatically.** If the body is JSON while the header declares form-urlencoded, the server has the right to reject it or the parser may misread it. When fixing, align **header, body bytes, and endpoint contract**.

### Redirect After Form Submission

A common flow:

```http
POST /orders HTTP/1.1
Content-Type: application/x-www-form-urlencoded

product=42&quantity=2
```

After processing, the server may return:

```http
HTTP/1.1 303 See Other
Location: /orders/123
```

The client then performs a GET to `/orders/123`. This is the **Post/Redirect/Get** pattern, preventing users from accidentally resending a POST operation upon refreshing the page.

Do not confuse this with `307 Temporary Redirect` or `308 Permanent Redirect`, which are defined to preserve the method when the client redirects automatically. Resending a request body must follow proper redirect semantics and HTTP client policies.

## 12. Security and Validation of Form Data

Percent-encoding only helps represent characters within a delimiter-based syntax. It does **not** protect confidentiality or integrity. Important safeguards:

1. **Use HTTPS.** GET queries can still appear in URLs, browser history, server logs, and shared links; POST bodies can also be logged by clients, servers, or proxies. Avoid placing tokens/passwords in queries.
2. **Limit size and pair count.** A request with thousands of keys or huge values can consume excessive CPU/RAM during parsing.
3. **Check duplicate names.** If only one `role` or `amount` is permitted, specify how to handle `role=user&role=admin`. Proxies, frameworks, and application code may pick different values, leading to **HTTP parameter pollution**.
4. **Validate types and business rules.** After decoding, form values remain strings; `price=-1`, `quantity=abc`, or overly long values must be rejected per the contract.
5. **Escape on display.** Decoded data may contain HTML tags or special characters; do not insert them directly into HTML unsafely.
6. **Protect against CSRF when needed.** If the application uses login cookies and the form performs state-changing actions, apply CSRF tokens or equivalent protections, combined with Origin/Referer checks and proper cookie policies.
7. **Do not decode arbitrarily multiple times.** If proxies and the application decode a different number of times, discrepancies can arise between validation checks and execution.

Form parsing must use a trusted parser and an agreed contract; do not write a custom parser with `split("&")`/`split("=")` while ignoring edge cases or input limits.

## 13. Practicing Reading a Request–Response

Suppose a client wants to search for books with the keyword `HTTP & Java`:

```http
GET /books?q=HTTP+%26+Java&page=2 HTTP/1.1
Host: api.example.test
Accept: application/json
```

If the endpoint uses a form-encoding query parser, the server reads:

```text
q    = HTTP & Java
page = 2
```

The server returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=30

{"query":"HTTP & Java","page":2,"items":[]}
```

What to observe:

- The query is in the **request target**, so there is no form body to parse in this GET example.
- `Accept: application/json` expresses the response preference; `Content-Type: application/json` in the response states the actual data is JSON.
- `page=2` starts as a string; the server converts it to a number per the contract and checks the valid range.
- Caching for GET requests also depends on the full URI (including query), response headers, and cache policy; two different `q` values typically correspond to different results.
- If the server returns `302` to a login page or `400` with an HTML body, the client must inspect status and `Content-Type` before calling the JSON parser.

With a POST request sending a form, the name–value pair decoding rules **remain the same**, but they apply to the **body**, and the request's `Content-Type` must match the actual body.

## 14. Self-Check Questions

**Question 1.** To pass the value `C++` in the form parameter `lang`, how must the body be written?

**Answer:** `lang=C%2B%2B`. Writing `lang=C++` causes the form parser to decode the two `+` signs as two spaces.

**Question 2.** What is the value of `name` after UTF-8 decoding the body `name=An+Nguy%E1%BB%85n`?

**Answer:** `An Nguyễn`. `+` becomes a space; `%E1%BB%85` are the UTF-8 bytes of `ễ`.

**Question 3.** Why must the string be split into pairs before percent-decoding data?

**Answer:** Because `%26` inside a value represents literal `&` data. Decoding the whole string before splitting on `&` would create spurious fields.

**Question 4.** Is sending `tag=http&tag=java` invalid form-urlencoded?

**Answer:** No. The format allows repeated names. The backend must specify whether it accepts one or multiple values.

**Question 5.** Should you use `URLEncoder.encode("https://example.test/a/b", UTF_8)` to build a URL?

**Answer:** No. `URLEncoder` encodes **form name/value components**, not an entire URL; it will escape structural characters such as `:` and `/`.

**Question 6.** A request sends `Content-Type: application/x-www-form-urlencoded` but the body is `{"name":"An"}`. Why might the server return `400` or `415`?

**Answer:** Header and body violate the contract: the body has JSON syntax while the header declares form-urlencoded. The server may not support the declared body type or cannot read the expected data. Both sides must align on the format sent.

**Question 7.** A form has a binary file to upload. Should you use urlencoded or multipart?

**Answer:** Typically `multipart/form-data`, letting the HTTP library set the `boundary`. Urlencoded suits text name–value pairs; it is unsuitable for sending raw file bytes in standard form workflows.

**Question 8.** Does using POST urlencoded automatically protect a password from being read in transit or logs?

**Answer:** No. Percent-encoding is not security encryption. HTTPS and sensitive-data handling policies are required; POST bodies can still be logged in some systems.

## Key Takeaways

- **`application/x-www-form-urlencoded`** represents a list of name–value pairs using `=` and `&`; spaces in names/values become **`+`**, while literal plus signs become **`%2B`**.
- Percent-encoding applies to **encoded bytes**, commonly UTF-8. Unicode data must be encoded and decoded using consistent rules.
- For **GET forms**, data typically goes into the **URL query**; for **POST forms**, data typically goes into the **request body**, with `Content-Type: application/x-www-form-urlencoded`.
- **Encode each name and value before joining**; when decoding, split pairs/fields properly before decoding. Avoid double encoding and do not use a form decoder on an entire URL.
- Java's `URLEncoder`/`URLDecoder`, JavaScript's `URLSearchParams`, and `curl --data-urlencode` handle these rules correctly.
- After parsing, data still needs **validation, duplicate-key checks, and CSRF/HTTPS protection** where appropriate; percent-encoding provides no security.

### References

- [WHATWG URL Standard — application/x-www-form-urlencoded](https://url.spec.whatwg.org/#application/x-www-form-urlencoded)
- [WHATWG HTML Standard — Form submission](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#form-submission-algorithm)
- [RFC 9110 — HTTP Semantics: request methods, Content-Type, status, and redirects](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 3986 — Uniform Resource Identifier (URI): Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986.html)
- [MDN — Sending form data](https://developer.mozilla.org/en-US/docs/Learn_web_development/Extensions/Forms/Sending_and_retrieving_form_data)
- [Java SE — URLEncoder](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/URLEncoder.html)
- [MDN — URLSearchParams](https://developer.mozilla.org/en-US/docs/Web/API/URLSearchParams)
