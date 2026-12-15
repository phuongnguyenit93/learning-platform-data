# Key Representations: PEM, DER, JWK, and Conversion Pitfalls

## 1. Why Does the Same Key Have Multiple Representations?

A cryptographic key pair can be stored, exchanged, and used in many formats. Operating system tools, cryptographic libraries, key management systems, certificate authorities, and JOSE/JWT libraries do not always accept the same input format.

Common names:

- **PEM**: textual form with `BEGIN`/`END` labels and Base64-encoded content.
- **DER**: binary ASN.1 encoding.
- **PKCS#1**: ASN.1 structure dedicated to RSA keys.
- **PKCS#8**: generic wrapper structure for private keys.
- **SEC1**: private key structure for elliptic curves.
- **SubjectPublicKeyInfo (SPKI)**: ASN.1 structure wrapping a public key together with algorithm information.
- **X.509 certificate**: certificate containing a public key and certificate verification information.
- **JWK**: JSON representation of a key for JOSE.

A file with a `.pem` extension does not sufficiently identify its internal structure. A PEM file can contain RSA PKCS#1, PKCS#8, SPKI, an EC private key, or a certificate. Similarly, a `.der` file only indicates binary data; it does not tell you whether the data is a private key, public key, certificate, or signature.

Converting the wrong structure can cause parse errors, selecting the wrong key, losing parameters, altering byte meaning, or leaking a private key. With JWT, another subtle mistake is placing an ECDSA DER signature into JWS without converting it to the JOSE-specified format.

This article belongs to the **Interoperability and Migration** chapter of the **Security - JSON Web Token (JWT)** module. The content applies generally to JOSE/JWT, PKI, and cryptographic systems, independent of Java or any specific framework.

## 2. Distinguishing PEM, DER, and ASN.1

### 2.1. ASN.1 Describes Data Structures

ASN.1 is a language for describing typed data structures, such as `INTEGER`, `OBJECT IDENTIFIER`, `BIT STRING`, `OCTET STRING`, `SEQUENCE`, and optional fields.

A public key is not just a byte string. Its structure also conveys the algorithm or key type, algorithm parameters such as the curve OID, the public key components, and the outer wrapper expected by a protocol.

ASN.1 describes structure; it does not determine whether the data is trustworthy. Successful parsing does not prove a key belongs to a trusted issuer.

### 2.2. DER Is Binary Encoding

DER (Distinguished Encoding Rules) is a set of rules for encoding ASN.1 in a deterministic, canonical form. An ASN.1 structure can have multiple representations under BER, whereas DER enforces stricter rules to produce a unique representation for the same value.

Common characteristics:

- Data is binary.
- Uses ASN.1 tag, length, and value.
- Lengths are encoded per DER rules.
- Indefinite lengths (as in BER) are forbidden.
- `INTEGER` and other types must use canonical encoding.

DER is commonly used as the binary content inside PEM.

### 2.3. PEM Is Textual Armor

PEM is a textual representation for binary structures, typically created by Base64-encoding DER and placing it between header/footer label lines:

~~~text
-----BEGIN PUBLIC KEY-----
BASE64_ENCODED_DER_DATA
-----END PUBLIC KEY-----
~~~

The `BEGIN`/`END` lines indicate the wrapped structure type. The Base64 block contains the bytes of that structure. PEM does not alter the algorithm or key values; it is a presentation layer for storing in config files, transmitting over text-based systems, and inspecting with tools.

### 2.4. Relationship Among the Three Concepts

~~~text
Logical key
    |
    v
ASN.1 structure
    |
    v
DER binary encoding
    |
    +---- Base64 + BEGIN/END label ----> PEM text
    |
    +---- parse as binary -------------> DER file
~~~

PEM and DER are not two key algorithms. Converting PEM to DER usually only strips the textual armor and decodes Base64, but the parser must still verify the label and expected ASN.1 structure.

### 2.5. Not Every Base64 String Is Valid PEM

A Base64 string can hold arbitrary bytes. Decoding successfully does not prove the bytes are valid DER or the required key type.

The parsing workflow must verify the PEM label, expected ASN.1 type, algorithm and parameters, mandatory components, and reject trailing data or ambiguous structures outside policy.

## 3. Common PEM Labels and Corresponding Structures

### 3.1. Quick Identification Table

| PEM label | Typical structure | Meaning |
| --- | --- | --- |
| `BEGIN PUBLIC KEY` | SubjectPublicKeyInfo (SPKI) | Generic public key with `AlgorithmIdentifier` |
| `BEGIN RSA PUBLIC KEY` | PKCS#1 `RSAPublicKey` | RSA public key containing modulus and public exponent |
| `BEGIN PRIVATE KEY` | PKCS#8 `PrivateKeyInfo` / `OneAsymmetricKey` | Generically wrapped private key |
| `BEGIN ENCRYPTED PRIVATE KEY` | PKCS#8 `EncryptedPrivateKeyInfo` | PKCS#8 private key encrypted with password-based encryption |
| `BEGIN RSA PRIVATE KEY` | PKCS#1 `RSAPrivateKey` | Traditional RSA private key |
| `BEGIN EC PRIVATE KEY` | SEC1 `ECPrivateKey` | Elliptic curve private key |
| `BEGIN CERTIFICATE` | X.509 Certificate | Digital certificate containing SPKI |
| `BEGIN CERTIFICATE REQUEST` | PKCS#10 CSR | Certificate signing request |

The label is an important indicator, not a substitute for parsing and validating the content. Never change `RSA` in a label to `PUBLIC KEY` by editing text.

### 3.2. `PUBLIC KEY` and `RSA PUBLIC KEY` Differ

