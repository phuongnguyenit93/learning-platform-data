# Fuzz input theo schema và theo context

Fuzzing là cách kiểm thử tự động bằng cách tạo nhiều đầu vào khác nhau, đưa chúng qua parser và các luồng xử lý thật, rồi quan sát lỗi, trạng thái và đầu ra. Với bảo mật input/output, fuzzing cần trả lời hai câu hỏi: dữ liệu có tuân thủ hợp đồng đầu vào không, và khi dữ liệu được dùng trong một ngữ cảnh cụ thể thì ứng dụng có giữ được ranh giới an toàn không?

Fuzz theo schema tập trung vào hình dạng dữ liệu: kiểu, trường bắt buộc, giá trị biên, object lồng nhau, số phần tử, encoding và giới hạn kích thước. Fuzz theo context tập trung vào nơi dữ liệu được diễn giải hoặc xuất ra: HTML text, thuộc tính HTML, JavaScript, URL, JSON, SQL, shell, đường dẫn file hoặc log. Cùng một chuỗi có thể vô hại trong một ngữ cảnh nhưng nguy hiểm trong ngữ cảnh khác. Vì vậy, chỉ kiểm tra JSON parse được hoặc schema hợp lệ là chưa đủ.

Một chiến lược tốt kết hợp dữ liệu hợp lệ được sinh từ schema, biến thể cố ý sai, corpus của lỗi đã từng gặp và các giá trị được thiết kế cho từng sink. Mỗi ca fuzz cần có oracle rõ ràng: điều gì được chấp nhận, điều gì phải bị từ chối, và điều gì tuyệt đối không được xảy ra dù đầu vào hợp lệ hay không hợp lệ.

## 1. Phân biệt fuzz theo schema và fuzz theo context

Hai hướng fuzzing kiểm tra những lớp bảo vệ khác nhau:

| Hướng kiểm thử | Trọng tâm | Ví dụ câu hỏi |
|---|---|---|
| Schema-aware fuzzing | Cấu trúc, kiểu, miền giá trị và giới hạn của request/message | Thiếu trường bắt buộc có bị từ chối? Số vượt `maximum` có lọt vào nghiệp vụ? |
| Parser/protocol fuzzing | Byte, encoding, cú pháp và hành vi parser | UTF-8 sai, JSON hỏng, khóa trùng hoặc cấu trúc quá sâu có làm parser lỗi an toàn? |
| Context-aware fuzzing | Cách dữ liệu được đưa vào và diễn giải ở sink | Chuỗi chứa dấu nháy có thoát khỏi thuộc tính HTML hoặc JavaScript không? |
| Semantic fuzzing | Quy tắc nghiệp vụ và quan hệ giữa các trường | ID đúng định dạng nhưng thuộc tenant khác có bị chặn? |
| Differential fuzzing | Sự khác biệt giữa các parser, serializer hoặc tầng trung gian | Gateway và ứng dụng có diễn giải cùng byte theo cùng một cách không? |

Fuzz theo schema không chỉ tạo dữ liệu sai. Cần tạo cả dữ liệu hợp lệ để kiểm tra ứng dụng có xử lý đúng các trường hợp bình thường và biên hay không. Nếu chỉ tạo payload sai và mong đợi mọi thứ bị từ chối, ta có thể bỏ sót lỗi xảy ra khi dữ liệu hợp lệ đi vào nghiệp vụ hoặc được hiển thị.

Fuzz theo context phải biết dữ liệu sẽ đi đâu. Một chuỗi được render trong HTML text cần được kiểm tra theo quy tắc HTML text; cùng chuỗi đó được đặt vào thuộc tính, script block hoặc URL lại cần oracle khác. Không dùng một bộ ký tự “độc hại” chung để kết luận mọi sink đều an toàn.

## 2. Xác định ranh giới và oracle trước khi fuzz

Trước khi viết generator, lập bản đồ đường đi của dữ liệu:

1. **Nguồn:** request HTTP, message queue, webhook, file import, biến môi trường, cấu hình hoặc dữ liệu từ dịch vụ khác.
2. **Parse và schema:** bộ giải mã, JSON/XML parser, DTO binding, schema validator và các giới hạn byte/token.
3. **Biến đổi:** canonicalization, chuyển kiểu, chuẩn hóa, nối chuỗi, mapping và áp dụng quy tắc nghiệp vụ.
4. **Sink:** HTML template, DOM API, JavaScript, URL, JSON response, SQL, shell, filesystem, log hoặc API downstream.
5. **Tác dụng phụ:** ghi database, gửi message, tạo file, gọi dịch vụ ngoài, thay đổi quyền hoặc cập nhật trạng thái.

Với mỗi ranh giới, xác định oracle có thể quan sát và kiểm chứng. Ví dụ:

- Đầu vào sai schema phải trả lỗi có kiểm soát và không tạo bản ghi, event hay tác dụng phụ.
- Đầu vào hợp lệ phải giữ đúng ý nghĩa sau parse và mapping; không bị mất trường hoặc đổi kiểu ngoài hợp đồng.
- Dữ liệu hiển thị trong HTML phải xuất hiện dưới dạng text/attribute đã encode; marker fuzz không được tạo node hoặc handler ngoài dự kiến.
- Giá trị dùng trong SQL phải đi qua parameter binding; thay đổi dữ liệu đầu vào không được làm thay đổi cấu trúc câu lệnh.
- Giá trị đưa vào shell phải được truyền như đối số riêng qua API tiến trình, không làm phát sinh một command mới.
- Đường dẫn file sau canonicalization phải nằm trong thư mục gốc được phép; không đọc hoặc ghi ngoài vùng đó.
- Log không được chứa bí mật, không bị giả mạo ranh giới dòng và không làm hỏng hệ thống thu thập log.
- Parser và ứng dụng phải kết thúc trong giới hạn thời gian/bộ nhớ đã đặt, kể cả với dữ liệu bất thường.

Oracle không nên chỉ dựa vào HTTP status. Một request có thể trả 400 nhưng vẫn phát event trước khi lỗi xảy ra; hoặc trả 200 nhưng đã bỏ qua một trường hợp lệ. Kiểm tra cả response, trạng thái lưu trữ, message phát ra, log và thời gian xử lý trong môi trường test.

## 3. Sinh dữ liệu từ schema

Với JSON API hoặc message, dùng schema làm nguồn tạo dữ liệu. Generator cần hiểu các ràng buộc như:

- `type`, `required`, `enum`, `const` và các nhánh `oneOf`/`anyOf`/`allOf`.
- `minimum`, `maximum`, `exclusiveMinimum`, `exclusiveMaximum`, `multipleOf`.
- `minLength`, `maxLength`, `pattern`, `format`.
- `minItems`, `maxItems`, `uniqueItems`, giới hạn số thuộc tính và object lồng nhau.
- Quy tắc cho thuộc tính không được khai báo và quan hệ giữa các trường.

Với mỗi ràng buộc, sinh ít nhất ba nhóm: giá trị hợp lệ điển hình, giá trị hợp lệ sát biên và giá trị không hợp lệ sát biên. Ví dụ với `amount` là integer từ 1 đến 1000:

| Nhóm | Giá trị minh họa | Kỳ vọng |
|---|---:|---|
| Hợp lệ điển hình | `25` | Được schema chấp nhận; nghiệp vụ tiếp tục kiểm tra |
| Cận dưới hợp lệ | `1` | Được schema chấp nhận |
| Cận trên hợp lệ | `1000` | Được schema chấp nhận |
| Dưới cận | `0` | Bị từ chối |
| Trên cận | `1001` | Bị từ chối |
| Sai kiểu | `"25"`, `25.5`, `true`, `null` | Bị từ chối nếu hợp đồng chỉ cho integer |
| Biểu diễn bất thường | số rất dài, số mũ, dấu âm, số có leading zero không hợp lệ theo JSON | Parser/schema xử lý đúng quy tắc, không treo hoặc ép kiểu ngoài ý muốn |

