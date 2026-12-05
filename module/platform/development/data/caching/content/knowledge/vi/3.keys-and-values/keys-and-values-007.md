# Lựa chọn khóa trực tiếp hoặc khóa băm và xử lý nguy cơ va chạm

> **Chương:** Khóa và giá trị  
> **Module:** DATA_CACHING  
> **Trọng tâm:** Thiết kế định danh cache chính xác, ổn định và có thể vận hành an toàn trong Caffeine, Redis và Spring Cache.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích sự khác nhau giữa **khóa trực tiếp** (direct/composite key) và **khóa băm** (hashed/digest key), bao gồm ưu điểm và chi phí vận hành của mỗi cách.
2. Xác định đầy đủ những đầu vào quyết định một giá trị cache: tenant, locale, bộ lọc, quyền truy cập, phiên bản dữ liệu và thuật toán.
3. Chuẩn hóa đầu vào trước khi tạo khóa băm để các request tương đương sinh cùng khóa, còn các request khác nghĩa không vô tình dùng chung khóa.
4. Phân biệt **va chạm khóa do thiết kế** với **va chạm hàm băm**, ước lượng rủi ro và chọn cách xử lý theo mức độ đúng đắn.
5. Thiết kế quy ước tạo và xóa khóa nhất quán giữa các instance, có thể kiểm chứng trong Caffeine, Redis và Spring Cache.

Cache nhằm giảm độ trễ, tải nguồn dữ liệu và chi phí tính toán, nhưng một cache hit chỉ có giá trị khi entry tìm được **thực sự thuộc cùng kết quả nghiệp vụ**. Tối ưu kích thước key bằng hash mà bỏ qua danh tính dữ liệu có thể khiến ứng dụng trả sai kết quả, thậm chí trả dữ liệu của tenant khác.

## 1. Cache key là danh tính của kết quả được lưu

Xét một API:

```http
GET /api/products/p-17?locale=vi-VN
X-Tenant-Id: tenant-42
```

Ứng dụng trả thông tin sản phẩm theo tenant và ngôn ngữ. Hai request có cùng `productId` nhưng tenant khác nhau có thể trả hai bản ghi khác nhau; hai request cùng tenant nhưng locale khác nhau có thể khác tên hiển thị.

Vì vậy, một key chỉ gồm `productId` là **thiếu thông tin**. Một mẫu key đầy đủ hơn:

```text
product:v2:tenant-42:p-17:vi-VN
```

Trong đó:

- `product` là namespace của nhóm dữ liệu.
- `v2` là phiên bản **định dạng/ý nghĩa cache key**, không nhất thiết là version của dữ liệu.
- `tenant-42` tách phạm vi dữ liệu.
- `p-17` là mã sản phẩm.
- `vi-VN` là ngôn ngữ ảnh hưởng đến giá trị.

**Bất biến thiết kế quan trọng:**

> Nếu hai lời gọi sử dụng cùng một cache key, chúng phải có cùng kết quả hợp lệ trong điều kiện dữ liệu và phiên bản áp dụng, đồng thời không vượt qua ranh giới phân quyền.

Điều ngược lại cũng hữu ích: các lời gọi tương đương về nghiệp vụ nên tạo cùng key để tăng cache hit. Tuy nhiên, tính an toàn của việc **không ghép nhầm** quan trọng hơn tối ưu hit rate.

Key không thay thế kiểm tra authorization. Người dùng phải được kiểm tra quyền phù hợp trước khi nhận dữ liệu, kể cả khi nó đã nằm trong cache.

## 2. Hai cách biểu diễn: khóa trực tiếp và khóa băm

### Khóa trực tiếp

Ghép các thành phần định danh đã được mã hóa/chuẩn hóa thành một key có thể đọc và tái tạo:

```text
product:v2:tenant-42:p-17:vi-VN
catalog:v3:tenant-42:category-root:vi-VN
policy:v1:region-3:customer-gold
```

Với cache trong JVM như Caffeine, “trực tiếp” cũng có thể là một đối tượng có ngữ nghĩa `equals()` và `hashCode()` đúng, không nhất thiết là chuỗi.

### Khóa băm

Trước tiên tạo một **biểu diễn chuẩn của toàn bộ đầu vào** (canonical representation), sau đó băm biểu diễn này bằng SHA-256 hoặc dùng HMAC khi cần che thông tin đầu vào:

```text
Đầu vào logic
  -> Chuẩn hóa có quy tắc
  -> Mã hóa không nhập nhằng
  -> SHA-256 / HMAC-SHA256
  -> search:v4:hmac-k1:<digest-hex>
```

Ví dụ một báo cáo tìm kiếm phụ thuộc tenant, bộ lọc, thứ tự, trang và phiên bản mô hình. Nếu đầu vào quá dài để dùng trực tiếp làm key dễ quản lý, digest giúp tạo key có độ dài cố định.