`BEGIN PUBLIC KEY` typically contains SPKI. SPKI has an `AlgorithmIdentifier` specifying the algorithm and parameters, plus a `BIT STRING` containing the algorithm-specific public key.

`BEGIN RSA PUBLIC KEY` contains the PKCS#1 `RSAPublicKey` structure, essentially modulus `n` and public exponent `e`. It lacks the outer SPKI `AlgorithmIdentifier` wrapper.

The two structures can represent the same RSA public key yet have different DER bytes. A parser accepting only SPKI will reject raw PKCS#1.

### 3.3. `PRIVATE KEY` and `RSA PRIVATE KEY` Differ

`BEGIN PRIVATE KEY` is typically PKCS#8. This structure wraps version, `AlgorithmIdentifier`, algorithm-specific private key bytes, and optional fields depending on version/format.

`BEGIN RSA PRIVATE KEY` is typically PKCS#1, containing the RSA components directly such as `n`, `e`, `d`, `p`, `q`, and CRT parameters.

PKCS#8 can carry many kinds of private keys; PKCS#1 is specific to RSA.

### 3.4. `EC PRIVATE KEY` and `PRIVATE KEY` Differ

`BEGIN EC PRIVATE KEY` typically contains SEC1 `ECPrivateKey`. It has the private scalar and may include curve parameters or the public point.

`BEGIN PRIVATE KEY` for EC is typically PKCS#8 wrapping the EC private key and `AlgorithmIdentifier`. Some tools or libraries accept only PKCS#8; others support SEC1 as well.

You cannot change a SEC1 label to PKCS#8 without performing an actual structural conversion.

### 3.5. `ENCRYPTED PRIVATE KEY`

`BEGIN ENCRYPTED PRIVATE KEY` typically contains PKCS#8 `EncryptedPrivateKeyInfo`. The private key data is encrypted and requires a passphrase along with the matching KDF/cipher algorithm to decrypt.

Traditional PEM may use separate headers like `Proc-Type` or `DEK-Info` to represent legacy encryption. This is not the same structure as PKCS#8 `EncryptedPrivateKeyInfo`.

Do not delete encryption headers or rewrite labels to "decrypt" a file. Use a parser that understands the exact format and passphrase.

## 4. Important ASN.1 Structures

### 4.1. SubjectPublicKeyInfo

SPKI is the common structure for public keys:

~~~text
SubjectPublicKeyInfo ::= SEQUENCE {
    algorithm         AlgorithmIdentifier,
    subjectPublicKey  BIT STRING
}
~~~

`AlgorithmIdentifier` specifies the key type and may contain parameters such as the curve. `BIT STRING` holds the public key formatted per the algorithm.

SPKI is commonly used with the PEM label `BEGIN PUBLIC KEY` and in the public key field of an X.509 certificate.

### 4.2. PKCS#1 RSA Public Key

~~~text
RSAPublicKey ::= SEQUENCE {
    modulus           INTEGER,
    publicExponent    INTEGER
}
~~~

In an RSA JWK, these two values become `n` and `e`. An ASN.1 `INTEGER` is a signed two's-complement integer; JWK `Base64urlUInt` is an unsigned big-endian representation. Conversion must handle the sign-padding byte properly.

### 4.3. PKCS#1 RSA Private Key

A PKCS#1 RSA private key contains:

~~~text
RSAPrivateKey ::= SEQUENCE {
    version           INTEGER,
    modulus           INTEGER,
    publicExponent    INTEGER,
    privateExponent   INTEGER,
    prime1            INTEGER,
    prime2            INTEGER,
    exponent1         INTEGER,
    exponent2         INTEGER,
    coefficient       INTEGER,
    otherPrimeInfos   OPTIONAL
}
~~~

Common mapping to RSA private JWK:

| PKCS#1 | RSA JWK |
| --- | --- |
| modulus | `n` |
| publicExponent | `e` |
| privateExponent | `d` |
| prime1 | `p` |
| prime2 | `q` |
| exponent1 | `dp` |
| exponent2 | `dq` |
| coefficient | `qi` |
| otherPrimeInfos | `oth` if supported by implementation |

`qi` in JWK is the inverse of `q` modulo `p`. Never swap `p` and `q` without recomputing the CRT parameters. If the key is multi-prime RSA, handle `oth` per standard and verify whether the target library supports it.

### 4.4. PKCS#8 Private Key

PKCS#8 places an algorithm-specific private key inside a generic wrapper:

~~~text
PrivateKeyInfo / OneAsymmetricKey
    version
    privateKeyAlgorithm
    privateKey
    attributes? / publicKey?
~~~

The wrapper specifies the algorithm; the `privateKey` field contains that algorithm's specific encoding. Thus, parsing PKCS#8 requires parsing the inner private key structure rather than treating the entire `OCTET STRING` as a raw scalar.

### 4.5. SEC1 EC Private Key

SEC1 `ECPrivateKey` holds the private scalar and may contain parameters/public key:

~~~text
ECPrivateKey ::= SEQUENCE {
    version        INTEGER,
    privateKey     OCTET STRING,
    parameters     [0] ECParameters OPTIONAL,
    publicKey      [1] BIT STRING OPTIONAL
}
~~~

The private scalar is an integer over the curve. The public point may be encoded according to point format rules. Converting to an EC JWK requires knowing the curve, field length, and coordinate representation.

## 5. JWK and JWKS

### 5.1. What Is a JWK?

JSON Web Key (JWK) is a JSON object representing a key. A JWK has a `kty` field identifying the key type and component fields appropriate to that type.

RSA public JWK example:

~~~json
{
  "kty": "RSA",
  "kid": "rsa-2026-01",
  "use": "sig",
  "alg": "RS256",
  "n": "<base64url-unsigned-modulus>",
  "e": "AQAB"
}
~~~