Đối với chuỗi, kiểm tra độ dài 0, 1, đúng giới hạn, vượt một ký tự, Unicode nhiều byte, ký tự kết hợp, emoji, ký tự điều khiển và chuỗi chỉ có khoảng trắng. Với enum, thử từng giá trị cho phép, giá trị gần giống khác chữ hoa/thường, chuỗi rỗng và giá trị chưa biết. Với object, thử thiếu từng trường bắt buộc, trường `null`, trường không khai báo, khóa trùng và cấu trúc lồng sâu.

Schema thường không mô tả hết quy tắc nghiệp vụ. Ví dụ `accountId` có thể đúng pattern nhưng không tồn tại hoặc thuộc tenant khác. Bổ sung generator cho quan hệ giữa các trường: tổng tiền phải bằng tổng dòng hàng, ngày kết thúc không trước ngày bắt đầu, loại event phải tương ứng payload, ID tham chiếu phải thuộc người gọi. Dùng fixture hoặc trạng thái database có kiểm soát để oracle có thể xác định kết quả.

### Giữ lại cả dữ liệu hợp lệ và dữ liệu lỗi

Một vòng fuzz hiệu quả có thể chạy hai chế độ:

- **Valid-by-construction:** generator tạo request thỏa schema và invariant đã biết; sau đó biến đổi nhẹ nhưng vẫn giữ hợp lệ để kiểm tra các nhánh nghiệp vụ ít gặp.
- **Invalid-by-mutation:** bắt đầu từ seed hợp lệ rồi thay một thuộc tính, xóa trường, đổi kiểu, làm sai encoding, vượt giới hạn hoặc chèn trường lạ. Chỉ thay một hoặc vài đặc điểm mỗi lần giúp xác định nguyên nhân lỗi dễ hơn.

Nếu generator tạo quá nhiều dữ liệu không hợp lệ ngay từ đầu, phần lớn lượt fuzz sẽ dừng ở parser và không chạm được logic nghiệp vụ hay sink. Giữ một tỷ lệ đáng kể seed hợp lệ để đi sâu vào các đường xử lý phía sau.

## 4. Fuzz theo ngữ cảnh sử dụng dữ liệu

Context-aware fuzzing tạo giá trị phù hợp với sink và kiểm tra cách ứng dụng biểu diễn hoặc truyền giá trị đó. Một bộ test nên có ma trận nguồn → biến đổi → sink thay vì chỉ thử chuỗi tại một endpoint.

### HTML text và thuộc tính HTML

Với HTML text, oracle là nội dung đầu vào phải hiển thị như văn bản. Với thuộc tính HTML, oracle là giá trị vẫn nằm trong đúng thuộc tính, không tạo thuộc tính mới hoặc thoát ra khỏi dấu nháy. Dùng marker vô hại có các ký tự đặc biệt như:

```text
<fuzz-marker>&"'`=</fuzz-marker>
```

Kiểm tra cả thuộc tính có nháy kép, nháy đơn, URL attribute và thuộc tính do template tạo động. Trong test browser, có thể parse DOM sau render và xác nhận marker không tạo element, event handler hoặc URL scheme ngoài dự kiến. Kiểm tra output thực tế sau template engine; chỉ kiểm tra chuỗi encode trong unit test có thể bỏ sót bước decode hoặc nối chuỗi ở lớp sau.

### JavaScript và DOM sink

Nếu dữ liệu được truyền vào JavaScript, kiểm tra cách serialize/encode theo đúng ngữ cảnh script. Thử chuỗi có dấu nháy, dấu gạch chéo ngược, xuống dòng, ký tự Unicode đặc biệt và chuỗi giống dấu kết thúc `script`. Không ghép dữ liệu không tin cậy vào mã bằng string concatenation, `eval` hoặc `new Function`.

Trong DOM, kiểm tra các sink như `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write` và các API thực thi động. Nếu chỉ cần hiển thị text, oracle nên yêu cầu dùng `textContent` hoặc API tương đương. Nếu ứng dụng cho phép rich text, kiểm tra sanitizer bằng corpus HTML có cấu trúc và xác nhận chỉ các tag, attribute, URL scheme đã allowlist còn tồn tại.

### URL và redirect

Fuzz từng thành phần URL theo đúng vị trí: scheme, host, path segment, query parameter và fragment. Thử ký tự phân cách, percent encoding, double encoding, dấu chấm/đường dẫn tương đối, slash/backslash, Unicode và URL có user-info. Kiểm tra canonicalization chỉ thực hiện theo quy tắc đã định nghĩa và chính sách được áp dụng trên giá trị chuẩn.

Oracle cho redirect là đích cuối cùng phải thuộc danh sách host/scheme được phép; không chỉ kiểm tra chuỗi bắt đầu bằng một prefix dễ bị giả mạo. Oracle cho path là route hoặc tài nguyên được chọn phải nằm trong vùng cho phép. Với URL component, encode từng thành phần theo đúng API; không encode cả URL một cách mù quáng rồi kỳ vọng parser hiểu đúng.

### JSON và API downstream

Kiểm tra serializer tạo JSON hợp lệ, phân biệt rõ `null` với trường bị thiếu theo hợp đồng, không lộ trường nội bộ và không ghép chuỗi JSON thủ công. Nếu JSON được nhúng trong HTML hoặc script, phải kiểm tra cả ngữ cảnh bao ngoài: JSON serialization tự nó không bảo đảm an toàn khi nhúng vào HTML.

Fuzz thêm header, content type, charset, duplicate keys, trailing tokens và trường hợp proxy với ứng dụng diễn giải body khác nhau. Nếu có chữ ký trên raw body, kiểm tra xác minh chữ ký theo đúng byte mà giao thức quy định trước mọi bước canonicalization.

### SQL, shell và filesystem

Với SQL, oracle nên xác nhận truy vấn dùng prepared statement/parameter binding. Thay đổi đầu vào bằng dấu nháy, comment marker hoặc toán tử không được thay đổi cấu trúc câu truy vấn. Nếu đầu vào quyết định tên bảng/cột hoặc thứ tự sort, dùng enum/allowlist riêng vì placeholder thường chỉ áp dụng cho giá trị, không áp dụng cho identifier.

Với shell, ưu tiên gọi tiến trình bằng API nhận executable và danh sách argument tách biệt, không xây dựng một command string. Fuzz khoảng trắng, dấu nháy, dấu gạch ngang đầu chuỗi, ký tự điều khiển và metacharacter; xác nhận chúng chỉ được truyền như dữ liệu. Đặt `--` trước positional argument khi chương trình hỗ trợ để tránh giá trị bắt đầu bằng dấu gạch ngang bị hiểu thành option.

Với filesystem, thử `..`, slash, backslash, percent encoding, Unicode normalization, dấu chấm cuối, tên thiết bị đặc biệt và symlink trong môi trường test cô lập. Canonicalize đường dẫn theo quy tắc của hệ điều hành, xác minh kết quả vẫn nằm dưới thư mục gốc được phép và xử lý race condition khi mở file. Không chỉ kiểm tra prefix chuỗi: `/safe/root-evil` có thể bắt đầu bằng `/safe/root` nhưng không nằm trong thư mục đó.

### Log và dữ liệu nhạy cảm

Fuzz ký tự xuống dòng CR/LF, tab, ký tự điều khiển và Unicode định hướng để kiểm tra log injection hoặc giả mạo dòng. Oracle phải xác nhận mỗi event log giữ đúng cấu trúc, giá trị được encode/escape theo format log và các trường bí mật như token, mật khẩu, session ID được che hoặc loại bỏ. Đừng đưa raw payload fuzz vào log thật; dùng sink log test và giới hạn dung lượng corpus.

## 5. Kiểm tra canonicalization và mã hóa nhiều lớp

Một lỗi phổ biến xảy ra khi validator, router và sink nhìn thấy các biểu diễn khác nhau của cùng dữ liệu. Ví dụ, một lớp kiểm tra chuỗi trước khi percent-decode, lớp khác decode một lần, rồi lớp thứ ba decode tiếp. Kẻ tấn công có thể lợi dụng sự khác biệt để vượt allowlist hoặc truy cập tài nguyên ngoài dự kiến.

Fuzz các biến thể biểu diễn tương đương:

- URL percent encoding một lần và nhiều lần; ký tự viết hoa/thường trong escape sequence.
- Unicode dạng composed/decomposed và ký tự tương tự về hình thức.
- Slash và backslash, dấu chấm, khoảng trắng cuối, null byte hoặc ký tự điều khiển.
- Dạng chữ hoa/thường đối với identifier không phân biệt hoa thường.
- Chuỗi đã HTML-encode, URL-encode hoặc JSON-escape rồi được decode ở một tầng khác.

Đặt invariant rằng mỗi trường chỉ được canonicalize theo một quy tắc rõ ràng tại một ranh giới có chủ đích. Sau canonicalization, validator và sink phải dùng cùng biểu diễn chuẩn. Không decode lặp cho tới khi chuỗi “trông bình thường”; không normalize mọi trường giống nhau vì có thể làm thay đổi ID, chữ ký hoặc ý nghĩa nghiệp vụ. Với dữ liệu có chữ ký, tuân thủ đúng thứ tự xác minh và canonicalization do giao thức quy định.

Với đầu ra nhiều lớp, xác định thứ tự ngữ cảnh. Ví dụ, một URL được đặt trong thuộc tính `href` cần được tạo và validate như URL trước, sau đó encode cho thuộc tính HTML. URL encoding không thay thế HTML attribute encoding; HTML encoding cũng không xác thực scheme của URL. Fuzz các tổ hợp context lồng nhau để xác nhận mỗi lớp được xử lý đúng.

## 6. Xây dựng corpus, mutation và coverage

Corpus là tập seed được dùng lặp lại trong fuzzing. Một corpus hữu ích nên gồm:

- Ví dụ hợp lệ tối thiểu và đầy đủ cho từng schema version, loại message và nhánh discriminator.
- Giá trị biên của độ dài, số, mảng, độ sâu và tập enum.
- Payload sai từng trường một, JSON hỏng, encoding lỗi và duplicate keys.
- Chuỗi đặc trưng cho từng context/sink, gồm ký tự phân cách, escape, Unicode và marker vô hại.
- Các input từng gây bug, crash, timeout hoặc sai trạng thái; giữ nguyên để tránh hồi quy.
- Dữ liệu đại diện cho phiên bản producer cũ và biến thể tương thích đã được hỗ trợ.

Mutation có thể thay byte, chèn/xóa đoạn, đổi kiểu JSON, hoán đổi thứ tự trường, lặp khóa, làm sâu object hoặc biến đổi một trường theo context. Grammar-aware mutator giữ cấu trúc JSON/XML hợp lệ để đi sâu hơn parser; byte-level mutator tìm lỗi ở encoding và parser. Nên dùng cả hai vì mỗi cách tìm ra lớp lỗi khác nhau.

Coverage giúp đánh giá fuzz có chạm được code mới hay không. Coverage-guided fuzzer ưu tiên input làm mở rộng nhánh thực thi; schema-aware generator bổ sung đường đi hợp lệ và các nhánh nghiệp vụ. Đừng chỉ tối ưu line coverage: theo dõi branch coverage, handler được gọi, sink được chạm và trạng thái nghiệp vụ đã kiểm tra. Một bộ fuzz chạy hàng triệu lượt nhưng chỉ kích hoạt nhánh parse lỗi không chứng minh các sink đã được kiểm tra.

Đặt ngân sách cho mỗi lượt chạy: thời gian, bộ nhớ, kích thước corpus, số worker và giới hạn request. Chạy test trong môi trường cô lập với dữ liệu giả, tài khoản test và dịch vụ downstream giả lập. Không cho fuzz target gửi email, thanh toán, xóa dữ liệu hoặc gọi hệ thống production. Nếu cần kiểm tra tích hợp, dùng sandbox có khả năng reset trạng thái.

## 7. Ví dụ property-based test cho schema và context

Ví dụ dưới đây minh họa cách tổ chức test bằng Java/JUnit và một thư viện property-based như jqwik. Đây là pseudocode gần với API thực tế; tên generator và cách tích hợp JSON mapper cần điều chỉnh theo phiên bản thư viện của dự án:

```java
@Property
void validAmountIsAccepted(@ForAll("validAmounts") int amount) {
    PaymentRequest request = new PaymentRequest(amount, "VND");

    Set<ConstraintViolation<PaymentRequest>> violations =
        validator.validate(request);

    assertThat(violations).isEmpty();
}

