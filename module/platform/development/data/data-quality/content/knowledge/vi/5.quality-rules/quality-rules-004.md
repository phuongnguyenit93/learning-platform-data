# Tách lỗi cấu trúc, lỗi biểu diễn và lỗi nghiệp vụ

Trong **DATA_QUALITY**, thông báo “bản ghi không hợp lệ” thường quá chung để giúp người vận hành xử lý. Cùng một trường số tiền có thể gặp ba vấn đề khác nhau: **trường không tồn tại trong payload**, **giá trị là chuỗi không thể phân tích thành số**, hoặc **giá trị đã phân tích được nhưng vi phạm quy tắc kinh doanh**. Mỗi loại cần quy tắc, cách xử lý và người chịu trách nhiệm khác nhau.

Bài học thuộc chương **Quy tắc chất lượng** này hướng dẫn thiết kế ba tầng kiểm tra **cấu trúc → biểu diễn → nghiệp vụ**, triển khai kiểm tra bằng PostgreSQL và Java 17, đồng thời lưu kết quả để đánh giá chất lượng dữ liệu theo các chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**. Việc tách lỗi giúp data profiling chính xác hơn, ngăn lỗi lan truyền trong pipeline và rút ngắn thời gian điều tra.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt lỗi **cấu trúc (structural/schema)**, lỗi **biểu diễn (representation/encoding/parsing)** và lỗi **nghiệp vụ (business/semantic)**.
2. Xác định loại lỗi theo **hợp đồng dữ liệu** và nêu rõ những trường hợp cần phân loại bổ sung như thiếu dữ liệu, sai sự thật hoặc trùng khóa.
3. Thiết kế quy tắc theo thứ tự có điều kiện, bảo đảm **không ép kiểu dữ liệu khi chưa xác minh**.
4. Ghi nhận **PASS, FAIL, UNKNOWN và NOT_APPLICABLE** ở đúng tầng để không đếm nhầm lỗi hoặc làm sai mẫu số.
5. Viết ví dụ PostgreSQL và Java để nhận diện lỗi theo từng tầng và đưa bản ghi vào hướng xử lý phù hợp.
6. Thiết lập chỉ số giám sát, nguyên tắc sửa lỗi, chính sách lưu chứng cứ và bài tập phân loại.

## 2. Ba tầng kiểm tra trả lời ba câu hỏi

| Tầng | Câu hỏi | Ví dụ điển hình | Việc cần làm |
|---|---|---|---|
| **Cấu trúc** | Bản ghi có hình dạng, trường và kiểu dữ liệu đúng **hợp đồng đầu vào** không? | Thiếu khóa bắt buộc; trường cần JSON string nhưng lại là JSON number; payload không phải object | Kiểm tra schema, phiên bản, trường/kiểu; giữ bản ghi chưa xử lý |
| **Biểu diễn** | Nội dung đã có có được **mã hóa/viết dưới dạng có thể phân tích và chuẩn hóa** theo quy ước không? | Chuỗi số chứa chữ O thay cho số 0; ngày không tồn tại trên lịch; lỗi encoding; giá trị chứa ký tự phân cách không được hỗ trợ | Xác minh grammar, parser, charset, locale, đơn vị và chính sách chuẩn hóa |
| **Nghiệp vụ** | Giá trị đã hiểu được có **đáp ứng quy tắc thuộc lĩnh vực kinh doanh và quan hệ giữa các trường** không? | Số tiền âm; đơn PAID thiếu mã khách hàng; mã tiền tệ ngoài tập được chấp nhận; trạng thái chuyển không hợp lệ | Đối chiếu điều kiện nghiệp vụ, dữ liệu tham chiếu, phiên bản quy tắc và chủ sở hữu |

**Thứ tự kiểm tra có ý nghĩa:** hệ thống chỉ nên phân tích nội dung của trường khi cấu trúc cần thiết đã đáp ứng; chỉ chấm điều kiện nghiệp vụ sau khi biểu diễn đã được hiểu một cách xác định.

Tuy nhiên, đây là **cách tổ chức quy tắc**, không phải ba chiều chất lượng độc lập thay cho các chiều truyền thống. Lỗi cấu trúc có thể làm thiếu dữ liệu; lỗi biểu diễn thường liên quan validity; lỗi nghiệp vụ có thể thuộc validity, consistency hoặc accuracy tùy loại bằng chứng. Không suy ra **chính xác** chỉ vì dữ liệu vượt qua cả ba tầng kiểm tra nội bộ.

## 3. Bắt đầu bằng một hợp đồng dữ liệu cụ thể

Giả sử hệ thống nhận sự kiện đơn hàng dạng **JSON object**. Để minh họa rõ ba tầng, hợp đồng đầu vào **phiên bản 1** quy định:

| Trường | Bắt buộc về cấu trúc? | Kiểu JSON | Quy ước biểu diễn | Quy tắc nghiệp vụ |
|---|---|---|---|---|
| **order_id** | Có | string | Bắt đầu bằng O-, theo sau bởi ít nhất 3 chữ số | Phải duy nhất trong phạm vi giao dịch đã định |
| **amount_vnd** | Có | string | Số nguyên dạng chuỗi gồm tối đa 15 chữ số; cho phép dấu trừ ở đầu | Giá trị sau phân tích **>= 0** |
| **currency** | Có | string | Đúng 3 chữ cái in hoa A–Z | Luồng này chỉ chấp nhận **VND** |
| **status** | Có | string | Chỉ gồm chữ cái in hoa A–Z | Thuộc tập **PAID, PENDING, CANCELLED** |
| **customer_id** | Không | string hoặc JSON null | Được phép vắng mặt | **Bắt buộc có giá trị** khi status = PAID |

**Lưu ý lựa chọn hợp đồng:** trường amount_vnd được quy định là **JSON string**, dù mang nghĩa số nguyên. Điều này thường gặp ở API hoặc luồng trung gian muốn bảo toàn biểu diễn gốc. Nếu hệ thống thực tế yêu cầu **JSON number**, payload chứa string có thể trở thành lỗi cấu trúc. Nhãn lỗi luôn phụ thuộc vào **contract**, không phụ thuộc sở thích của người viết rule.

