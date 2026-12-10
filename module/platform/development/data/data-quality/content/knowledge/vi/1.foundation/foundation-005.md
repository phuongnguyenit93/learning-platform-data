# Phân biệt tính hợp lệ, tính chính xác và tính đầy đủ

Trong **DATA_QUALITY**, một dữ liệu có thể được nhập đúng định dạng nhưng vẫn sai so với thực tế; cũng có thể hoàn toàn đúng ở những ô đã nhập nhưng lại thiếu thông tin bắt buộc. Vì vậy, kiểm tra chất lượng dữ liệu cần tách ít nhất ba câu hỏi: **có đủ dữ liệu cần thiết không, dữ liệu có tuân thủ quy tắc không, và dữ liệu có phản ánh đúng sự thật không?**

Bài học thuộc phần **Nền tảng** này giúp phân biệt ba chiều chất lượng thường bị gộp nhầm khi thiết kế quy tắc, viết SQL/Java và giám sát pipeline.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Định nghĩa và nhận diện **tính đầy đủ (completeness)**, **tính hợp lệ (validity)** và **tính chính xác (accuracy)** trên từng trường hoặc bản ghi.
2. Xác định bằng chứng cần có để kiểm tra từng chiều và biết khi nào kết quả phải là **chưa thể kết luận**.
3. Tính tỷ lệ của từng chiều với mẫu số phù hợp, tránh để giá trị thiếu làm sai lệch tỷ lệ hợp lệ hoặc chính xác.
4. Viết kiểm tra mẫu bằng SQL/Java và đề xuất cách xử lý bản ghi vi phạm trong pipeline.

## 2. Ba chiều chất lượng trả lời ba câu hỏi khác nhau

| Chiều chất lượng | Câu hỏi cốt lõi | Dựa vào đâu để kiểm tra? | Ví dụ lỗi |
|---|---|---|---|
| **Đầy đủ** (*completeness*) | Thông tin **cần có** đã hiện diện chưa? | Danh sách trường bắt buộc; điều kiện nghiệp vụ khiến một trường trở thành bắt buộc | Đơn hàng giao tận nhà thiếu địa chỉ giao |
| **Hợp lệ** (*validity*) | Giá trị có **tuân thủ quy tắc được định nghĩa** không? | Kiểu dữ liệu, miền giá trị, định dạng, quan hệ giữa các trường, quy tắc nghiệp vụ | Ngày 30/02; số lượng hàng âm khi quy tắc yêu cầu số dương |
| **Chính xác** (*accuracy*) | Giá trị có **đúng với thực tế hoặc nguồn tham chiếu đáng tin cậy** không? | Đối chiếu chứng từ, sự kiện thực tế, nguồn dữ liệu đã xác minh hoặc quy trình xác nhận | Giá trên hóa đơn gốc là 120.000 đồng nhưng hệ thống lưu 150.000 đồng |

### 2.1. Tính đầy đủ: có thông tin cần thiết hay không?

Tính đầy đủ đo mức độ hiện diện của **những dữ liệu bắt buộc trong đúng ngữ cảnh**. Cần phân biệt:

- **Thiếu về mặt vật lý:** giá trị là NULL, chuỗi rỗng hoặc chỉ chứa khoảng trắng.
- **Thiếu về mặt ngữ nghĩa:** giá trị có ký tự nhưng là dấu giữ chỗ như "chưa biết", "N/A" hoặc "0000000000", nếu quy định nghiệp vụ coi chúng là chưa cung cấp.
- **Bắt buộc có điều kiện:** địa chỉ giao hàng có thể bắt buộc khi phương thức nhận hàng là giao tận nhà, nhưng không bắt buộc khi khách đến lấy tại quầy.

Không tự động coi số **0**, giá trị **false** hoặc mọi chuỗi "N/A" là thiếu. Chúng có thể là giá trị hợp lệ ở một cột khác. Quy tắc xác định "thiếu" phải gắn với từng trường và nghiệp vụ.

### 2.2. Tính hợp lệ: có đáp ứng quy tắc hay không?

Tính hợp lệ là việc tuân thủ **bộ quy tắc có thể thực thi**. Ví dụ:

- Định dạng: mã đơn hàng phải có mẫu được quy định.
- Miền giá trị: trạng thái đơn thuộc tập {NEW, PAID, SHIPPED, CANCELLED}.
- Kiểu và giới hạn: ngày phải tồn tại trên lịch; số lượng sản phẩm lớn hơn 0.
- Quan hệ giữa các cột: ngày giao thực tế không sớm hơn ngày tạo đơn, nếu quy trình không cho phép.
- Quy tắc có điều kiện: đơn SHIPPED phải có thời điểm bàn giao cho đơn vị vận chuyển.

Một địa chỉ email vượt qua biểu thức chính quy **chỉ chứng minh nó phù hợp với mẫu kiểm tra đã chọn**. Điều đó không chứng minh hộp thư tồn tại, khách hàng sở hữu nó hoặc có thể nhận thư. Quy tắc quá lỏng tạo ra trường hợp lọt lỗi; quy tắc quá chặt tạo ra báo lỗi nhầm.

### 2.3. Tính chính xác: có phản ánh sự thật hay không?

Tính chính xác kiểm tra sự phù hợp giữa giá trị đã lưu và **sự thật nghiệp vụ tại thời điểm cần đánh giá**. Ví dụ, một giá trị ngày sinh có thể là ngày hợp lệ trên lịch nhưng khác ngày ghi trên giấy tờ đã xác thực.

Để kiểm tra tính chính xác, cần nêu rõ:

1. **Nguồn đối chiếu** là gì, vì sao được tin cậy và ai sở hữu nguồn đó.
2. **Thời điểm hiệu lực**: dữ liệu hiện tại không nhất thiết giống dữ liệu đúng tại tháng trước.
3. **Phương pháp so khớp**: so sánh chính xác, chuẩn hóa có kiểm soát, hay so sánh với sai số cho phép đối với số đo.
4. **Trạng thái khi thiếu bằng chứng**: **UNKNOWN / chưa xác minh** thay vì tự kết luận đúng hoặc sai.

Ví dụ, giá bán đã lưu có thể hợp lệ theo quy tắc "giá không âm", nhưng không chính xác nếu khác với giá giao dịch đã xác nhận. Nếu không có nguồn tham chiếu đáng tin cậy, ta chưa đo được accuracy, dù bản ghi vẫn có thể đầy đủ và hợp lệ.

## 3. Một bộ dữ liệu, ba kết quả đánh giá

Giả sử hệ thống quản lý khách hàng **bắt buộc có email cho cả bốn khách hàng**. Bảng email đã xác minh được coi là nguồn tham chiếu tin cậy **tại cùng thời điểm đánh giá**.

| Khách hàng | Email trong hệ thống | Email đã xác minh | Đầy đủ | Hợp lệ về cấu trúc | Chính xác so với tham chiếu |
|---|---|---|---|---|---|
| C01 | an@example.com | an.moi@example.com | Đạt | Đạt | **Không đạt** |
| C02 | binh.example.com | binh@example.com | Đạt | **Không đạt** | **Không đạt** |
| C03 | NULL | chi@example.com | **Không đạt** | Không đánh giá | Chưa thể đánh giá |
| C04 | dung@example.com | dung@example.com | Đạt | Đạt | Đạt |

Nhận xét:

- **C01:** đủ thông tin và đúng mẫu email, nhưng không trùng với email đã được xác minh. Đây là ví dụ điển hình của **hợp lệ nhưng không chính xác**.
- **C02:** có dữ liệu nên vẫn được tính là đầy đủ; tuy nhiên thiếu ký tự @ và khác với nguồn tham chiếu. **Một bản ghi có thể vi phạm nhiều chiều cùng lúc**.
- **C03:** thiếu trường bắt buộc. Không nên biến kết quả kiểm tra định dạng và đối chiếu của một giá trị không có thành kết luận "email sai sự thật".
- **C04:** đạt cả ba chiều theo các quy tắc và nguồn đối chiếu đã nêu.

**Lưu ý về tính độc lập:** một số điện thoại thật của khách có thể được nhập ở định dạng quốc tế +84 nhưng không qua được quy tắc nội bộ yêu cầu bắt đầu bằng 0. Giá trị có thể phản ánh đúng số điện thoại thực tế nhưng **không hợp lệ theo quy tắc lưu trữ hiện hành**. Cần xem xét quy tắc/chuẩn hóa trước khi sửa dữ liệu.