### 5.2. What Is a JWKS?

A JWK Set is a JSON object with a `keys` field containing an array of JWKs:

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "rsa-2026-01",
      "use": "sig",
      "alg": "RS256",
      "n": "<modulus>",
      "e": "AQAB"
    }
  ]
}
~~~

JWKS is a container for multiple JWKs; it is not an encrypted standalone private key format. A public JWKS endpoint normally serves only public keys and must never contain private key material.

### 5.3. Metadata Fields

| Field | Meaning |
| --- | --- |
| `kty` | Key Type, e.g., `RSA`, `EC`, `OKP`, `oct` |
| `kid` | Key ID for selecting a key |
| `use` | Intended usage, e.g., `sig` or `enc` |
| `key_ops` | Allowed operations, e.g., `verify` |
| `alg` | JOSE algorithm associated with the key if declared |
| `x5c` | X.509 certificate chain as Base64 DER |
| `x5t` | SHA-1 certificate thumbprint, Base64URL |
| `x5t#S256` | SHA-256 certificate thumbprint, Base64URL |
| `x5u` | URI pointing to a certificate chain |

If both `use` and `key_ops` appear, they must be consistent. Do not treat `kid`, `use`, or `alg` as proof of a valid signature; the verifier must still enforce policy and cryptographic operations.

### 5.4. Public vs. Private JWK

An RSA public JWK needs only `kty`, `n`, `e`, plus appropriate metadata. An RSA private JWK adds `d`, `p`, `q`, `dp`, `dq`, `qi`, and optionally `oth`.

An EC public JWK has `kty`, `crv`, `x`, `y`. An EC private JWK adds `d`.

An OKP public JWK has `kty=OKP`, `crv`, and `x`; a private JWK adds `d`.

A `kty=oct` JWK holds a symmetric key in `k`. This is a secret key and must never be published on a public JWKS endpoint.

## 6. Mapping RSA Keys to JWK

### 6.1. RSA Public Key

An RSA public key consists of modulus `n` and public exponent `e`. JWK represents both values as Base64URL-encoded unsigned integers:

~~~json
{
  "kty": "RSA",
  "n": "sXch...",
  "e": "AQAB"
}
~~~

`AQAB` commonly represents `65537`. Do not assume every RSA key uses this exponent; always extract the actual value from the key.

### 6.2. `Base64urlUInt`

RFC 7518 defines `Base64urlUInt` for positive integers in JWK:

1. Represent the number as an unsigned big-endian octet string.
2. Use the minimum representation, with no extra leading zero octets.
3. Base64URL-encode it.
4. Omit `=` padding per Base64URL rules.

ASN.1 `INTEGER`, on the other hand, is signed two's complement. If the most significant bit of a positive integer's top byte is 1, DER prepends a `00` byte to keep the sign positive.

Conceptual example:

~~~text
DER INTEGER content:
  00 A4 21 ...
  ^^
  sign-protection byte

JWK Base64urlUInt input:
     A4 21 ...
~~~

Only strip the leading `00` byte when the parser determines it is the sign-padding byte of a positive `INTEGER`. Never trim bytes by guesswork or delete all leading zeros without checking the data type.

### 6.3. RSA Private Key

Component mapping:

~~~text
PKCS#1 modulus          -> JWK n
PKCS#1 publicExponent   -> JWK e
PKCS#1 privateExponent  -> JWK d
PKCS#1 prime1           -> JWK p
PKCS#1 prime2           -> JWK q
PKCS#1 exponent1        -> JWK dp
PKCS#1 exponent2        -> JWK dq
PKCS#1 coefficient      -> JWK qi
~~~

Each integer is converted via `Base64urlUInt`. Never Base64URL-encode an entire DER file or PKCS#8 `OCTET STRING` and assign it to `d`.

### 6.4. Checking RSA Consistency

After conversion:

- Check `n = p × q` for two-prime RSA.
- Check that `d`, `e`, and CRT parameters satisfy the mathematical relations.
- Check that `dp` and `dq` correspond to the private exponent modulo `p-1` and `q-1`.
- Check that `qi` matches the JWK/RFC definition.
- Derive the public key from the private key and compare `n`, `e`.
- Test sign/verify with an independent test vector.

Do not attempt to fix invalid parameters simply by swapping `p` and `q` without recalculating related values.

## 7. Mapping EC Keys to JWK

### 7.1. EC Public Key

An EC public key consists of a curve and a public point `Q = (x, y)`. EC JWK uses:

~~~json
{
  "kty": "EC",
  "crv": "P-256",
  "x": "<base64url-x-coordinate>",
  "y": "<base64url-y-coordinate>"
}
~~~

### 7.2. Curve Name and OID

In SPKI or SEC1, the curve may be represented by an OID. JWK uses JOSE curve names, for example:

| JWK `crv` | Curve |
| --- | --- |
| `P-256` | NIST P-256 / secp256r1 |
| `P-384` | NIST P-384 / secp384r1 |
| `P-521` | NIST P-521 / secp521r1 |

Do not confuse `P-256` with an OID string or a library-specific curve name. Maintain an explicit mapping and verify the exact curve.

### 7.3. Fixed Coordinate Lengths

`x` and `y` in an EC JWK are octet strings sized to the curve's field size:

| Curve | `x` length | `y` length |
| --- | ---: | ---: |
| P-256 | 32 bytes | 32 bytes |
| P-384 | 48 bytes | 48 bytes |
| P-521 | 66 bytes | 66 bytes |

If a coordinate integer is shorter than the required length, left-pad it with `00` bytes to reach full length. Do not strip leading zeros from coordinates the way RSA `Base64urlUInt` does.

This is a critical distinction:

- RSA `n`, `e`, `d` are `Base64urlUInt` with minimal unsigned representation.
- EC `x`, `y`, `d` use curve/field octet length with appropriate padding.

### 7.4. EC Private Scalar

An EC JWK private key has a `d` field. This value must be encoded at the curve's required length and lie within the valid scalar range. Never use the entire SEC1 DER or PKCS#8 `privateKey` `OCTET STRING` as `d`.

The public point `(x, y)` must correspond to private scalar `d` on the exact curve. If the private structure lacks the public point, derive the public point via elliptic curve point multiplication from the private scalar and curve.

### 7.5. EC Point in SPKI

The public point is typically placed inside a `BIT STRING` using point encoding—for example, an uncompressed point starts with byte `04`, followed by `x` and `y`. Byte `04` is the uncompressed-point tag and does not belong to either `x` or `y`.

Do not slice byte strings by guessed lengths. Parse SPKI, determine the curve and point format, validate that the point lies on the curve, and only then extract `x`, `y`.

## 8. Mapping OKP and Symmetric Keys

### 8.1. OKP

JWK uses `kty=OKP` for octet key pairs such as `Ed25519`:

~~~json
{
  "kty": "OKP",
  "crv": "Ed25519",
  "x": "<base64url-public-key>"
}
~~~

A private JWK adds `d`:

~~~json
{
  "kty": "OKP",
  "crv": "Ed25519",
  "x": "<base64url-public-key>",
  "d": "<base64url-private-seed>"
}
~~~

For `Ed25519`, the raw public key is typically 32 bytes and the private seed per JOSE is also 32 bytes. The PKCS#8 structure has an ASN.1 wrapper around the key bytes; never copy the full DER or wrapper bytes into `d`.

### 8.2. Do Not Confuse `Ed25519` with `X25519`

`Ed25519` is for digital signatures; `X25519` is for key agreement. Both can appear as `OKP`, but their `crv` and purpose differ.

Never use an `X25519` public key to verify EdDSA or an `Ed25519` private key for key agreement merely because both belong to the Curve25519 family.

### 8.3. Symmetric JWK

A `kty=oct` JWK uses the `k` field for raw symmetric key bytes:

~~~json
{
  "kty": "oct",
  "alg": "HS256",
  "k": "<base64url-secret>"
}
~~~

This is a secret. Never put `oct` JWKs into a public JWKS. Never log them, send them to unauthorized clients, or store them in a repository. With HMAC, verifying parties also gain signing capability because they share the secret; this differs from public-key signatures.

## 9. X.509 Certificates, SPKI, and `x5c`

### 9.1. A Certificate Is Not a Raw Public Key

An X.509 certificate contains issuer and subject, validity period, serial number, `SubjectPublicKeyInfo`, extensions such as Key Usage/Extended Key Usage/Basic Constraints, and a signature from the CA or issuer certificate.

The public key sits inside the certificate, but the certificate also carries identity assertions and a trust chain. Extracting the public key from a certificate does not equate to verifying the certificate chain.

### 9.2. `BEGIN CERTIFICATE`

The PEM label `BEGIN CERTIFICATE` normally contains a DER-encoded X.509 certificate. Do not parse a certificate as if it were SPKI or a PKCS#1 public key.

To obtain the public key, parse the certificate and extract SPKI. At the same time, if the business logic relies on certificate trust, validate the chain, validity, revocation, name constraints, and Key Usage per policy.

### 9.3. JWK `x5c`

The `x5c` field in JWK is an array of standard Base64-encoded certificates, where each element contains a DER certificate. It does not use Base64URL encoding like `n`, `e`, `x`, `y`.

Key points:

- `x5c` contains certificates, not raw public keys.
- The first certificate must correspond to the public key in the JWK per the applicable profile.
- The certificate chain must be verified separately if the system relies on PKI trust.
- `x5t` and `x5t#S256` are certificate thumbprints, not JWK thumbprints.

Never convert `x5c` to `n` by merely Base64-decoding it. Parse the certificate and extract the public key from SPKI.

### 9.4. Certificate Key Usage

If a public key comes from a certificate, verify Key Usage/Extended Key Usage against the intended purpose. A certificate issued for key encipherment or client authentication is not automatically suitable for JWT signing. Cross-check against issuer policy and the token profile.

## 10. JWK Thumbprint and `kid`

### 10.1. JWK Thumbprint

RFC 7638 defines how to compute a thumbprint from the minimal set of JWK members required for each key type. The members are canonicalized in deterministic order and format, then hashed.

For example, an RSA thumbprint uses `e`, `kty`, `n`; EC uses `crv`, `kty`, `x`, `y`; OKP uses `crv`, `kty`, `x`.

Do not hash arbitrary JSON text and call it a JWK thumbprint. Member order, whitespace, or metadata can vary even for the exact same key.

### 10.2. `kid` Is Not Necessarily a Thumbprint

`kid` is an identifier chosen by the issuer. It may be derived from a thumbprint, but is not required to be. An issuer may use a UUID, version, or key management ID.

If using a thumbprint as `kid`, use the RFC-compliant hash algorithm and canonicalization, namespace by issuer if needed, never reuse an identifier for different key material, and ensure all producers and verifiers compute it identically.

### 10.3. Thumbprints Do Not Prove Origin

A thumbprint deterministically identifies a public key. It does not prove that the key belongs to a trusted issuer or has a valid certificate chain.

Trust still comes from issuer configuration, trusted JWKS URI, TLS, signature verification, and policy.

## 11. Base64, Base64URL, and Common Byte Pitfalls

### 11.1. Base64 and Base64URL Differ

Base64URL replaces two characters:

| Base64 | Base64URL |
| --- | --- |
| `+` | `-` |
| `/` | `_` |