Tương tự, trong ví dụ này customer_id là trường **tùy chọn về schema** nhưng **bắt buộc có điều kiện về nghiệp vụ**. Nếu thay hợp đồng thành “mọi sự kiện đều phải có customer_id không-null”, cùng lỗi sẽ được phân loại ở tầng cấu trúc hoặc đầy đủ. Điều quan trọng là ghi rõ quy ước trước khi tính chỉ số.

Ví dụ bản ghi đạt các quy tắc được mô tả:

~~~json
{
  "order_id": "O-101",
  "amount_vnd": "120000",
  "currency": "VND",
  "status": "PAID",
  "customer_id": "C01"
}
~~~

## 4. Tầng cấu trúc: kiểm tra hình dạng và hợp đồng schema

**Lỗi cấu trúc** xuất hiện khi hệ thống **chưa có đúng các thành phần cần thiết để diễn giải dữ liệu**. Với JSON object, các phép kiểm tra có thể gồm:

- Payload là object thay vì array, string hoặc null.
- Các khóa bắt buộc **order_id, amount_vnd, currency, status** có mặt.
- Kiểu JSON của mỗi khóa đúng hợp đồng: **string**, không phải number, boolean, object hay array.
- Một thuộc tính tùy chọn nếu hiện diện phải có kiểu đã được quy định, kể cả cách xử lý JSON null.
- Phiên bản schema nhận được có được pipeline hỗ trợ không; trường bổ sung có bị cấm hay được phép bỏ qua?

Ví dụ **thiếu hẳn khóa amount_vnd**:

~~~json
{
  "order_id": "O-102",
  "currency": "VND",
  "status": "PAID",
  "customer_id": "C02"
}
~~~

Ví dụ **kiểu JSON sai**: số tiền là number thay vì string theo contract V1.

~~~json
{
  "order_id": "O-103",
  "amount_vnd": 120000,
  "currency": "VND",
  "status": "PAID",
  "customer_id": "C03"
}
~~~

Hai sự kiện trên **chưa được đưa vào kiểm tra biểu diễn và nghiệp vụ của amount_vnd**. Không được tự gọi lỗi thiếu trường là “số tiền âm” hoặc cố ép kiểu rồi báo rằng tất cả quy tắc đều đã PASS.

**Phân biệt hai cách đếm:** thiếu **khóa bắt buộc** theo schema là vi phạm cấu trúc; một khóa có mặt với giá trị **null/rỗng** có thể là vi phạm **completeness** hoặc lỗi nghiệp vụ có điều kiện tùy hợp đồng. Không coi hai trường hợp tương đương khi nguyên nhân và cách sửa khác nhau.

### 4.1. Các trường hợp có thể gây hiểu nhầm

**Trường thừa:** một trường không được nêu trong contract có thể được phép để hỗ trợ khả năng mở rộng, hoặc bị từ chối trong strict schema. Chính sách này phải được định nghĩa.

**Trường bị đổi tên:** source phát hành amount thay cho amount_vnd sẽ làm thiếu trường bắt buộc. Cần thương lượng phiên bản schema; không nên đoán và tự ánh xạ nếu chưa có mapping được phê duyệt.

**Giá trị string rỗng:** đúng kiểu string nhưng có thể sai biểu diễn hoặc thiếu ngữ nghĩa. Kết quả phụ thuộc vào tính bắt buộc của nội dung; không nên gom vào lỗi thiếu **khóa**.

**Sự kiện bị nhân bản:** mỗi payload có thể đúng schema, nhưng tập hợp payload vẫn có duplicate. Đây là lỗi tính duy nhất ở cấp tập dữ liệu, không phải lỗi hình dạng JSON.

## 5. Tầng biểu diễn: kiểm tra khả năng diễn giải và chuẩn hóa

Sau khi cấu trúc đạt, hệ thống cần kiểm tra **chuỗi ký tự được hiểu nhất quán**. Theo hợp đồng mẫu:

- order_id phải khớp mẫu **O-** theo sau bởi ít nhất ba chữ số ASCII.
- amount_vnd phải khớp **-?[0-9]{1,15}**; cú pháp cho phép dấu trừ, còn việc cho phép số âm là **quy tắc nghiệp vụ**.
- currency phải có đúng ba chữ cái A–Z viết hoa.
- status chỉ gồm các chữ cái A–Z in hoa.

Ví dụ có đủ trường, đúng kiểu JSON, nhưng giá trị tiền không thể phân tích theo grammar:

~~~json
{
  "order_id": "O-104",
  "amount_vnd": "12O000",
  "currency": "VND",
  "status": "PAID",
  "customer_id": "C04"
}
~~~

Ký tự ở giữa là **chữ O** chứ không phải **chữ số 0**. Đây là **lỗi biểu diễn**. Không được âm thầm thay O thành 0 vì không có bằng chứng rằng giá trị gốc thật sự là 120000.

### 5.1. Biểu diễn không đồng nghĩa với nghiệp vụ

Một số trường hợp thường gặp:

| Dữ liệu | Câu hỏi biểu diễn | Câu hỏi nghiệp vụ |
|---|---|---|
| amount_vnd = "-500" | Chuỗi có chuyển thành số nguyên được không? **Có** | Tiền âm có được chấp nhận? **Không**, theo hợp đồng |
| currency = "USD" | Có đúng mẫu ba chữ cái in hoa không? **Có** | Luồng chỉ nhận VND có chấp nhận USD không? **Không** |
| amount_vnd = "1,200" | Có đúng grammar số nguyên đã chọn không? **Không** | Nếu hợp đồng cho phép dấu phẩy, phải xác định là phân cách hàng nghìn hay thập phân |
| Ngày = "2026-02-30" | Trông giống ISO, nhưng parser lịch có nhận ngày hợp lệ không? **Không** | Chưa thể áp dụng quy tắc tuổi, hạn thanh toán... |
| Số điện thoại = "+849..." | Có phân tích theo chuẩn được phê duyệt không? | Có thực sự thuộc về khách hàng không? Cần nguồn xác minh |