**Điểm then chốt:** hash chỉ biến đổi *cách biểu diễn danh tính*. Nó không tự phát hiện các tham số bạn đã quên, không tự cập nhật dữ liệu và không làm giảm số lượng tổ hợp key khác nhau.

## 3. So sánh thực tế

| Tiêu chí | Khóa trực tiếp | Khóa băm |
| --- | --- | --- |
| Cách tạo | Ghép/mã hóa từng trường nhận diện | Chuẩn hóa và mã hóa toàn bộ đầu vào rồi tính digest |
| Khả năng đọc khi debug | Dễ xem tenant, entity ID, locale khi các trường không nhạy cảm | Khó nhìn ra input từ digest; cần trace hoặc thông tin ánh xạ có kiểm soát |
| Kích thước | Tăng theo số trường, độ dài bộ lọc | Gần như cố định theo độ dài digest và prefix |
| Độ đúng danh tính | Có thể chính xác nếu mã hóa không nhập nhằng và đủ trường | Phụ thuộc cùng điều kiện đó **và** xác suất va chạm digest |
| Dữ liệu nhạy cảm | Không nên lộ trực tiếp trong Redis key, log, metric | HMAC bí mật giúp giảm rủi ro đoán đầu vào; SHA đơn thuần không che đầu vào yếu |
| Invalidation theo đối tượng | Dễ tái tạo key khi biết các trường; vẫn khó nếu một thay đổi ảnh hưởng nhiều biến thể | Cần tái tạo đúng canonical input hoặc lập chỉ mục phụ thuộc/đổi version |
| Thay đổi định dạng | Cần quản lý prefix/version để tránh đụng namespace cũ | Cần quản lý cả version của canonicalization và thuật toán |
| Rủi ro riêng | Trùng tên do thiếu field, dấu phân cách, encode không chuẩn | Các rủi ro bên trái + va chạm hash, lệch canonicalization giữa instance |
| Phù hợp với | Key ngắn, trường định danh rõ, invalidation theo ID | Bộ lọc phức tạp, đầu vào dài, dữ liệu cần tránh lộ trong tên key |

Không có một mức độ dài key nào tự động buộc dùng hash. Cần đo kích thước key, số entry, lượng dữ liệu và chi phí quan sát. Với Redis, key dài có thêm chi phí bộ nhớ, truyền tải và thao tác; với Caffeine, key object còn có chi phí heap và vòng đời tham chiếu.

## 4. Đặt câu hỏi trước khi chọn phương pháp

Đầu tiên, hãy trả lời **“cái gì làm thay đổi kết quả?”**, rồi mới chọn biểu diễn:

| Tình huống | Thành phần thường quyết định kết quả | Điều cần kiểm tra |
| --- | --- | --- |
| Đọc sản phẩm | Tenant, product ID, locale, projection/version | Sản phẩm ẩn/hiện; quyền xem; dữ liệu người dùng |
| Danh sách có bộ lọc | Tenant, tập filter, sort, page/size, snapshot | Thứ tự filter có ý nghĩa không? Default filter được xử lý thế nào? |
| Giá vận chuyển | Vùng, trọng lượng, đơn vị đo, hạng khách, rulesVersion | Có dùng giá hiện tại hoặc feature flag mà chưa đưa vào key không? |
| Bản render tài liệu | Document revision, templateVersion, locale, định dạng | Font, asset ngoài, timezone hoặc engine version có làm đổi output không? |
| Kết quả tính toán | Toàn bộ input có nghĩa, algorithmVersion, datasetVersion | Có phụ thuộc ngầm vào thời gian hiện tại, randomness hoặc trạng thái nguồn không? |

Một key được thiết kế tốt phải vừa **đủ chi tiết** để tránh trả nhầm kết quả, vừa **không chi tiết thừa** đến mức mọi request thành key riêng.

Ví dụ, nếu thứ tự của bộ lọc `color=red&size=M` không ảnh hưởng kết quả, hai cách sắp xếp tham số nên tạo cùng key. Nhưng nếu `sort=price,asc` và `sort=price,desc` cho ra danh sách khác nhau, phải tạo hai key riêng.

Đối với dữ liệu có yêu cầu độ mới rất nghiêm ngặt, thiết kế key chưa đủ: phải xác định TTL, invalidation, version hoặc cơ chế đọc lại nguồn có thẩm quyền. Đây là một phần của tính đúng đắn tổng thể.

## 5. Vì sao ghép chuỗi trực tiếp có thể nguy hiểm?

Hãy xét cách tạo key sai:

```java
String key = tenantId + productId;
```

Hai cặp đầu vào khác nhau có thể tạo cùng chuỗi:

```text
tenant="ab", productId="c"  -> "abc"
tenant="a",  productId="bc" -> "abc"
```

Thêm dấu phân cách chưa đủ nếu trường có thể chứa chính dấu đó:

```text
join("|", ["a|b", "c"]) -> "a|b|c"
join("|", ["a", "b|c"]) -> "a|b|c"
```