JOSE typically omits `=` padding in Base64URL. PEM typically uses standard Base64 with padding per textual encoding rules.

Do not use a standard Base64 decoder on JWK fields or JWS compact segments without handling Base64URL properly. Conversely, do not use a Base64URL decoder to parse PEM content if the parser expects standard Base64.

### 11.2. Padding and Length

Standard Base64 may have `=` padding. Base64URL in JOSE is normally represented unpadded. Decoders must enforce format rules and reject malformed encodings.

Never blindly add or strip padding without validating length. An overly permissive decoder can mask truncated data or transmission corruption.

### 11.3. Leading Zeros Differ Across Types

- Positive ASN.1 `INTEGER`s may have a `00` sign-padding byte.
- RSA JWK `Base64urlUInt` uses minimal unsigned representation.
- EC coordinates require fixed length and may need leading zeros preserved/padded.
- Raw `Ed25519` keys have fixed algorithm-defined length.

A shared leading-zero trimming helper used across all key types can corrupt EC coordinates or raw keys.

### 11.4. Do Not Confuse DER Bytes with Base64 Text

A PEM file is text; DER is binary. If you Base64-encode an entire PEM file, the result is Base64 of the `BEGIN`/`END` lines and the Base64 text, not a DER key. JWK fields must receive the exact key component bytes, not the file container.

## 12. ECDSA DER Signatures vs. JWS Signatures

### 12.1. A Very Common Interoperability Failure

Many cryptographic APIs return ECDSA signatures in ASN.1 DER format:

~~~text
SEQUENCE {
    INTEGER r
    INTEGER s
}
~~~

Meanwhile, JWS per RFC 7515 and RFC 7518 requires ECDSA signatures in raw fixed-width format:

~~~text
R || S
~~~

The two formats carry the same mathematical values `r` and `s`, but their byte representations differ. You cannot place a DER signature directly into a JWS signature segment.

### 12.2. JOSE Signature Lengths

| JWS algorithm | Curve | R length | S length | Total signature |
| --- | --- | ---: | ---: | ---: |
| ES256 | P-256 | 32 bytes | 32 bytes | 64 bytes |
| ES384 | P-384 | 48 bytes | 48 bytes | 96 bytes |
| ES512 | P-521 | 66 bytes | 66 bytes | 132 bytes |

Lengths are fixed per curve, not determined by the actual DER `INTEGER` length.

### 12.3. DER `INTEGER` May Add a `00` Byte

In DER, `INTEGER` is signed. If the top bit of a positive integer's first byte is 1, a `00` byte is prepended to keep the value positive.

Illustrative example:

~~~text
DER INTEGER r:
  02 21 00 A8 ...
        ^^
        sign padding

JOSE R:
  A8 ... (left-padded after valid integer parsing)
~~~

Procedure to convert DER to JOSE:

1. Parse the DER `SEQUENCE`.
2. Require exactly two positive `INTEGER`s `r` and `s`.
3. Require `1 <= r,s < curve_order`.
4. Convert each number to unsigned big-endian.
5. Strip sign-padding per ASN.1 parser rules.
6. Left-pad each value to the curve's fixed width.
7. Concatenate `R` and `S`.

Do not slice leading or trailing bytes arbitrarily. Reject negative `INTEGER`s, out-of-range values, and non-canonical DER.

### 12.4. Converting JOSE `R||S` Back to DER

When an ECDSA verification library accepts only DER:

1. Base64URL-decode the JWS signature segment.
2. Verify the total length matches the curve.
3. Split into fixed-width `R` and `S` halves.
4. Parse each half as an unsigned integer.
5. Verify range `1..n-1`.
6. Encode each value as a canonical ASN.1 DER positive `INTEGER`, adding sign-padding when needed.
7. Wrap in a DER `SEQUENCE`.
8. Pass the DER signature to the verify API.

This is an encoding conversion, not a change to the mathematical signature.

### 12.5. RSA and EdDSA Do Not Use ECDSA DER Format

A JWS RSA signature segment contains raw RSA signature octets of modulus length. Never wrap it in an ASN.1 ECDSA `SEQUENCE`.

An `Ed25519` signature is raw signature bytes per EdDSA, typically 64 bytes. Never convert it into a pair of DER `INTEGER`s.

Always identify the JWS algorithm before selecting a signature encoding adapter.

## 13. Common Conversion Mistakes

| Mistake | Cause | Symptom |
| --- | --- | --- |
| Feeding PKCS#1 into an SPKI-only parser | Confusing `RSA PUBLIC KEY` with `PUBLIC KEY` | Parse error or missing algorithm identifier |
| Changing PEM labels by text editing | Not converting ASN.1 structure | ASN.1 parse failure |
| Putting DER private key into JWK `d` | Confusing container with key component | Key import failure or wrong key |
| Using Base64 instead of Base64URL | Mixing up alphabets/padding | Decode failure or wrong bytes |
| Ignoring RSA `INTEGER` sign byte | Confusing signed ASN.1 with unsigned JWK | Wrong modulus/exponent |
| Trimming zeros from EC coordinates | Applying RSA rule to EC | Wrong public point or import failure |
| Missing curve identification | Lost OID/parameters | Coordinate length mismatch or wrong curve |
| Putting EC DER signature directly into JWS | Confusing DER `SEQUENCE` with `R\|\|S` | Signature verification failure |
| Feeding JWS `R\|\|S` into DER-only API | Missing adapter | ASN.1 decode error |
| Using `Ed25519` key as `X25519` | Confusing curve purposes | Incompatible operation |
| Putting certificate DER into `n` | Confusing certificate with public key | Malformed JWK structure |
| Passing `x5c` Base64 to Base64URL decoder | Confusing encodings | Corrupted certificate bytes |
| Publishing private JWK | Not separating public/private members | Exposes signing or decryption capability |
| Not verifying public/private pair match | Only checking parse success | Verification fails despite successful import |
| Losing algorithm metadata | Converting only key bytes | Algorithm/profile mismatch |