**Regex chỉ kiểm tra dạng chuỗi**, không chứng minh giá trị có nghĩa hoặc đúng với thực tế. Với **ngày giờ**, dùng parser nghiêm ngặt (ví dụ Java DateTimeFormatter với ResolverStyle.STRICT, hoặc API kiểu ngày phù hợp) để phát hiện ngày không tồn tại; kiểm tra regex ngày chỉ là bước sơ bộ. Với số tiền, phải làm rõ **đơn vị**, **locale**, dấu phân cách và giới hạn kiểu số trước khi ép kiểu.

### 5.2. Chuẩn hóa: khi nào được tự động sửa?

Một phép chuẩn hóa có thể là **an toàn** trong phạm vi hợp đồng đã phê duyệt, ví dụ loại bỏ khoảng trắng đầu/cuối cho mã được quy định không có khoảng trắng, hoặc đưa mã tiền tệ về chữ hoa khi nhà cung cấp chấp nhận chữ thường.

Ngược lại, đổi **1,200** thành **1200** có thể sai nếu nguồn sử dụng dấu phẩy thập phân và muốn biểu thị **1.2**. Tương tự, tự động sửa số điện thoại, dịch múi giờ hoặc thay ký tự gần giống nhau có thể thay đổi ý nghĩa dữ liệu.

Quy trình nên có ba dấu vết:

1. **raw_value:** giá trị nguyên gốc để truy vết.
2. **normalized_value:** giá trị sau phép chuyển đổi đã định nghĩa.
3. **normalization_rule_id/version:** quy tắc nào đã chuyển đổi, vì sao, có mất thông tin không.

Chỉ đưa normalized_value vào đánh giá nghiệp vụ khi đã xác minh và cho phép chuyển đổi. Nếu không, lưu lỗi biểu diễn để nguồn sửa.

## 6. Tầng nghiệp vụ: kiểm tra ý nghĩa trong miền ứng dụng

Sau khi parse thành công, **lỗi nghiệp vụ** là vi phạm điều kiện của lĩnh vực:

- Số tiền **âm** trong luồng chỉ chấp nhận amount_vnd >= 0.
- Mã tiền tệ **USD** dù biểu diễn chuẩn vẫn không thuộc tập cho phép **{VND}**.
- Trạng thái **REFUNDED** là string hợp lệ về mặt chữ hoa nhưng không thuộc enum **PAID / PENDING / CANCELLED** của contract này.
- Một sự kiện **PAID** không có customer_id thực.
- order_id bị lặp ở nhiều bản ghi trong phạm vi yêu cầu **duy nhất**; kiểm tra này cần thông tin từ nhiều bản ghi.
- Tổng tiền lưu không khớp chứng từ đối soát; quy tắc này cần **nguồn tham chiếu đáng tin cậy** và liên quan đến **accuracy**.

Ví dụ số âm:

~~~json
{
  "order_id": "O-105",
  "amount_vnd": "-500",
  "currency": "VND",
  "status": "PAID",
  "customer_id": "C05"
}
~~~

Chuỗi "-500" **đúng grammar số nguyên**, nhưng sau chuyển đổi thành -500 thì **vi phạm bất biến amount_vnd >= 0**. Gắn nó thành lỗi biểu diễn sẽ khiến đội phụ trách parser bị giao nhầm công việc.

Ví dụ thiếu dữ liệu theo điều kiện:

~~~json
{
  "order_id": "O-107",
  "amount_vnd": "120000",
  "currency": "VND",
  "status": "PAID",
  "customer_id": null
}
~~~

customer_id là trường tùy chọn và null được schema cho phép, nên **qua kiểm tra cấu trúc**. Nhưng sự kiện PAID yêu cầu mã khách hàng, do đó **không đạt quy tắc nghiệp vụ về đầy đủ có điều kiện**.

**Không đánh đồng vi phạm nghiệp vụ với dữ liệu sai sự thật:** một giá sản phẩm hợp lệ và phù hợp chính sách vẫn có thể sai so với hóa đơn thật; để đánh giá accuracy cần chứng từ hoặc đối chiếu độc lập. Ngược lại, giá trị rất hiếm trong phân bố chưa chắc là lỗi nghiệp vụ.

## 7. Bộ dữ liệu mẫu: một tập, ba loại lỗi

Tám sự kiện JSON sau đều có event_id riêng để truy vết; event_id là metadata của pipeline, không nằm trong hợp đồng payload:

| event_id | Khác biệt so với sự kiện hợp lệ | Kết luận ở tầng đầu tiên phát hiện vấn đề |
|---|---|---|
| **R1** | O-101, amount "120000", VND, PAID, customer C01 | **PASS** |
| **R2** | Thiếu khóa amount_vnd | **STRUCTURE** |
| **R3** | amount_vnd là JSON number 120000 | **STRUCTURE** |
| **R4** | amount_vnd là chuỗi "12O000" | **REPRESENTATION** |
| **R5** | amount_vnd là chuỗi "-500" | **BUSINESS** |
| **R6** | currency = "USD" | **BUSINESS** |
| **R7** | status = "PAID", customer_id = null | **BUSINESS** |
| **R8** | status = "REFUNDED" ngoài tập cho phép | **BUSINESS** |

Trong ví dụ này:

- **6/8** bản ghi vượt qua kiểm tra cấu trúc; **2/8** không vượt qua.
- Trong **6** bản ghi có cấu trúc đủ để kiểm tra biểu diễn, **5/6** vượt qua; **1/6** lỗi biểu diễn.
- Trong **5** bản ghi đủ điều kiện chấm nghiệp vụ, **1/5** vượt qua; **4/5** có lỗi nghiệp vụ.
- **1/8** bản ghi vượt qua **cả ba tầng**. Đây là tỷ lệ đi hết pipeline theo quy ước ví dụ; không thay thế các chỉ số chất lượng chi tiết.