@Provide
Arbitrary<Integer> validAmounts() {
    return Arbitraries.integers().between(1, 1_000);
}

@Property
void outOfRangeAmountIsRejected(@ForAll("invalidAmounts") int amount) {
    PaymentRequest request = new PaymentRequest(amount, "VND");

    Set<ConstraintViolation<PaymentRequest>> violations =
        validator.validate(request);

    assertThat(violations).isNotEmpty();
}

@Provide
Arbitrary<Integer> invalidAmounts() {
    return Arbitraries.integers()
        .lessOrEqual(0)
        .or(Arbitraries.integers().greaterOrEqual(1_001));
}
```

Property-based test có thể tạo hàng trăm hoặc hàng nghìn giá trị mỗi lần chạy, tìm ra trường hợp biên mà ví dụ viết tay bỏ sót. Khi test thất bại, thư viện thường có thể shrink đầu vào về trường hợp nhỏ hơn để dễ tái hiện. Đưa seed gây lỗi vào regression suite sau khi xác định nguyên nhân.

Với fuzz coverage-guided cho Java, có thể dùng Jazzer để đưa byte array vào parser/handler trong harness:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.validation.ConstraintViolation;
import jakarta.validation.Validator;
import java.io.IOException;
import java.util.Set;

public final class JsonFuzzTarget {
    public static void fuzzerTestOneInput(byte[] data) {
        if (data.length > 64 * 1024) {
            return;
        }

        try {
            PaymentRequest request = objectMapper.readValue(
                data,
                PaymentRequest.class
            );
            Set<ConstraintViolation<PaymentRequest>> violations =
                validator.validate(request);
            if (!violations.isEmpty()) {
                return;
            }

            // Chỉ gọi logic thuần, không tạo tác dụng phụ trong fuzz harness.
            paymentRequestInvariant(request);
        } catch (IOException expected) {
            // Input không hợp lệ là kết quả bình thường của fuzzing.
        }
    }
}
```