## 14. Converting with OpenSSL

### 14.1. Identify the File Type First

Check the PEM label by inspecting the top of the file. Then use the appropriate command to parse the structure. Never rely on `.pem`, `.key`, `.pub`, or `.der` extensions to guess the data type.

### 14.2. Export Public Key as SPKI PEM

From a private key:

~~~bash
openssl pkey -in private-key.pem -pubout -out public-key.pem
~~~

The `-pubout` flag outputs the public key. The standard output uses SPKI with the PEM label `BEGIN PUBLIC KEY`.

### 14.3. Convert SPKI PEM to DER

~~~bash
openssl pkey -pubin -in public-key.pem -outform DER -out public-key.der
~~~

### 14.4. Convert SPKI DER to PEM

~~~bash
openssl pkey -pubin -inform DER -in public-key.der -pubout -out public-key.pem
~~~

### 14.5. Convert Private Key to PKCS#8 DER

For an input private key supported by OpenSSL:

~~~bash
openssl pkcs8 -topk8 -nocrypt -in private-key.pem -outform DER -out private-pkcs8.der
~~~

The `-nocrypt` option creates an unencrypted PKCS#8 file. The output file remains a sensitive private key; protect file permissions and storage locations.

To create an encrypted PKCS#8 PEM, use encryption flags and passphrases per environment policy. Never place passphrases directly on the command line or in shell history.

### 14.6. Convert PKCS#8 DER to PEM

~~~bash
openssl pkcs8 -inform DER -in private-pkcs8.der -nocrypt -out private-pkcs8.pem
~~~

If the file is encrypted, supply the passphrase through a secure mechanism supported by OpenSSL.

### 14.7. Convert PKCS#1 RSA Private Key to PKCS#8

~~~bash
openssl pkcs8 -topk8 -in rsa-private-pkcs1.pem -nocrypt -out rsa-private-pkcs8.pem
~~~

### 14.8. Export RSA Private Key in Traditional PKCS#1 Format

~~~bash
openssl rsa -in rsa-private-pkcs8.pem -traditional -out rsa-private-pkcs1.pem
~~~

This command applies only to RSA. Do not use `openssl rsa` to convert EC or OKP keys.

### 14.9. Extract Public Key from a Certificate

~~~bash
openssl x509 -in certificate.pem -pubkey -noout -out public-key.pem
~~~

This command extracts the SPKI public key. It does not validate the certificate chain, hostname, validity, or revocation.

### 14.10. Inspect DER Structure

~~~bash
openssl asn1parse -inform DER -in public-key.der -i
~~~

This command helps inspect the ASN.1 structure. Do not treat its output as proof that the key belongs to a trusted issuer.

### 14.11. Check Key Consistency

~~~bash
openssl pkey -in private-key.pem -check -noout
openssl pkey -pubin -in public-key.pem -pubcheck -noout
~~~

Depending on the OpenSSL version and key type, some flags may vary. Check the help output for your version and test in a non-production environment before putting commands into pipelines.

### 14.12. OpenSSL Does Not Turn Every Key into JWK by Format Conversion Alone

The commands above handle PEM/DER and key structures. To generate JWK/JWKS, use a verified JOSE parser or tool that understands the exact RFC algorithms and mappings. Never slice text output manually to construct JSON keys.

## 15. Safe Conversion Workflow

### 15.1. Step 1: Identify the Source

Record the PEM label or expected DER type, algorithm and key type, curve/key size, private vs. public, encryption status, issuing source and intended usage, current key ID, and related token profile.

If the structure cannot be determined, halt conversion and verify the source. Never try parsers sequentially on untrusted or unidentified production data.

### 15.2. Step 2: Strict Parsing

The parser must validate the ASN.1 structure, algorithm, parameters, and mandatory components. Reject mismatched PEM labels, malformed Base64, non-canonical or truncated DER, trailing data outside allowed structures, out-of-policy key sizes/curves, private keys missing required parameters, and invalid certificate/key material.

### 15.3. Step 3: Normalize the Public Key

Extract the public key as SPKI or a parsed key object. Verify the algorithm and parameters. If converting to JWK, emit the public members matching the key type.

Never include private members in a public JWKS. If a private JWK is needed by an internal system, store it in a secret vault/KMS with strict access controls.

### 15.4. Step 4: Verify Equivalence

After conversion:

1. Import the key in the target format.
2. Re-export the public key in a canonical format.
3. Compare key material or RFC JWK thumbprint.
4. Verify algorithm and curve/key size.
5. Test sign/verify using an independent test vector.
6. Confirm different implementations produce identical results.

Do not compare raw file bytes alone, because PEM wrapping, DER containers, or metadata can differ for the same logical key.

### 15.5. Step 5: Protect Private Keys During Conversion

- Perform conversions in a controlled environment.
- Restrict read permissions on input/output files.
- Never write private keys into logs, terminal transcripts, tickets, or chat.
- Never pass passphrases on the command line.
- Delete temporary files per policy and audit snapshots/backups.
- Prefer HSM/KMS/secret managers for production private keys.
- Distribute public keys only via JWKS or authenticated channels.

### 15.6. Step 6: Migration and Rotation

If changing formats without changing key material, `kid` and trust metadata must remain consistent. If replacing key material at the same time, assign a new `kid` and perform rotation with an overlap window per policy.

Never reuse a `kid` for a different key merely because the new file shares the same filename.

## 16. PEM/DER/JWK in the JWT Issuance and Verification Workflow

### 16.1. Issuer