Các mẫu số khác nhau **là chủ đích**. Không công bố “nghiệp vụ đúng 1/8 = 12,5%” rồi nói rằng đã đánh giá nghiệp vụ trên cả tám sự kiện: ba sự kiện vẫn **chưa có dữ liệu đủ điều kiện** để thực hiện phép chấm đó.

### 7.1. Một bản ghi có thể chứa nhiều vi phạm

Với payload vừa có số tiền âm vừa có currency USD, có thể ghi **hai lỗi nghiệp vụ** nếu các trường đã parse độc lập. Nhưng với amount_vnd = "12O000", **không thể chấm** phép so sánh số tiền >= 0. Khi báo cáo:

- **primary_stage:** tầng đầu tiên không đạt, dùng để điều hướng xử lý.
- **rule_outcomes:** kết quả chi tiết theo từng rule; phép kiểm tra phụ thuộc vào trường lỗi có thể là **UNKNOWN / SKIPPED_DEPENDENCY**.
- **reason_code:** lý do cụ thể, tránh chỉ ghi “INVALID”.

Không được ghi thêm lỗi “âm” cho một chuỗi không parse được; cũng không được coi mọi rule phía sau mặc nhiên PASS chỉ vì không chạy.

## 8. Thiết kế rule catalog và quan hệ phụ thuộc

Một bộ rule nên được mô tả như một hợp đồng có thể kiểm chứng:

| Rule ID | Tầng | Điều kiện PASS | Phụ thuộc |
|---|---|---|---|
| **STR-001** | Cấu trúc | Payload là JSON object và có đủ bốn khóa bắt buộc | Có payload |
| **STR-002** | Cấu trúc | Bốn trường bắt buộc là string; customer_id tùy chọn là string/null | STR-001 |
| **REP-001** | Biểu diễn | order_id khớp O- rồi ít nhất ba chữ số | STR-002, trường order_id |
| **REP-002** | Biểu diễn | amount_vnd khớp số nguyên chuỗi tối đa 15 chữ số, cho phép dấu trừ | STR-002, trường amount_vnd |
| **REP-003** | Biểu diễn | currency gồm ba chữ in hoa; status chỉ gồm chữ in hoa | STR-002, các trường tương ứng |
| **BUS-001** | Nghiệp vụ | Số tiền đã parse >= 0 | REP-002 |
| **BUS-002** | Nghiệp vụ | currency = VND | REP-003 |
| **BUS-003** | Nghiệp vụ | status thuộc PAID/PENDING/CANCELLED | REP-003 |
| **BUS-004** | Nghiệp vụ | Nếu status = PAID thì customer_id có giá trị | BUS-003, customer_id |
| **BUS-005** | Nghiệp vụ, nhiều bản ghi | order_id duy nhất trong phạm vi đã định | REP-001 và tập khóa so sánh |

Mỗi rule cần thêm **owner, severity, action, expected input version, rule_version** và điều kiện áp dụng. Đặc biệt, BUS-005 phải định nghĩa rõ **phạm vi uniqueness**: trong một batch, trong ngày hay toàn bộ lịch sử. Một order_id xuất hiện một lần trong từng ngày vẫn có thể trùng **toàn cục**.

Không cần chờ mọi trường đạt hết để đánh giá các trường **độc lập**: ví dụ amount không parse được nhưng currency đã đúng kiểu thì có thể tiếp tục đo format của currency. Đối với KPI “bản ghi đạt toàn bộ các tầng”, cần quy tắc tổng hợp nhất quán và phân biệt lỗi gốc với phép kiểm tra bị bỏ qua.

## 9. Thực hành PostgreSQL: phân tầng kiểm tra JSON

Ví dụ dưới đây chạy với **PostgreSQL** và dữ liệu tự chứa. Tầng cấu trúc dùng **jsonb_typeof** và toán tử kiểm tra khóa; tầng biểu diễn dùng regex đã mô tả; tầng nghiệp vụ chỉ ép kiểu **sau khi** biểu diễn đạt.

Để phép ép kiểu sang **bigint** an toàn trong dữ liệu minh họa, REP-002 giới hạn chuỗi từ 1 đến 15 chữ số và dấu trừ tùy chọn; phạm vi này nằm trong giới hạn của bigint. Nếu hệ thống thật có số dài hơn, hãy thay bằng bộ kiểm tra độ dài/range và kiểu số phù hợp trước khi ép kiểu.