Đây là **va chạm do mã hóa danh tính**, chưa liên quan đến hàm băm. Băm hai chuỗi `"a|b|c"` giống nhau vẫn tạo cùng digest và **không thể sửa lỗi thiết kế ban đầu**.

Có ba hướng giải quyết thông dụng:

1. **Giới hạn bảng chữ cái:** với ID do hệ thống quản lý, có thể quy định mỗi segment chỉ chứa `[A-Za-z0-9_-]` và từ chối dữ liệu vi phạm.
2. **Escape/encode có quy tắc:** encode từng segment sao cho dấu phân cách không bị nhầm với dữ liệu, đảm bảo encode/decode nhất quán.
3. **Mã hóa có độ dài và kiểu rõ ràng:** ghi độ dài từng field, định dạng số, thông tin kiểu và phân biệt giá trị `null` với chuỗi rỗng.

Với key đa trường/phức tạp dùng để hash, mã hóa độ dài rõ ràng hoặc định dạng canonical có đặc tả chặt chẽ thường dễ kiểm chứng hơn nối chuỗi thủ công.

## 6. Chuẩn hóa đầu vào trước khi băm

Hai request có thể tương đương về mặt nghiệp vụ nhưng khác biểu diễn:

```text
Request A: tags=["redis","java"], page=1
Request B: tags=["java","redis"], page=1
```

Nếu `tags` là **tập bộ lọc**, thứ tự có thể không quan trọng; hai request này nên có chung key. Nếu `tags` biểu diễn một **chuỗi ưu tiên có thứ tự**, việc sắp xếp lại sẽ làm sai kết quả. Không được tự động sort mọi danh sách.

### Những quyết định canonicalization cần đặc tả

| Dạng đầu vào | Quy tắc cần xác định | Rủi ro khi không thống nhất |
| --- | --- | --- |
| Map/JSON object | Thứ tự field, encode Unicode, kiểu dữ liệu | Hai serializer tạo bytes khác cho cùng nội dung |
| List/tập hợp | Giữ thứ tự hay sort, có bỏ trùng không | Sai nghĩa hoặc giảm hit rate |
| Chuỗi | Có trim, phân biệt hoa/thường, chuẩn Unicode không | Vô tình gộp hai mã phân biệt nhau |
| Số | Số nguyên/thập phân, scale, dấu âm, đơn vị | `1`, `1.0` và `1.00` có thể khác dạng |
| Thời gian | Instant UTC hay giờ địa phương, timezone, độ chính xác | Cùng thời điểm bị mã hóa khác hoặc khác thời điểm bị gộp |
| Giá trị tùy chọn | Thiếu field, `null`, chuỗi rỗng, giá trị mặc định | Lỡ gộp request khác nghĩa |
| Version | Phiên bản thuật toán, ruleset, schema cache | Phiên bản khác nhau dùng nhầm kết quả |

Quy tắc chuẩn hóa phải phản ánh **ngữ nghĩa của API**, không phải chỉ để “tăng hit rate”. Khi thay quy tắc hoặc thêm đầu vào ảnh hưởng kết quả, cần đổi version của key namespace/canonical format để tránh dùng chung entry với phiên bản cũ.

### Pipeline tạo key đề xuất

```mermaid
flowchart TD
    A["Tập đầu vào của kết quả"] --> B["Xác định field ảnh hưởng kết quả và quyền truy cập"]
    B --> C["Chuẩn hóa theo ngữ nghĩa đã định"]
    C --> D["Mã hóa có type / length rõ ràng"]
    D --> E{"Trực tiếp hay hash?"}
    E -- "Trực tiếp" --> F["Prefix + version + các segment an toàn"]
    E -- "Hash" --> G["SHA-256 hoặc HMAC-SHA256"]
    G --> H["Prefix + version + digest"]
    F --> I["Tra cứu / ghi cache"]
    H --> I
```

Bước mã hóa cần có test so sánh để bảo đảm: đầu vào tương đương → byte giống nhau; đầu vào khác nghĩa → byte khác nhau. Không dùng `Object.toString()`, `Map.toString()` hay serialization phụ thuộc thứ tự không được bảo đảm làm định danh cho Redis đa instance.

## 7. Ví dụ Java 17: khóa trực tiếp và khóa HMAC

Đoạn code sau minh họa cùng một nguyên tắc với hai đầu vào khác nhau:

- Key sản phẩm có các segment ngắn, an toàn → dùng trực tiếp.
- Key tìm kiếm gồm nhiều trường, trong đó có truy vấn người dùng → dùng HMAC-SHA256 với mã hóa có độ dài rõ ràng.

Các ví dụ giả định dữ liệu nhập đã qua validation nghiệp vụ; danh sách tag được định nghĩa là **tập không có thứ tự và không phân biệt các bản ghi trùng nhau**.

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.HexFormat;
import java.util.TreeSet;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

public final class CacheKeys {
    private CacheKeys() {}