Harness phải phân biệt lỗi input dự kiến với lỗi thực sự. Không bắt `Throwable` hoặc nuốt mọi `RuntimeException`, vì làm vậy có thể che giấu bug, assertion failure hoặc lỗi tài nguyên. Trong test tích hợp, không gọi service có tác dụng phụ; nếu cần kiểm tra nghiệp vụ, dùng fake repository và ghi nhận lời gọi để xác nhận input bị từ chối trước mutation.

Với context sink, property có thể kiểm tra một invariant như “chuỗi đầu vào được render như text, không tạo element mới”. Test browser có thể tạo trang fixture, render giá trị fuzz, parse DOM và so sánh node/attribute với cấu trúc mong đợi. Đối với SQL, kiểm tra query template không đổi và giá trị được bind riêng. Đối với shell, thay executable bằng chương trình test chỉ ghi lại argument nhận được.

## 8. Giảm thiểu lỗi và xử lý kết quả fuzz

Khi fuzz phát hiện lỗi, lưu lại input tối thiểu, seed ban đầu, phiên bản code/thư viện, cấu hình, môi trường, stack trace đã loại bỏ bí mật và trạng thái trước/sau. Shrinking hoặc corpus minimization giúp bỏ phần dữ liệu không cần thiết mà vẫn tái hiện lỗi. Một báo cáo tốt chỉ ra ranh giới bị vi phạm, điều kiện tái hiện và tác động quan sát được.