~~~sql
WITH raw_events (event_id, payload) AS (
    VALUES
        ('R1', '{"order_id":"O-101","amount_vnd":"120000",
                  "currency":"VND","status":"PAID","customer_id":"C01"}'::jsonb),
        ('R2', '{"order_id":"O-102",
                  "currency":"VND","status":"PAID","customer_id":"C02"}'::jsonb),
        ('R3', '{"order_id":"O-103","amount_vnd":120000,
                  "currency":"VND","status":"PAID","customer_id":"C03"}'::jsonb),
        ('R4', '{"order_id":"O-104","amount_vnd":"12O000",
                  "currency":"VND","status":"PAID","customer_id":"C04"}'::jsonb),
        ('R5', '{"order_id":"O-105","amount_vnd":"-500",
                  "currency":"VND","status":"PAID","customer_id":"C05"}'::jsonb),
        ('R6', '{"order_id":"O-106","amount_vnd":"120000",
                  "currency":"USD","status":"PAID","customer_id":"C06"}'::jsonb),
        ('R7', '{"order_id":"O-107","amount_vnd":"120000",
                  "currency":"VND","status":"PAID","customer_id":null}'::jsonb),
        ('R8', '{"order_id":"O-108","amount_vnd":"120000",
                  "currency":"VND","status":"REFUNDED","customer_id":"C08"}'::jsonb)
),
structural AS (
    SELECT
        event_id, payload,
        CASE WHEN jsonb_typeof(payload) = 'object' THEN
            payload ?& ARRAY['order_id', 'amount_vnd', 'currency', 'status']
            AND jsonb_typeof(payload -> 'order_id') = 'string'
            AND jsonb_typeof(payload -> 'amount_vnd') = 'string'
            AND jsonb_typeof(payload -> 'currency') = 'string'
            AND jsonb_typeof(payload -> 'status') = 'string'
            AND (
                NOT (payload ? 'customer_id')
                OR jsonb_typeof(payload -> 'customer_id')
                    IN ('string', 'null')
            )
        ELSE FALSE END AS structure_ok
    FROM raw_events
),
represented AS (
    SELECT
        *,
        CASE WHEN structure_ok IS TRUE THEN
            ((payload ->> 'order_id') ~ '^O-[0-9]{3,}$')
            AND ((payload ->> 'amount_vnd') ~ '^-?[0-9]{1,15}$')
            AND ((payload ->> 'currency') ~ '^[A-Z]{3}$')
            AND ((payload ->> 'status') ~ '^[A-Z]+$')
        ELSE NULL END AS representation_ok
    FROM structural
),
business AS (
    SELECT
        *,
        CASE WHEN representation_ok IS TRUE THEN
            ((payload ->> 'amount_vnd')::bigint >= 0)
            AND ((payload ->> 'currency') = 'VND')
            AND ((payload ->> 'status')
                IN ('PAID', 'PENDING', 'CANCELLED'))
            AND (
                (payload ->> 'status') <> 'PAID'
                OR NULLIF(BTRIM(payload ->> 'customer_id'), '') IS NOT NULL
            )
        ELSE NULL END AS business_ok
    FROM represented
)
SELECT
    event_id,
    structure_ok,
    representation_ok,
    business_ok,
    CASE
        WHEN structure_ok IS FALSE THEN 'STRUCTURE'
        WHEN representation_ok IS FALSE THEN 'REPRESENTATION'
        WHEN business_ok IS FALSE THEN 'BUSINESS'
        WHEN business_ok IS TRUE THEN 'PASS'
        ELSE 'UNKNOWN'
    END AS primary_stage
FROM business
ORDER BY event_id;
~~~

Kết quả mong đợi:

| event_id | structure_ok | representation_ok | business_ok | primary_stage |
|---|---|---|---|---|
| R1 | true | true | true | PASS |
| R2 | false | NULL | NULL | STRUCTURE |
| R3 | false | NULL | NULL | STRUCTURE |
| R4 | true | false | NULL | REPRESENTATION |
| R5 | true | true | false | BUSINESS |
| R6 | true | true | false | BUSINESS |
| R7 | true | true | false | BUSINESS |
| R8 | true | true | false | BUSINESS |

Trong kết quả này, **NULL ở representation_ok hoặc business_ok là “chưa chạy vì phụ thuộc chưa đạt”**, không phải bằng chứng rằng tầng đó PASS hay FAIL. Các phép đo theo từng tầng phải loại các dòng chưa đủ điều kiện khỏi mẫu số của chính tầng đó.

### 9.1. Tổng hợp số lượng và tỷ lệ đúng mẫu số

Giữ nguyên các CTE đến **business** trong truy vấn trên rồi thay câu SELECT cuối bằng:

~~~sql
SELECT
    COUNT(*) AS total_events,
    COUNT(*) FILTER (WHERE structure_ok IS TRUE) AS structure_pass,
    COUNT(*) FILTER (WHERE structure_ok IS FALSE) AS structure_fail,

    COUNT(*) FILTER (WHERE representation_ok IS NOT NULL)
        AS representation_eligible,
    COUNT(*) FILTER (WHERE representation_ok IS TRUE)
        AS representation_pass,
    COUNT(*) FILTER (WHERE representation_ok IS FALSE)
        AS representation_fail,

    COUNT(*) FILTER (WHERE business_ok IS NOT NULL)
        AS business_eligible,
    COUNT(*) FILTER (WHERE business_ok IS TRUE)
        AS business_pass,
    COUNT(*) FILTER (WHERE business_ok IS FALSE)
        AS business_fail,

    ROUND(100.0 * COUNT(*) FILTER (WHERE business_ok IS TRUE)
        / NULLIF(COUNT(*), 0), 2) AS end_to_end_pass_pct
FROM business;
~~~

Kết quả: **total_events = 8, structure_pass = 6, structure_fail = 2, representation_eligible = 6, representation_pass = 5, representation_fail = 1, business_eligible = 5, business_pass = 1, business_fail = 4, end_to_end_pass_pct = 12,50**.

Từ đó có thể tính:

| Phép đo | Tử số / mẫu số | Giá trị |
|---|---:|---:|
| Structure pass rate | 6 / 8 | **75,00%** |
| Representation pass rate **trên dữ liệu đủ điều kiện** | 5 / 6 | **83,33%** |
| Business pass rate **trên dữ liệu đủ điều kiện** | 1 / 5 | **20,00%** |
| End-to-end accepted event rate | 1 / 8 | **12,50%** |

**Không lấy trung bình ba tỷ lệ theo tầng** để tạo tỷ lệ end-to-end: các mẫu số khác nhau và các tầng có quan hệ phụ thuộc. Ngoài ra, trong sản xuất cần báo riêng trạng thái **UNKNOWN** vì thiếu nguồn tham chiếu, thay vì chỉ có NULL cho trường hợp bỏ qua do phụ thuộc.

## 10. Thực hành Java 17: giữ rõ tầng và lý do lỗi

Java có thể kiểm tra cùng hợp đồng bằng các kiểu dữ liệu khác nhau trước khi parse. Ví dụ sau dùng **Map<String, Object>** như payload đã được JSON parser chuyển đổi. Bản ghi trả về có **stage** và **reason** để người vận hành biết cần xử lý ở đâu.

~~~java
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.regex.Pattern;

public final class LayeredOrderValidation {
    enum Stage { PASS, STRUCTURE, REPRESENTATION, BUSINESS }
    record Result(Stage stage, String reason) {}

    private static final List<String> REQUIRED =
        List.of("order_id", "amount_vnd", "currency", "status");