    public record ProductId(String tenantId, String productId, String locale) {}

    public record SearchRequest(
        String tenantId,
        String query,
        java.util.List<String> tags,
        int page,
        String sort,
        String indexVersion
    ) {}

    // Chỉ dùng trực tiếp khi mỗi segment đúng tập ký tự đã quy định.
    private static String safeSegment(String value) {
        if (value == null || !value.matches("[A-Za-z0-9_-]+")) {
            throw new IllegalArgumentException("Invalid key segment");
        }
        return value;
    }

    public static String directProductKey(ProductId id) {
        return "product:v2:"
            + safeSegment(id.tenantId()) + ":"
            + safeSegment(id.productId()) + ":"
            + safeSegment(id.locale());
    }

    // Length-prefix giúp phân biệt ("ab", "c") với ("a", "bc").
    private static void writeString(DataOutputStream out, String value)
        throws IOException {
        if (value == null) {
            out.writeInt(-1); // null khác chuỗi rỗng (độ dài 0)
            return;
        }
        byte[] data = value.getBytes(StandardCharsets.UTF_8);
        out.writeInt(data.length);
        out.write(data);
    }

    public static byte[] canonicalSearchBytes(SearchRequest request) {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(buffer)) {
            writeString(out, "search-canonical-v1");
            writeString(out, request.tenantId());
            writeString(out, request.query());

            // Chỉ đúng vì API quy định tags là một tập.
            TreeSet<String> canonicalTags = new TreeSet<>(request.tags());
            out.writeInt(canonicalTags.size());
            for (String tag : canonicalTags) {
                writeString(out, tag);
            }

            out.writeInt(request.page());
            writeString(out, request.sort());
            writeString(out, request.indexVersion());
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
        return buffer.toByteArray();
    }