The issuer may keep the private key in a KMS/HSM or protected key store. The signing library accepts a key object or a supported private key format and generates a JWS compact token.

~~~text
Private key (protected)
       |
       v
Signing operation
       |
       v
JWT / JWS

Public key
       |
       v
JWK public representation
       |
       v
JWKS endpoint
~~~

Never put private keys in a public JWKS. Never expose private PEM or private JWK to resource servers.

### 16.2. Resource Server

The resource server fetches JWKS from a trusted issuer, parses public JWKs, selects keys by `kid`, and verifies signatures. Format conversions must preserve the exact algorithm and key material.

If a library only accepts PEM/DER, convert the public JWK into a key object and export SPKI PEM/DER, or use a JWK import API. Never build a PEM by Base64URL-decoding `n` and adding a `PUBLIC KEY` label; RSA SPKI also requires the ASN.1 wrapper and `AlgorithmIdentifier`.

### 16.3. Data Layers to Distinguish

| Layer | Example | Role |
| --- | --- | --- |
| Key material | RSA `n`/`e`/`d` or EC `d`/`x`/`y` | Cryptographic values |
| ASN.1 structure | PKCS#1, PKCS#8, SPKI, SEC1 | Key packaging structure |
| Encoding | DER | Encodes ASN.1 into bytes |
| Textual armor | PEM | Base64 + label |
| JOSE representation | JWK/JWKS | JSON representation for keys |
| Signature representation | JWS signature segment | Byte format defined by JOSE algorithm |

Interoperability errors commonly arise from confusing one layer with another—such as treating an entire DER container as key material or using a DER signature instead of a raw JWS signature.

## 17. Cross-Library and Cross-Platform Compatibility Testing

### 17.1. Import/Export Testing

For every supported key type:

- Import PEM PKCS#8.
- Import RSA PKCS#1 if required by profile.
- Import EC SEC1 if required by profile.
- Import SPKI public key.
- Parse X.509 certificate and extract SPKI.
- Parse JWK/JWKS.
- Re-export JWK or SPKI.
- Compare public key thumbprints.

Document which formats are mandatory and which are supported solely for legacy compatibility.

### 17.2. Cross-Format Sign/Verify Testing

Generate a test key once, export it across formats, and test with multiple implementations:

~~~text
Key fixture
   |
   +--> PEM / PKCS#8
   |
   +--> DER / PKCS#8
   |
   +--> SPKI public
   |
   +--> JWK public/private (test only)
            |
            v
      Implementation A signs
            |
            v
      Implementation B verifies
            |
            v
      Implementation C verifies
~~~

Also test the reverse direction: tokens signed by implementation B must verify in A and C. Use fixed messages and test vectors so results are reproducible.

### 17.3. Specific ECDSA Testing

For `ES256`/`ES384`/`ES512`:

- DER signatures from cryptographic APIs must be converted to `R||S` before creating JWS.
- JWS `R||S` signatures must be converted to DER if the verify API requires DER.
- Verify exact lengths of 64/96/132 bytes.
- Test cases where DER `INTEGER`s have sign-padding.
- Test cases where `R` or `S` requires left-padding.
- Reject invalid signature lengths or out-of-range scalars.

### 17.4. Malformed Format Testing

Create negative fixtures:

- Correct PEM label with corrupted Base64.
- PEM label mismatching the ASN.1 structure.
- Truncated DER or DER with trailing bytes.
- PKCS#1 passed to an SPKI parser.
- Encrypted PKCS#8 with wrong passphrase.
- RSA JWK with invalid leading zeros.
- EC coordinates missing padding or wrong length.
- Unsupported curve OID.
- `Ed25519` and `X25519` swapped.
- Public JWK containing private fields against policy.
- `x5c` mistakenly encoded with Base64URL.
- ECDSA DER signature placed directly in JWS.

The expected outcome is explicit rejection, never falling back to permissive parsing or silently mutating unverified data.

## 18. Format Compatibility Matrix

| Source | Target | Critical conditions |
| --- | --- | --- |
| RSA PKCS#1 private PEM | PKCS#8 private PEM | Preserve exact `n`/`e`/`d`/`p`/`q` and CRT parameters |
| RSA PKCS#8 DER | RSA private key object | Parse wrapper and inner key structure |
| RSA SPKI DER | RSA public JWK | Parse `AlgorithmIdentifier`, extract `n`/`e`, `Base64urlUInt` |
| RSA PKCS#1 public DER | SPKI DER | Add exact `AlgorithmIdentifier` wrapper |
| EC SEC1 PEM | EC JWK | Identify curve, scalar `d`, point `x`/`y` |
| EC SPKI DER | EC JWK | Parse curve OID and public point |
| Ed25519 PKCS#8 | OKP JWK | Extract raw seed/public bytes, not DER wrapper |
| X.509 certificate | Public JWK | Extract SPKI; validate certificate trust separately |
| JWK RSA public | SPKI PEM | Construct ASN.1 SPKI wrapper, not just Base64-decode `n` |
| JWK EC public | SPKI DER | Construct `AlgorithmIdentifier` and EC point encoding |
| JWS ECDSA `R\|\|S` | Crypto API DER | Parse fixed-width halves and encode ASN.1 DER |
| Crypto API ECDSA DER | JWS `R\|\|S` | Parse `INTEGER`s, validate range, left-pad, and concatenate |

## 19. Common Errors and Resolutions