    private static final Pattern ORDER_ID =
        Pattern.compile("O-[0-9]{3,}");
    private static final Pattern AMOUNT =
        Pattern.compile("-?[0-9]{1,15}");
    private static final Pattern CURRENCY =
        Pattern.compile("[A-Z]{3}");
    private static final Pattern STATUS_FORMAT =
        Pattern.compile("[A-Z]+");

    static Result assess(Map<String, Object> payload) {
        if (payload == null) {
            return new Result(Stage.STRUCTURE, "NOT_OBJECT");
        }

        // Cấu trúc: các khóa bắt buộc là chuỗi.
        for (String key : REQUIRED) {
            if (!payload.containsKey(key)) {
                return new Result(Stage.STRUCTURE,
                    "MISSING_KEY:" + key);
            }
            if (!(payload.get(key) instanceof String)) {
                return new Result(Stage.STRUCTURE,
                    "WRONG_TYPE:" + key);
            }
        }

        Object customerRaw = payload.get("customer_id");
        if (customerRaw != null && !(customerRaw instanceof String)) {
            return new Result(Stage.STRUCTURE,
                "WRONG_TYPE:customer_id");
        }

        String orderId = (String) payload.get("order_id");
        String amountRaw = (String) payload.get("amount_vnd");
        String currency = (String) payload.get("currency");
        String status = (String) payload.get("status");

        // Biểu diễn: chỉ kiểm tra khi đúng cấu trúc.
        if (!ORDER_ID.matcher(orderId).matches()) {
            return new Result(Stage.REPRESENTATION,
                "INVALID_ORDER_ID_FORMAT");
        }
        if (!AMOUNT.matcher(amountRaw).matches()) {
            return new Result(Stage.REPRESENTATION,
                "UNPARSEABLE_AMOUNT");
        }
        if (!CURRENCY.matcher(currency).matches()
                || !STATUS_FORMAT.matcher(status).matches()) {
            return new Result(Stage.REPRESENTATION,
                "INVALID_CODE_FORMAT");
        }

        // Giới hạn 15 chữ số ở trên bảo đảm parseLong không tràn.
        long amount = Long.parseLong(amountRaw);

        // Nghiệp vụ: kiểm tra giá trị và quan hệ trường.
        if (amount < 0) {
            return new Result(Stage.BUSINESS, "NEGATIVE_AMOUNT");
        }
        if (!currency.equals("VND")) {
            return new Result(Stage.BUSINESS, "UNSUPPORTED_CURRENCY");
        }
        if (!Set.of("PAID", "PENDING", "CANCELLED").contains(status)) {
            return new Result(Stage.BUSINESS, "UNKNOWN_STATUS");
        }
        if (status.equals("PAID")
                && (!(customerRaw instanceof String customer)
                    || customer.isBlank())) {
            return new Result(Stage.BUSINESS,
                "PAID_ORDER_MISSING_CUSTOMER");
        }

        return new Result(Stage.PASS, "OK");
    }

    public static void main(String[] args) {
        Map<String, Object> valid = Map.of(
            "order_id", "O-101",
            "amount_vnd", "120000",
            "currency", "VND",
            "status", "PAID",
            "customer_id", "C01"
        );
        Map<String, Object> wrongRepresentation = Map.of(
            "order_id", "O-104",
            "amount_vnd", "12O000",
            "currency", "VND",
            "status", "PAID",
            "customer_id", "C04"
        );
        Map<String, Object> wrongBusiness = Map.of(
            "order_id", "O-105",
            "amount_vnd", "-500",
            "currency", "VND",
            "status", "PAID",
            "customer_id", "C05"
        );

        // HashMap cho phép giữ null trong trường tùy chọn.
        Map<String, Object> missingCustomer = new HashMap<>(Map.of(
            "order_id", "O-107",
            "amount_vnd", "120000",
            "currency", "VND",
            "status", "PAID"
        ));
        missingCustomer.put("customer_id", null);

        System.out.println(assess(valid));
        System.out.println(assess(wrongRepresentation));
        System.out.println(assess(wrongBusiness));
        System.out.println(assess(missingCustomer));
    }
}
~~~

Đầu ra mong đợi có dạng:

~~~text
Result[stage=PASS, reason=OK]
Result[stage=REPRESENTATION, reason=UNPARSEABLE_AMOUNT]
Result[stage=BUSINESS, reason=NEGATIVE_AMOUNT]
Result[stage=BUSINESS, reason=PAID_ORDER_MISSING_CUSTOMER]
~~~

Ví dụ Java trả về **lỗi đầu tiên** để đơn giản hóa phân luồng. Trong hệ thống thật, nên trả thêm danh sách **RuleResult** để ghi nhiều vi phạm độc lập, nhưng luôn giữ trạng thái **SKIPPED_DEPENDENCY** cho kiểm tra chưa thể thực hiện. Việc phát hiện duplicate hoặc đối chiếu chứng từ phải đặt ở bước **tập hợp nhiều bản ghi / nhiều nguồn** sau khi có giá trị parse đáng tin cậy.

Cũng cần bảo đảm JSON parser giữ đúng phân biệt giữa **number** và **string**; không tự chuyển mọi trường sang String trước khi kiểm tra cấu trúc, vì làm vậy sẽ mất thông tin về lỗi kiểu JSON gốc.

## 11. Xử lý lỗi theo tầng trong pipeline

Một kiến trúc xử lý có thể gồm:

~~~mermaid
flowchart TD
    A["Raw event: lưu nguyên bản và metadata"] --> B{"Cấu trúc đúng contract?"}
    B -- "Không" --> S["Schema quarantine: bổ sung khóa, sửa loại dữ liệu"]
    B -- "Có" --> C{"Biểu diễn parse được?"}
    C -- "Không" --> P["Parse quarantine: kiểm tra format, encoding, locale"]
    C -- "Có" --> D["Tạo typed/normalized record"]
    D --> E{"Đạt quy tắc nghiệp vụ?"}
    E -- "Không" --> N["Business review: đối chiếu và quyết định sửa/loại"]
    E -- "Có" --> F["Chấp nhận, đánh giá thêm đa bản ghi/đa nguồn"]
    S --> R["Lưu rule_result và mã lý do"]
    P --> R
    N --> R
    F --> R
    R --> M["Tổng hợp số liệu, giám sát, phản hồi nguồn"]