    public static String hashedSearchKey(
        SearchRequest request,
        SecretKey hmacKey
    ) throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(hmacKey);
        byte[] digest = mac.doFinal(canonicalSearchBytes(request));
        return "search:v4:hmac-k1:" + HexFormat.of().formatHex(digest);
    }
}
```

**Điều cần hiểu khi áp dụng:**

- `SearchRequest` cần có đầy đủ các dependency quyết định kết quả. Nếu kết quả còn khác theo locale, quyền hoặc phiên bản thuật toán, phải bổ sung tương ứng.
- `TreeSet` chỉ phù hợp khi tags thật sự là một tập và không chứa giá trị null; nếu tags có thứ tự hoặc số lần lặp có nghĩa, phải giữ nguyên trình tự và multiplicity.
- Key HMAC dùng cùng secret và cùng canonicalization ở mọi instance; secret lấy từ hệ thống quản lý bí mật, **không hardcode trong source**.
- `hmac-k1` là ID phiên bản secret. Khi thay secret, đổi ID/namespace đồng thời và để entry cũ hết hạn hoặc chủ động loại bỏ. Không đưa giá trị secret vào tên key.
- Ví dụ dùng digest 256 bit đầy đủ. Có thể rút ngắn digest theo phân tích rủi ro nhưng phải định lượng xác suất va chạm.
- Đoạn code chỉ xây dựng key. Authorization, TTL, invalidation và serialization kết quả vẫn là trách nhiệm của ứng dụng/cache provider.

Nếu không có nhu cầu bảo vệ danh tính input trước việc bị suy đoán, SHA-256 trên canonical bytes là một lựa chọn về **độ ổn định của key**. Với đầu vào có số khả năng nhỏ như email, số điện thoại hoặc mã khách hàng có thể đoán, SHA-256 đơn thuần **không** phải biện pháp ẩn danh: người có dữ liệu digest có thể thử các giá trị dự đoán. HMAC với khóa bí mật làm việc suy đoán offline khó hơn khi khóa được bảo vệ, nhưng không thay thế kiểm soát truy cập, mã hóa dữ liệu nhạy cảm hay chính sách ghi log.

## 8. Phân biệt ba loại “va chạm”

### 8.1. Va chạm ngữ nghĩa do thiếu thành phần key

```text
tenant-A / product-123 -> cache key "product-123"
tenant-B / product-123 -> cache key "product-123"
```

Hai kết quả khác nhau dùng chung key vì **thiếu tenant**. Dùng SHA-256 trên `"product-123"` vẫn chỉ cho một digest. Khắc phục bằng cách đưa đầy đủ đầu vào vào danh tính key và giữ kiểm tra quyền truy cập.

### 8.2. Va chạm mã hóa

Hai bộ trường khác nhau cùng biến thành một chuỗi/byte trước khi băm:

```text
("ab", "c") -> "abc"
("a", "bc") -> "abc"
```

Khắc phục bằng canonical encoding phân biệt field và độ dài, không phải thay hàm băm.

### 8.3. Va chạm thực sự của hàm băm

Hai chuỗi canonical bytes **khác nhau** sinh cùng digest:

```text
canonical(A) != canonical(B)
hash(canonical(A)) == hash(canonical(B))
```

Bởi vì không gian input có thể rất lớn còn digest có số bit hữu hạn, loại va chạm này về lý thuyết luôn có thể tồn tại. Chọn thuật toán có phân bố tốt, độ dài digest đủ lớn và biện pháp xác minh tương ứng hậu quả nghiệp vụ.

**Phân biệt trong Caffeine/Java:** hai đối tượng key có cùng `hashCode()` **chưa chắc** bị xem là cùng key. Các cấu trúc map dùng thêm so sánh `equals()` thích hợp để phân biệt; va chạm hashCode thường ảnh hưởng hiệu năng. Nhưng nếu ứng dụng tự biến `hashCode()` thành **toàn bộ cache key**, hai đối tượng khác nhau có thể dùng chung entry và trả sai kết quả. Không dùng `String.hashCode()` hoặc `Objects.hash(...)` làm khóa duy nhất ở Redis.

## 9. Định lượng xác suất va chạm digest

Với giả định digest gồm `b` bit phân bố gần đều và có `n` giá trị input khác nhau, xác suất có **ít nhất một cặp** va chạm xấp xỉ theo bài toán ngày sinh:

\[
P(\text{ít nhất một va chạm})
\approx 1 - \exp\left(-\frac{n(n-1)}{2^{b+1}}\right)
\]

Khi xác suất rất nhỏ:

\[
P \approx \frac{n(n-1)}{2^{b+1}}
\]

Ví dụ minh họa:

| Số input khác nhau `n` | Digest 64 bit | Digest 128 bit |
| ---: | ---: | ---: |
| 1 triệu | Khoảng 2,7 × 10⁻⁸ | Khoảng 1,5 × 10⁻²⁷ |
| 1 tỷ | Khoảng 2,7% | Khoảng 1,5 × 10⁻²¹ |

Những xác suất này tính cho **bất kỳ cặp nào trong cả tập**, không phải xác suất mỗi lần lookup có lỗi. Chúng chỉ là ước lượng toán học cho digest đều và input độc lập, chưa bao gồm lỗi thiết kế key, lỗi triển khai hoặc tác nhân cố ý tạo va chạm.

**Bài học:** cắt digest xuống 32 hoặc 64 bit chỉ để giảm vài chục byte trên key có thể tạo rủi ro không phù hợp khi số lượng khóa lớn. Digest đầy đủ SHA-256/HMAC-SHA256 thường dễ vận hành hơn một giao thức xử lý va chạm phức tạp, nhất là với dữ liệu đa tenant.

Không coi 128 hay 256 bit là lời cam kết tuyệt đối “không bao giờ va chạm”. Với hệ thống có hậu quả trả nhầm dữ liệu đặc biệt lớn, cần kiểm tra danh tính đầy đủ hoặc thiết kế không dựa hoàn toàn vào xác suất.

## 10. Xử lý va chạm và kiểm tra tính đúng đắn

Lựa chọn xử lý phụ thuộc yêu cầu nghiệp vụ và phạm vi rủi ro:

1. **Loại bỏ va chạm ngữ nghĩa:** kiểm kê toàn bộ field làm thay đổi kết quả; tenant, locale, permission scope và version phải được xét đầy đủ.
2. **Loại bỏ va chạm do serialization:** dùng biểu diễn canonical có kiểu/độ dài rõ ràng, test tính ổn định giữa instance và giữa phiên bản.
3. **Giảm tối đa va chạm digest:** dùng hàm băm mật mã hiện đại với độ dài đủ lớn; tránh digest ngắn và các hash không được thiết kế cho chống va chạm.
4. **Xác minh danh tính nếu hậu quả nghiêm trọng:** khi đọc một entry đã được tìm qua digest, so khớp thêm định danh input chuẩn đầy đủ được lưu có bảo vệ hoặc cơ chế nhận diện độc lập được thiết kế cẩn thận.
5. **Xử lý trường hợp không khớp như cache miss:** không trả giá trị; ghi metric/cảnh báo có kiểm soát; đọc/tính lại từ nguồn có thẩm quyền. Không ghi đè mù quáng rồi tiếp tục trả sai khi hai input tranh cùng một digest.

Nếu **bắt buộc** phân biệt được mọi input khác nhau và bảo đảm tuyệt đối bằng cấu trúc dữ liệu, có thể sử dụng key trực tiếp với encoding không nhập nhằng, hoặc thiết kế một *bucket* theo digest rồi lưu và so sánh **định danh canonical đầy đủ** trong từng phần tử. Bucket yêu cầu đồng bộ cập nhật, giới hạn kích thước và kiểm soát nội dung nhạy cảm; không phải lựa chọn cần thiết cho mọi cache.

Ví dụ envelope kiểm tra danh tính ở mức khái niệm:

```text
cache key: search:v4:hmac-k1:<digest>
cache value:
  canonicalIdentity: <biểu diễn danh tính được bảo vệ>
  payload: <kết quả>