Phân loại kết quả:

- **Crash hoặc exception ngoài dự kiến:** kiểm tra parser, mapper, custom deserializer và error handler; xác định có thể gây từ chối dịch vụ hoặc bỏ qua xác thực hay không.
- **Timeout hoặc tăng tài nguyên bất thường:** đo CPU, heap, allocation, số truy vấn và thời gian xử lý; kiểm tra giới hạn có được áp dụng trước bước tốn tài nguyên không.
- **Sai kết quả hoặc sai trạng thái:** xác định biến đổi, canonicalization hoặc mapping nào làm thay đổi ý nghĩa dữ liệu.
- **Vi phạm context:** xác định sink, loại encoding hoặc đường dẫn dữ liệu đã cho phép marker thoát khỏi ngữ cảnh.
- **False positive:** xác nhận oracle có phù hợp hợp đồng không; không nới lỏng validator chỉ để làm test xanh khi chưa hiểu nguyên nhân.

Không xem mọi exception là lỗ hổng. Parser từ chối JSON sai là hành vi đúng; vấn đề là exception không được xử lý, làm lộ nội bộ, gây crash toàn worker hoặc tạo tác dụng phụ trước khi từ chối. Ngược lại, không xem response 4xx là bằng chứng đủ nếu hệ thống vẫn ghi dữ liệu hoặc phát event.

Mỗi bug được xác nhận nên trở thành regression test ổn định. Chạy bộ regression khi thay parser, serializer, framework, template engine, sanitizer, reverse proxy hoặc thư viện URL. Những thay đổi đó có thể làm cách diễn giải đầu vào và đầu ra khác đi dù business code không đổi.

## Checklist thiết kế fuzzing cho input/output

- [ ] Lập bản đồ nguồn dữ liệu, parser, validator, biến đổi, sink và tác dụng phụ.
- [ ] Có generator tạo dữ liệu hợp lệ từ schema và generator tạo dữ liệu sai sát biên.
- [ ] Bao phủ kiểu, trường bắt buộc, null, enum, độ dài, số, collection, nesting và trường lạ.
- [ ] Có corpus theo HTML, attribute, JavaScript, URL, JSON, SQL, shell, filesystem và log.
- [ ] Xác định oracle cho từng context; kiểm tra cả response lẫn trạng thái và side effect.
- [ ] Fuzz canonicalization, encoding nhiều lớp, duplicate keys và khác biệt parser.
- [ ] Dùng cả grammar-aware mutation và byte-level mutation; giữ seed hợp lệ để đi sâu nghiệp vụ.
- [ ] Giới hạn thời gian, bộ nhớ, body, số phần tử và tác dụng phụ trong môi trường sandbox.
- [ ] Lưu, shrink và đưa input tái hiện lỗi vào regression suite.
- [ ] Chạy lại fuzz/regression khi nâng cấp parser, serializer, framework hoặc thay đổi sink.

Fuzz theo schema kiểm tra ứng dụng có tiếp nhận đúng hợp đồng và giới hạn dữ liệu hay không. Fuzz theo context kiểm tra dữ liệu có còn an toàn khi được diễn giải ở nơi sử dụng hay không. Kết hợp hai hướng với oracle rõ ràng, corpus có kiểm soát và regression test giúp tìm lỗi ở cả ranh giới parse lẫn các bước biến đổi và xuất dữ liệu.