~~~

| Tầng lỗi | Hành động ưu tiên | Người có thể chịu trách nhiệm | Có nên tự sửa? |
|---|---|---|---|
| **Cấu trúc** | Giữ raw event, xác minh schema version, kiểm tra producer/connector | Nhóm sở hữu nguồn hoặc hợp đồng API | Chỉ khi có mapping/version migration được phê duyệt |
| **Biểu diễn** | Lưu nguyên giá trị, kiểm tra parser/locale/encoding; chuẩn hóa theo chính sách | Nhóm tích hợp, kỹ sư dữ liệu | Có thể, nếu phép chuyển đổi xác định và có audit |
| **Nghiệp vụ** | Đối chiếu nghiệp vụ, chứng từ, trường liên quan và thời điểm hiệu lực | Chủ dữ liệu hoặc bộ phận nghiệp vụ | Không tự thay giá trị thực tế chỉ để vượt qua quy tắc |

Bản ghi chưa được chấp nhận có thể được đưa vào **quarantine / dead-letter queue**, đồng thời tạo bản ghi kiểm tra để theo dõi. Không nhất thiết phải dừng **toàn bộ** pipeline: mức dừng phụ thuộc độ nghiêm trọng, tính giao dịch và hợp đồng với hệ thống tiêu thụ.

**Ví dụ an toàn:** đơn thanh toán có số tiền không parse được không nên đi vào xử lý tiền thật; bản ghi lỗi phải được cách ly và có mã nguyên nhân. **Ví dụ có thể tiếp tục:** một sự kiện phân tích thiếu trường tùy chọn có thể được chấp nhận với trạng thái thiếu rõ ràng nếu hợp đồng cho phép.

Sau khi sửa, nên **replay có kiểm soát** từ sự kiện gốc, dùng mã sự kiện/idempotency key để tránh tạo giao dịch lặp, và lưu version của dữ liệu đã sửa. Tránh việc xử lý lại sự kiện lỗi khiến chỉ số uniqueness bị tăng giả do duplicate.

## 12. Ghi kết quả kiểm tra để truy vết và tính chỉ số

Một bản ghi kiểm tra có thể gồm:

| Trường | Mục đích |
|---|---|
| **run_id, event_id, source_system, schema_version** | Xác định lần chạy, sự kiện và hợp đồng nguồn |
| **rule_id, rule_version, layer** | Tầng và phiên bản điều kiện kiểm tra |
| **outcome, reason_code** | PASS/FAIL/UNKNOWN/NOT_APPLICABLE/SKIPPED_DEPENDENCY và lý do |
| **raw_value_ref, normalized_value_ref** | Tham chiếu đến dữ liệu gốc/sau chuẩn hóa, tránh lộ dữ liệu nhạy cảm |
| **event_at, ingested_at, evaluated_at** | Các mốc phục vụ truy vết và điều kiện thời gian |
| **reference_version, evidence_ref** | Phiên bản dữ liệu tham chiếu khi đối chiếu nghiệp vụ |
| **severity, owner, action, fixed_version** | Mức độ, người xử lý, phương án sửa và dữ liệu sau sửa |

Có thể giám sát ít nhất bốn nhóm chỉ số:

1. **Structure failure rate:** số bản ghi lỗi cấu trúc / tổng số bản ghi phải tuân thủ schema.
2. **Representation failure rate:** số bản ghi lỗi biểu diễn / số bản ghi có đủ cấu trúc cần thiết để kiểm tra biểu diễn.
3. **Business failure rate:** số bản ghi lỗi nghiệp vụ / số bản ghi đã parse và đủ điều kiện kiểm tra nghiệp vụ.
4. **End-to-end accepted rate:** số sự kiện qua toàn bộ điều kiện bắt buộc / tổng sự kiện thuộc phạm vi.

Báo **cỡ mẫu và độ phủ** cho từng tầng. Với một nguồn ít sự kiện, tỷ lệ 50% có thể chỉ là một lỗi trên hai bản ghi; với nguồn lớn, 0,1% cũng có thể tương đương hàng nghìn bản ghi lỗi.

Để xây dashboard vận hành, có thể phân nhóm theo **source_system, schema_version, rule_id, service, ngày nghiệp vụ và trạng thái chốt kỳ**. Sự gia tăng đột ngột STR-002 sau khi nguồn triển khai bản mới gợi ý lỗi **hợp đồng tích hợp**; tăng REP-002 sau thay đổi locale gợi ý lỗi **biểu diễn số**; tăng BUS-001 sau thay đổi chính sách giá cần xác minh nghiệp vụ và phiên bản quy tắc.

**Lưu ý thời gian:** cùng một cửa sổ event time có thể nhận thêm dữ liệu đến muộn; khi xuất kết quả FINAL, lưu **window_start/end, evaluated_at, timezone, source_snapshot_id**. Không dùng hai ảnh chụp khác nhau rồi kết luận tỷ lệ đã thay đổi chỉ vì chất lượng nguồn xấu đi.

## 13. Những cách phân loại dễ sai