onRead(request):
  requestedIdentity = canonicalize(request)
  entry = cache.get(hash(requestedIdentity))
  if entry == null:
      return loadAndCache(request)
  if not identityEqual(entry.canonicalIdentity, requestedIdentity):
      recordCollisionWithoutSensitiveInput()
      return loadWithoutUsingThisEntry(request)
  return entry.payload
```

So sánh lại chính **digest đã dùng tạo key** với digest lưu trong value không phát hiện va chạm, vì hai input đang va chạm có cùng digest. Nếu lưu định danh đầy đủ chứa dữ liệu nhạy cảm, phải bảo vệ cache value và quyền truy cập tương ứng. Khi phát hiện không khớp, phải có chính sách an toàn, ví dụ trả kết quả từ nguồn và không cache vào ô bị va chạm cho đến khi cơ chế phân giải thích hợp được áp dụng.

## 11. Invalidation: khóa trực tiếp thường dễ nhắm đích hơn

Với dữ liệu theo ID, nếu biết đầy đủ phần tạo key:

```text
product:v2:tenant-42:p-17:vi-VN
```

Khi cập nhật bản dịch tiếng Việt của sản phẩm, ứng dụng có thể tính lại key và vô hiệu hóa đúng entry. Tuy nhiên, nếu còn nhiều biến thể như locale, filter hoặc quyền, cần biết **toàn bộ key bị ảnh hưởng**.

Với khóa băm cho một truy vấn phức tạp:

```text
search:v4:hmac-k1:18e0...d5b2
```

Chỉ biết `productId=p-17` đã thay đổi không đủ để suy ra tất cả các key truy vấn tìm kiếm có chứa sản phẩm đó. Các cách tiếp cận có thể là:

- Cache kết quả truy vấn trong TTL đáp ứng yêu cầu độ mới.
- Dùng version/snapshot của tập dữ liệu trong input key, để sau khi cập nhật, các request mới chọn version khác.
- Theo dõi quan hệ phụ thuộc giữa dữ liệu và những key cache phát sinh, nếu chi phí duy trì chỉ mục chấp nhận được.
- Chủ động invalidate nhóm cache có phạm vi nhỏ khi phát hành dữ liệu mới, có chiến lược tránh xóa ồ ạt và stampede.

Không mặc định gọi `KEYS search:*` để tìm và xóa trong Redis production. Việc quét key trên không gian lớn có chi phí vận hành; ngay cả `SCAN` là thao tác cần được thiết kế và điều tiết tải, không thay thế một chính sách invalidation chính xác. Nếu cần xóa theo nhóm, hãy thiết kế namespace/version hoặc chỉ mục phục vụ mục đích đó từ đầu.

Cũng cần xử lý **race**: request A cache miss và bắt đầu đọc nguồn cũ; request B cập nhật nguồn và invalidate; A hoàn tất muộn và ghi giá trị cũ lại. Version hóa, kiểm tra thế hệ dữ liệu hoặc phối hợp việc nạp giá trị có thể cần thiết tùy mức độ đúng đắn.

## 12. Áp dụng với Caffeine, Redis và Spring Cache

### Caffeine: key object có ngữ nghĩa bằng nhau

Trong cache trong JVM, nên dùng kiểu bất biến biểu diễn đầy đủ danh tính:

```java
record ProductCacheKey(String tenantId, String productId, String locale) {}

// Ví dụ:
var cache = com.github.benmanes.caffeine.cache.Caffeine.newBuilder()
    .maximumSize(10_000)
    .build(); // kiểu generic được suy từ ngữ cảnh sử dụng