| Error | Cause | Resolution |
| --- | --- | --- |
| Relying on file extensions | `.pem`/`.der` do not specify structure | Check label and parse ASN.1 |
| Editing PEM label text | Does not convert structure | Use a converter supporting PKCS formats |
| Confusing SPKI and PKCS#1 | Different ASN.1 wrappers | Determine which wrapper the parser requires |
| Confusing PKCS#8 and PKCS#1 | Generic wrapper vs. RSA-specific | Convert structures explicitly |
| Confusing SEC1 and PKCS#8 | Different EC private formats | Parse exact curve/`AlgorithmIdentifier` |
| Decoding Base64 without validating DER | Only checks encoding layer | Parse ASN.1 and validate structure |
| Using Base64URL for PEM | Confusing two alphabets | Choose decoder matching the format |
| Arbitrarily stripping leading zeros | Misunderstanding `INTEGER`/coordinates | Apply rules specific to each key type |
| Passing certificate as public key | Confusing X.509 and SPKI | Extract SPKI from certificate |
| Putting private JWK in public JWKS | Not filtering private members | Publish only public projection |
| Turning raw JWK fields directly into PEM | Missing ASN.1 wrapper | Use standard key importer/exporter |
| ECDSA signature fails verification | DER and `R\|\|S` swapped | Convert encoding per RFC |
| Private key does not match public key | Wrong component converted | Derive and compare public key |
| Lost curve/algorithm metadata | Only raw bytes saved | Preserve `AlgorithmIdentifier`/profile |
| Unintended `kid` change on conversion | Inconsistent metadata | Manage `kid` by key material and issuer |

## 20. PEM/DER/JWK Migration Checklist

### 20.1. Identification

- [ ] Accurately identified PEM label or DER structure.
- [ ] Identified algorithm, key type, and curve/key size.
- [ ] Distinguished private key, public key, and certificate.
- [ ] Determined whether the key is encrypted.
- [ ] Confirmed whether target libraries require SPKI, PKCS#1, PKCS#8, or JWK.

### 20.2. Conversion

- [ ] ASN.1 parsed strictly.
- [ ] RSA `Base64urlUInt` encoded properly.
- [ ] EC coordinates have exact length and padding.
- [ ] Curve OID mapped accurately to JWK `crv`.
- [ ] OKP `Ed25519` not confused with `X25519`.
- [ ] Private JWK members excluded from public JWKS.
- [ ] `x5c` uses Base64 DER, not Base64URL.
- [ ] ECDSA DER signatures converted to JWS `R||S` and vice versa when required.
- [ ] Converted public key matches source key.

### 20.3. Protection

- [ ] Private keys never appear in logs, tickets, or repositories.
- [ ] Temporary files have restricted permissions.
- [ ] Passphrases never appear in command lines or shell history.
- [ ] Production private keys reside in KMS/HSM/appropriate secret storage.
- [ ] Public JWKS contains only public keys.
- [ ] Rotation and `kid` management plan is in place.

### 20.4. Compatibility

- [ ] Cross-implementation sign/verify succeeds.
- [ ] Test vectors stored for reproducibility.
- [ ] Format errors rejected cleanly.
- [ ] Certificate chain verified separately if `x5c` is used.
- [ ] Input/output formats documented for every system.

## 21. Self-Check Questions

1. At what layer do PEM and DER differ?
2. Why is a `.pem` file extension insufficient to identify a key's structure?
3. How does `BEGIN PUBLIC KEY` differ from `BEGIN RSA PUBLIC KEY`?
4. Which structures do PKCS#1, PKCS#8, and SEC1 represent?
5. Why can a positive ASN.1 `INTEGER` start with a `00` byte?
6. How does RSA JWK `n` differ from EC JWK `x` regarding padding rules?
7. Why can you not take the entire PKCS#8 DER as JWK `d`?
8. Does JWK `x5c` use Base64 or Base64URL?
9. How does a JWK thumbprint differ from `kid`?
10. Why cannot an ECDSA DER signature be placed directly into a JWS?
11. What are the JOSE signature lengths for `ES256`, `ES384`, and `ES512`?
12. Why cannot `Ed25519` and `X25519` be used interchangeably?
13. After extracting a public key from an X.509 certificate, what else must be verified?
14. What steps are needed to prove a key did not change after conversion?

## 22. Standards and References

- [RFC 7468 — Textual Encodings of PKIX, PKCS, and CMS Structures](https://www.rfc-editor.org/rfc/rfc7468), textual encoding and PEM labels.
- [RFC 5208 — PKCS #8: Private-Key Information Syntax Specification](https://www.rfc-editor.org/rfc/rfc5208), `PrivateKeyInfo` structure.
- [RFC 5958 — Asymmetric Key Packages](https://www.rfc-editor.org/rfc/rfc5958), `OneAsymmetricKey` and updated private key package format.
- [RFC 8017 — PKCS #1: RSA Cryptography Specifications](https://www.rfc-editor.org/rfc/rfc8017), RSA public/private key structures and RSA algorithms.
- [RFC 5480 — Elliptic Curve Cryptography Subject Public Key Information](https://www.rfc-editor.org/rfc/rfc5480), EC SPKI and curve identifiers.
- [RFC 5915 — Elliptic Curve Private Key Structure](https://www.rfc-editor.org/rfc/rfc5915), SEC1 EC private key encoding.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515), JWS compact serialization and signature representation.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517), JWK/JWKS and key metadata.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518), `Base64urlUInt`, RSA/EC JWK, and ECDSA JOSE signature format.
- [RFC 7638 — JSON Web Key (JWK) Thumbprint](https://www.rfc-editor.org/rfc/rfc7638), canonical JWK thumbprint.
- [RFC 8037 — CFRG Elliptic Curve Diffie-Hellman and Signatures in JOSE](https://www.rfc-editor.org/rfc/rfc8037), OKP, EdDSA, and X25519 in JOSE.
- [RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280), X.509 certificates and certificate path validation.
- [OpenSSL Documentation](https://docs.openssl.org/), tools for parsing, checking, and converting key formats.