| Kết luận vội | Vấn đề | Cách phân loại/đo hợp lý |
|---|---|---|
| “Không parse được nên số tiền âm” | Chưa có số để so sánh | Lỗi biểu diễn; kiểm tra số âm **chưa thể đánh giá** |
| “Trường không có nghĩa là parser lỗi” | Parser không thể xử lý trường chưa tồn tại | Kiểm tra sự hiện diện trong schema và tính đầy đủ trước |
| “Giá trị là chuỗi số, vậy đã đúng nghiệp vụ” | Số có thể âm, quá hạn, sai đơn vị hoặc sai thực tế | Parse trước, rồi áp quy tắc nghiệp vụ và nguồn đối chiếu |
| “Có đủ các trường thì bản ghi chính xác” | Đủ trường không chứng minh đúng với chứng từ | Đo completeness riêng, accuracy cần nguồn chuẩn |
| “Regex kiểm tra được ngày thật” | Chuỗi 2026-02-30 có thể đúng mẫu nhưng không tồn tại | Parser ngày với kiểm tra lịch nghiêm ngặt |
| “Không chạy rule nghĩa là PASS” | Đầu vào có thể lỗi ở tầng trước | Ghi SKIPPED_DEPENDENCY/UNKNOWN |
| “Mỗi bản ghi riêng đều đúng nên không trùng” | Uniqueness là điều kiện trên tập bản ghi | So khớp khóa trong phạm vi lịch sử đã định |
| “Sửa chuỗi nào cũng làm sạch dữ liệu” | Chuẩn hóa có thể làm đổi ý nghĩa | Chỉ áp dụng mapping có kiểm chứng và giữ raw |

Đặc biệt, **lỗi biểu diễn** và **lỗi nghiệp vụ** có thể cùng biểu hiện dưới tên “invalid value” trong một hệ thống cũ. Để cải thiện data quality, cần tách chúng thành các mã lỗi khác nhau; nếu không, tỷ lệ lỗi tổng không cho biết nên sửa producer, parser hay chính sách nghiệp vụ.

## 14. Bài tập phân loại và thiết kế quy tắc

Vẫn dùng contract JSON của mục 3. Với mỗi tình huống dưới đây, hãy xác định **tầng lỗi đầu tiên**, nêu quy tắc nào bị vi phạm, và cho biết có thể tiếp tục chấm các quy tắc về amount_vnd hay không.

1. Payload là JSON array chứa một đơn hàng thay vì JSON object.
2. Payload là object nhưng thiếu khóa currency.
3. amount_vnd là chuỗi **"1.200.000"**, trong khi hợp đồng chỉ cho phép chuỗi chữ số và dấu trừ.
4. amount_vnd là chuỗi **"-900"**, currency = "VND", status = "PAID" và customer_id = "C99".
5. currency = **"EUR"** và amount_vnd = "1000"; các trường khác đúng hợp đồng.
6. status = **"PAID"**, customer_id là chuỗi rỗng, amount_vnd = "1000".
7. Hai bản ghi riêng lẻ đều hợp lệ nhưng cùng order_id = "O-200" xuất hiện trong hai ngày khác nhau; contract yêu cầu order_id duy nhất toàn cục.
8. amount_vnd = "120000", nhưng chứng từ đã xác minh ở cùng giao dịch ghi **150000**; mọi quy tắc miền/định dạng đều đạt.
9. Một bản ghi có amount_vnd = "12O000" và currency = "EUR". Có được báo đồng thời hai lỗi không? Những rule nào không thể chấm?

### Gợi ý đáp án

1. **STRUCTURE:** loại payload không đúng; chưa đủ điều kiện parse trường con nếu chưa xử lý container theo contract.
2. **STRUCTURE:** thiếu khóa bắt buộc currency. Có thể phân tích riêng amount nếu hợp lệ, nhưng bản ghi tổng vẫn không đạt schema.
3. **REPRESENTATION:** chuỗi không đúng grammar; không được tự hiểu dấu chấm là phân cách hàng nghìn nếu hợp đồng không cho phép.
4. **BUSINESS:** parse được số âm, vi phạm amount_vnd >= 0.
5. **BUSINESS:** EUR đúng biểu diễn mã ba chữ cái nhưng sai tập tiền tệ được phép.
6. **BUSINESS:** yêu cầu mã khách hàng khi PAID; khóa tùy chọn có mặt với string rỗng không làm sai cấu trúc.
7. **BUSINESS ở cấp tập dữ liệu / uniqueness:** phải đối chiếu trên toàn lịch sử, không chỉ một ngày.
8. **Accuracy không đạt** sau đối chiếu tham chiếu tin cậy; đây là phép kiểm tra nghiệp vụ dựa trên chứng cứ, không thể phát hiện từ schema hay regex.
9. **Có thể báo hai tín hiệu độc lập:** REP-002 FAIL do amount không parse được; BUS-002 FAIL do currency EUR ngoài tập chấp nhận nếu currency đã qua biểu diễn. **BUS-001 về giá trị số âm hoặc không âm** phải ghi UNKNOWN/SKIPPED_DEPENDENCY vì chưa parse được amount. Nếu chỉ xuất một primary_stage, ưu tiên REPRESENTATION và lưu thêm lỗi currency trong danh sách rule chi tiết.

## 15. Ghi nhớ

- **Cấu trúc** xác định dữ liệu **có hình dạng và kiểu đúng hợp đồng**.
- **Biểu diễn** xác định dữ liệu **có thể giải mã, parse hoặc chuẩn hóa một cách đáng tin cậy**.
- **Nghiệp vụ** xác định giá trị đã hiểu **có tuân thủ điều kiện của lĩnh vực và quan hệ giữa các trường**.
- Quy tắc **phụ thuộc vào tầng trước** cần được đánh dấu chưa thể thực hiện khi đầu vào chưa hợp lệ. Đếm số lỗi theo tầng với **mẫu số rõ ràng**, giữ cả lý do và phiên bản rule.
- **Chất lượng dữ liệu** còn gồm accuracy với chứng cứ bên ngoài, consistency liên nguồn, uniqueness trên tập dữ liệu và timeliness theo thời gian. Phân tầng kiểm tra giúp các chiều đó được đo đúng và xử lý có trách nhiệm.

Trong DATA_QUALITY, một pipeline tốt không chỉ từ chối dữ liệu sai mà còn **giải thích được dữ liệu sai ở đâu, vì sao, ai cần sửa và sửa như thế nào**. Thiết kế quy tắc cấu trúc → biểu diễn → nghiệp vụ, kết hợp profiling và giám sát SQL/Java, tạo nền tảng để cô lập bản ghi lỗi và cải thiện chất lượng dữ liệu một cách có thể tái lập.