var key = new ProductCacheKey("tenant-42", "p-17", "vi-VN");
```

`record` sinh `equals()`/`hashCode()` theo các thành phần, giúp so sánh key đúng ngữ nghĩa. Khi tự viết class key, không dùng object có field thay đổi sau khi đưa vào cache; key bị mutate có thể làm lookup/eviction khó dự đoán. Đoạn code chỉ minh họa key; cần khai báo kiểu cache phù hợp trong ứng dụng thực tế.

Nếu tự hash input thành một chuỗi trước khi đưa vào Caffeine, cần cân nhắc xem việc giảm độ dài key có đủ bù cho rủi ro va chạm và mất khả năng debug hay không.

### Redis: mọi instance phải tạo cùng key

Redis nhận key là chuỗi/bytes, nên quy ước key phải ổn định về cách encode, version và tham số. Các ứng dụng viết bằng ngôn ngữ khác nhau hoặc release khác nhau phải cùng thỏa đặc tả canonicalization.

Các lưu ý vận hành:

- Đặt namespace và version, ví dụ `search:v4:...`; phân biệt các nhóm dữ liệu có chính sách TTL/eviction khác nhau.
- Tránh đưa trực tiếp dữ liệu nhạy cảm vào key vì tên key có thể xuất hiện trong log, chẩn đoán, backup hoặc công cụ quản trị.
- Kích thước key và số lượng entry đều ảnh hưởng bộ nhớ. Digest ngắn hơn không giải quyết **bùng nổ cardinality** khi mọi request có input khác nhau.
- Trong Redis Cluster, cú pháp hash tag như `{tenant-42}` quyết định phần dùng để tính **hash slot**, phục vụ bố trí key; điều này **khác** với digest dùng làm danh tính kết quả và không xử lý va chạm nghiệp vụ.
- Với HMAC, phân phối cùng key bí mật cho các instance qua secret manager; thay version key rõ ràng khi rotate.

### Spring Cache: thống nhất logic đọc và invalidation

Spring Cache có thể cache theo tham số method bằng `@Cacheable`; bạn có thể dùng `KeyGenerator` khi cần một chiến lược canonicalization dùng chung. Ví dụ ở mức thiết kế:

```java
// canonicalSearchKeyGenerator là bean KeyGenerator do ứng dụng cung cấp.
@Cacheable(
    cacheNames = "search-results",
    keyGenerator = "canonicalSearchKeyGenerator"
)
public SearchResult search(SearchRequest request) {
    return searchRepository.execute(request);
}
```

Bean KeyGenerator phải gọi cùng chuẩn canonical hóa như ở phần trước; khi xóa entry tương ứng, logic phải tính lại **đúng key**. Đặc biệt, `@CacheEvict` với phương thức cập nhật có bộ tham số khác lời gọi đọc không tự sinh ra cùng key nếu KeyGenerator vô tình dùng toàn bộ tham số.

Với mô hình proxy thường gặp của Spring, lời gọi method trong cùng bean có thể bỏ qua cache interceptor. Vì vậy cần kiểm thử lời gọi thực tế, cấu hình CacheManager và đường đi invalidation. Spring Cache giúp tích hợp thao tác cache; nó không tự chứng minh rằng key đã bao gồm đủ quyền truy cập hay độ mới của dữ liệu.

## 13. Kiểm thử quy tắc tạo khóa

Không cần tạo ra một va chạm SHA-256 trong môi trường kiểm thử để chứng minh thiết kế đúng. Thay vào đó hãy kiểm tra các bất biến có thể kiểm soát.

| Ca kiểm thử | Kỳ vọng |
| --- | --- |
| Cùng đầu vào, chạy nhiều lần hoặc trên các instance tương thích | Cùng canonical bytes và cùng key |
| Thứ tự tag khác nhưng tag là tập hợp | Cùng key |
| Thứ tự sort khác và ảnh hưởng kết quả | Key khác |
| Khác tenant/locale/revision/version | Key khác |
| Hai cặp `("ab","c")` và `("a","bc")` | Canonical bytes khác |
| Chuỗi rỗng và `null` được API phân biệt | Canonical bytes khác |
| Dữ liệu có dấu phân cách, Unicode hoặc ký tự đặc biệt | Mã hóa ổn định, không nhầm field |
| Dữ liệu bị thay đổi sau khi tạo cache key | Key bất biến; request mới tạo danh tính phù hợp |
| Thay phiên bản quy tắc/algorithm | Không dùng entry tạo từ quy tắc cũ |
| Mismatch khi kiểm tra định danh của cached envelope | Không trả payload của entry không khớp |
| Đổi HMAC secret/secret version | Key namespace mới; không âm thầm đọc key cũ |

Kiểm tra tải còn phải đo tác dụng lên hit rate, số key duy nhất, kích thước key, memory, eviction và thời gian tạo key. Khi hàm băm tương đối đắt nhưng payload nhỏ và cache hit cực nhanh, chi phí canonicalization/HMAC có thể là phần đáng kể của mỗi lookup.

### Kiểm chứng qua trace

Từ luồng request đã ẩn thông tin nhạy cảm, có thể thử tính key cho từng request và phân tích:

- Bao nhiêu request giống nhau về nghiệp vụ tạo cùng key?
- Có request khác tenant hoặc khác permission scope nào lại ra cùng key vì thiếu field?
- Có bao nhiêu key được đọc đúng một lần trước khi hết hạn?
- Độ dài key trung bình, p95/p99 là bao nhiêu? Dung lượng nhớ từ key và value là bao nhiêu?
- Khi cập nhật dữ liệu nguồn, các key cần invalidate có được xác định đầy đủ không?

Nếu thiết kế key rất “đẹp” nhưng mỗi lượt đọc tạo một key mới, cache vẫn không giúp giảm tải nguồn như mong đợi.

## 14. Bài thực hành: thiết kế key cho tìm kiếm phân tán

Ứng dụng có endpoint:

```http
GET /search?term=cache&tags=java,redis&sort=relevance&page=0
X-Tenant-Id: tenant-42
Accept-Language: vi-VN
```

Kết quả phụ thuộc tenant, ngôn ngữ, từ khóa, tập tag, thứ tự sắp xếp, trang và phiên bản index hiện tại. Các tag được định nghĩa như một tập; thứ tự truyền không ảnh hưởng kết quả. Từ khóa được xử lý **phân biệt chữ hoa và chữ thường** theo hợp đồng API này.

**Yêu cầu:**

1. Đề xuất các thành phần bắt buộc phải có trong canonical input và giải thích vì sao.
2. Đề xuất khi nào dùng key trực tiếp, khi nào dùng key băm.
3. Chứng minh cách tránh va chạm mã hóa khi từ khóa chứa `:`, `|` hoặc ký tự Unicode.
4. Trình bày cách xử lý khi index được phát hành phiên bản mới.
5. Chọn phương án khi kết quả chỉ được giữ dưới 60 giây và API dùng Redis giữa nhiều replica.
6. Nêu cách phát hiện và ứng phó nếu metadata trong cached envelope không khớp danh tính request.

### Đáp án gợi ý

**Canonical input** gồm: namespace/schema version, tenant, locale, từ khóa nguyên theo đúng quy tắc phân biệt hoa/thường, tag sắp xếp và loại bỏ trùng, `sort`, `page`, các tham số phân trang liên quan, `indexVersion` và các tham số quyền/feature flag nếu chúng ảnh hưởng nội dung. Những tham số có giá trị mặc định phải được chuẩn hóa thống nhất trước khi tạo key.

**Key trực tiếp** có thể phù hợp nếu số trường ngắn, dễ escape, không chứa thông tin nhạy cảm và cần nhìn rõ khi debug. **Key băm** thường hợp lý hơn cho bộ lọc dài và từ khóa tự do; dùng canonical encoding không nhập nhằng và HMAC khi cần giảm nguy cơ đoán từ khóa từ key. Không dùng SHA-256 trên chuỗi ghép thiếu delimiter/length.

**Thay indexVersion** khiến request mới sinh key mới; entry của version cũ có thể được TTL hoặc eviction giải phóng. Phải đảm bảo các replica dùng đúng phiên bản index cho request mới trong giai đoạn chuyển đổi, thay vì dùng nhãn version mới trong key nhưng vẫn đọc dữ liệu nguồn cũ.

**TTL 60 giây** chỉ đáp ứng độ mới nếu chính sách nghiệp vụ cho phép và không có con đường phục vụ giá trị quá hạn khác. Redis giúp chia sẻ kết quả giữa replica; nếu nhiều request cùng miss một hot key, vẫn cần cân nhắc request coalescing, giới hạn đồng thời hoặc cơ chế phối hợp phù hợp.

**Mismatch định danh** phải được coi là cache miss và điều tra; không trả payload của entry không khớp và không ghi log giá trị truy vấn nhạy cảm. Các metric có thể ghi cacheName, key format version, loại lỗi và số lần xảy ra.

## 15. Checklist trước khi đưa key vào production

- [ ] Đã mô tả đầy đủ các field làm thay đổi output và ranh giới quyền truy cập.
- [ ] Đã phân biệt input có thứ tự với tập hợp không có thứ tự.
- [ ] Có đặc tả canonical encoding, null/default, Unicode, số và thời gian.
- [ ] Có namespace/version để thay đổi schema hoặc phiên bản thuật toán mà không trộn kết quả.
- [ ] Nếu dùng hash, đã lựa chọn thuật toán và độ dài digest theo số lượng key và hậu quả va chạm.
- [ ] Nếu có input nhạy cảm, đã cân nhắc HMAC, secret rotation và hạn chế logging/metrics.
- [ ] Đã xác định cách invalidate đủ mọi biến thể bị ảnh hưởng sau thay đổi dữ liệu.
- [ ] Đã kiểm thử key giữa nhiều instance và đường đọc/ghi/xóa với Caffeine, Redis hoặc Spring Cache.
- [ ] Đã đo hit rate, key cardinality, key memory, eviction và tải nguồn khi miss.
- [ ] Đã có cách xử lý lỗi/mismatch mà không trả nhầm dữ liệu giữa tenant hoặc người dùng.

## Kết luận

**Khóa trực tiếp** dễ đọc và dễ tái tạo khi danh tính gồm ít trường rõ ràng. **Khóa băm** giúp biểu diễn đầu vào dài và phức tạp bằng một digest có độ dài ổn định, nhưng đòi hỏi chuẩn hóa nghiêm ngặt và xem xét nguy cơ va chạm. Phần rủi ro lớn nhất trong nhiều hệ thống thường đến từ **bỏ sót thành phần định danh hoặc mã hóa nhập nhằng**, không phải chỉ từ xác suất đụng độ của SHA-256.

Thiết kế cache key đúng là điều kiện nền để TTL, eviction, invalidation, chống cache stampede và cache phân tán hoạt động hiệu quả. Sau khi chọn cách biểu diễn, phải đo cả lợi ích giảm độ trễ/tải nguồn lẫn tính đúng đắn và dung lượng trong vận hành thực tế.