## 4. Định nghĩa chỉ số và mẫu số

Cùng một bộ dữ liệu vẫn có thể cho các tỷ lệ khác nhau nếu chọn mẫu số khác nhau. Một bộ quy ước rõ ràng là:

| Chỉ số | Tử số | Mẫu số | Kết quả ví dụ |
|---|---|---|---|
| **Completeness** | Bản ghi có email bắt buộc | Tất cả bản ghi thuộc phạm vi phải có email | 3/4 = **75%** |
| **Validity trên dữ liệu hiện diện** | Email không thiếu và qua quy tắc định dạng | Bản ghi có email không thiếu | 2/3 ≈ **66,67%** |
| **Accuracy trên dữ liệu có thể đối chiếu** | Email không thiếu và khớp tham chiếu | Bản ghi có email không thiếu **và** có tham chiếu tin cậy | 1/3 ≈ **33,33%** |

Đây là **quy ước đo cho bài tập**, không phải mẫu số bắt buộc của mọi tổ chức. Một hệ thống có thể tính tỷ lệ "bản ghi vừa có vừa hợp lệ" trên toàn bộ đầu vào (ở đây là 2/4 = 50%). Khi dùng cách đó, phải đặt tên chỉ số khác hoặc công bố rõ định nghĩa. Nếu mẫu số bằng 0, báo **N/A / không đủ điều kiện tính**, không tự đặt tỷ lệ bằng 100% hay 0%.

Độ đầy đủ cũng có thể tính theo ô bắt buộc, theo cột hoặc theo bản ghi; cần chọn **đơn vị đo** trước khi cộng gộp. Chỉ số accuracy thường áp dụng trên phần dữ liệu có bằng chứng xác minh và nên báo kèm **độ phủ tham chiếu** để tránh kết luận quá mức từ một mẫu quá nhỏ.

## 5. Thực hành SQL: tách phép kiểm tra trước khi tổng hợp

Ví dụ sau chạy trên **PostgreSQL**. Dùng dữ liệu mô phỏng ở mục 3, coi NULL và email chỉ có khoảng trắng là thiếu. Ba cột kiểm tra nhận giá trị TRUE, FALSE hoặc NULL (chưa đánh giá):

~~~sql
WITH customers (customer_id, email) AS (
    VALUES
        ('C01', 'an@example.com'),
        ('C02', 'binh.example.com'),
        ('C03', NULL::text),
        ('C04', 'dung@example.com')
),
verified_email (customer_id, expected_email) AS (
    VALUES
        ('C01', 'an.moi@example.com'),
        ('C02', 'binh@example.com'),
        ('C03', 'chi@example.com'),
        ('C04', 'dung@example.com')
),
normalized AS (
    SELECT
        c.customer_id,
        NULLIF(BTRIM(c.email), '') AS email_value,
        v.expected_email
    FROM customers AS c
    LEFT JOIN verified_email AS v USING (customer_id)
),
checks AS (
    SELECT
        customer_id,
        email_value IS NOT NULL AS is_complete,
        CASE
            WHEN email_value IS NULL THEN NULL
            ELSE email_value ~*
                '^[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}$'
        END AS is_valid,
        CASE
            WHEN email_value IS NULL OR expected_email IS NULL THEN NULL
            ELSE email_value = expected_email
        END AS is_accurate
    FROM normalized
)
SELECT
    COUNT(*) AS total_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE is_complete)
        / NULLIF(COUNT(*), 0), 2
    ) AS completeness_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE is_valid IS TRUE)
        / NULLIF(COUNT(*) FILTER (WHERE is_complete), 0), 2
    ) AS validity_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE is_accurate IS TRUE)
        / NULLIF(COUNT(*) FILTER (WHERE is_accurate IS NOT NULL), 0), 2
    ) AS accuracy_pct
FROM checks;
~~~

Kết quả mong đợi:

| total_rows | completeness_pct | validity_pct | accuracy_pct |
|---:|---:|---:|---:|
| 4 | 75.00 | 66.67 | 33.33 |

Những quyết định quan trọng trong truy vấn:

- **BTRIM + NULLIF** phân biệt chuỗi trắng với dữ liệu thực sự đã nhập.
- **LEFT JOIN** giữ lại cả khách hàng chưa có tham chiếu; thiếu tham chiếu không được tự động coi là không chính xác.
- **CASE ... THEN NULL** giữ trạng thái chưa đánh giá cho phép kiểm tra cần giá trị đầu vào hoặc tham chiếu.
- **FILTER** cho phép tử số và mẫu số của ba chỉ số khác nhau; **NULLIF(..., 0)** tránh chia cho 0.
- Regex trên chỉ là **quy tắc minh họa**, không thể thay thế xác minh địa chỉ email hoặc bộ kiểm tra email hoàn chỉnh theo yêu cầu sản phẩm.

Khi chuyển sang dữ liệu thật, bổ sung mã quy tắc, phiên bản quy tắc, thời điểm đối chiếu, điều kiện bắt buộc theo nghiệp vụ và số dòng thuộc từng loại kết quả. Nếu so sánh các tỷ lệ theo ngày, giữ định nghĩa và mẫu số nhất quán.

## 6. Thực hành Java: giữ riêng "không đánh giá" và "không đạt"

Ở lớp xử lý Java, ba phép kiểm tra có thể dùng cùng dữ liệu đầu vào nhưng được tính riêng. Ví dụ với Java 17:

~~~java
import java.util.regex.Pattern;

public class EmailQuality {
    private static final Pattern SIMPLE_EMAIL = Pattern.compile(
        "^[A-Z0-9._%+-]+@[A-Z0-9.-]+\\.[A-Z]{2,}$",
        Pattern.CASE_INSENSITIVE
    );

    // null ở valid/accurate có nghĩa "chưa thể đánh giá".
    public record Result(
        boolean complete,
        Boolean valid,
        Boolean accurate
    ) {}

    public static Result assess(String email, String verifiedEmail) {
        String value = email == null ? null : email.strip();
        boolean complete = value != null && !value.isEmpty();

        Boolean valid = complete
            ? SIMPLE_EMAIL.matcher(value).matches()
            : null;

        Boolean accurate = complete && verifiedEmail != null
            ? value.equals(verifiedEmail)
            : null;

        return new Result(complete, valid, accurate);
    }
}
~~~

Ví dụ, **assess("an@example.com", "an.moi@example.com")** trả về: complete = true, valid = true, accurate = false. **assess("   ", "chi@example.com")** trả về: complete = false, valid = null, accurate = null.

Trong hệ thống lớn nên thay **Boolean có thể NULL** bằng kiểu kết quả rõ ràng như PASS, FAIL, NOT_APPLICABLE, UNKNOWN cùng mã lý do; tránh để một bước tổng hợp diễn giải NULL thành lỗi. SQL và Java phải dùng cùng chính sách chuẩn hóa và so khớp. Việc tự động viết thường, xóa dấu hoặc bỏ ký tự có thể làm biến đổi ý nghĩa dữ liệu nếu chưa được nghiệp vụ chấp thuận.

## 7. Đưa các phép kiểm tra vào pipeline dữ liệu

Một luồng kiểm soát chất lượng có thể triển khai theo thứ tự:

1. **Profiling:** thống kê NULL, chuỗi rỗng, phân bố giá trị, kiểu dữ liệu và tỷ lệ có thể liên kết với nguồn tham chiếu; xác định các trường bắt buộc theo từng phân khúc.
2. **Đặt quy tắc:** mô tả rõ điều kiện áp dụng, biểu thức hợp lệ, nguồn đối chiếu, thời điểm hiệu lực và mức độ ưu tiên của từng vi phạm.
3. **Chấm riêng từng chiều:** ghi kết quả kiểm tra theo mã bản ghi và mã quy tắc. Một dòng có thể đồng thời thiếu trường A và sai định dạng trường B.
4. **Phân luồng xử lý:** dữ liệu thiếu bắt buộc đưa vào hàng chờ bổ sung; dữ liệu không hợp lệ đưa vào hàng chờ chuẩn hóa/kiểm tra; dữ liệu nghi không chính xác cần đối chiếu với chủ sở hữu hoặc nguồn xác thực. Không tự động "sửa cho giống tham chiếu" khi chưa chứng minh tham chiếu còn hiệu lực.
5. **Giám sát và phản hồi:** theo dõi tỷ lệ, mẫu số, độ phủ tham chiếu, nhóm lỗi và xu hướng theo từng lần chạy; cảnh báo khi vượt ngưỡng đã được chủ dữ liệu thống nhất.

Ví dụ bảng sự kiện lỗi có thể chứa: **run_id, record_id, rule_id, dimension, outcome, reason, checked_at, reference_version**. Nếu dữ liệu chứa email hoặc thông tin cá nhân, bản ghi lỗi nên che bớt giá trị trước khi đưa vào log hoặc dashboard.

Tính kịp thời, tính nhất quán và tính duy nhất cũng là những chiều chất lượng quan trọng của DATA_QUALITY, nhưng **không thay thế** ba phép kiểm tra ở bài này. Chẳng hạn, bản ghi đến muộn có thể vẫn đầy đủ, hợp lệ và chính xác; đồng thời vẫn vi phạm yêu cầu về tính kịp thời.

## 8. Lỗi diễn giải thường gặp

| Cách kết luận vội | Vấn đề | Cách làm đúng |
|---|---|---|
| "Qua regex nên dữ liệu đúng" | Regex chỉ xét mẫu biểu diễn | Tách validity khỏi kiểm chứng accuracy |
| "Có giá trị nên đã đầy đủ" | Giá trị có thể là dấu giữ chỗ, hoặc còn thiếu các trường bắt buộc khác | Định nghĩa missing theo ngữ cảnh và đo theo phạm vi |
| "Không có nguồn đối chiếu tức là sai" | Không đủ bằng chứng để đánh giá accuracy | Ghi UNKNOWN và theo dõi độ phủ đối chiếu |
| "Bản ghi thiếu cũng là sai định dạng" | Dễ đếm trùng và làm méo mẫu số | Báo completeness và validity độc lập |
| "100% hợp lệ nghĩa là chất lượng tốt" | Vẫn có thể sai thực tế, thiếu hoặc đến muộn | Kết hợp các chiều với mục tiêu nghiệp vụ |
| "Nguồn chuẩn luôn đúng" | Nguồn tham chiếu cũng có thể cũ hoặc lỗi | Kiểm soát phiên bản, thời điểm hiệu lực và nguồn gốc |

## 9. Bài tập tự kiểm tra

Với các tình huống dưới đây, hãy phân loại **đầy đủ / hợp lệ / chính xác**, và nêu thông tin còn thiếu để kết luận:

1. Đơn giao tận nhà có địa chỉ giao là NULL.
2. Ngày sinh được nhập là **2027-02-30** vào trường bắt buộc.
3. Tổng tiền đơn hàng được lưu là **150.000 đồng** (hệ thống chỉ yêu cầu số không âm), còn hóa đơn đã đối soát của chính đơn đó ghi **120.000 đồng**.
4. Đơn nhận tại quầy có địa chỉ giao là NULL; quy tắc chỉ yêu cầu địa chỉ khi giao tận nhà.

**Gợi ý đáp án**

1. **Không đầy đủ**. Không có dữ liệu địa chỉ để đánh giá định dạng hoặc độ chính xác.
2. **Đầy đủ về sự hiện diện, không hợp lệ** vì ngày không tồn tại. Chưa thể kết luận đúng với thực tế chỉ từ phép kiểm tra lịch.
3. **Đầy đủ, hợp lệ, không chính xác** nếu hóa đơn đối soát là nguồn tin cậy và đúng phiên bản/thời điểm.
4. **Không vi phạm yêu cầu đầy đủ** vì địa chỉ không áp dụng trong ngữ cảnh nhận tại quầy; các phép kiểm tra trên địa chỉ nên ghi NOT_APPLICABLE, không đánh dấu lỗi.

## 10. Ghi nhớ

**Đầy đủ** nói về sự hiện diện của thông tin cần có. **Hợp lệ** nói về việc tuân thủ quy tắc. **Chính xác** nói về mức độ khớp với sự thật có thể kiểm chứng. Ba chiều liên quan nhưng không suy ra nhau.

Khi thiết kế bất kỳ phép đo nào, hãy luôn ghi rõ **đối tượng đo, quy tắc áp dụng, nguồn bằng chứng, mẫu số, thời điểm đánh giá và cách xử lý trạng thái chưa thể kết luận**. Đây là nền tảng để xây hệ thống kiểm soát chất lượng dữ liệu có thể giải thích, theo dõi và cải thiện qua SQL/Java cùng các lần chạy pipeline.
