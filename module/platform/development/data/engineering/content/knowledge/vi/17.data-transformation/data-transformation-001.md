# Chuẩn hóa kiểu, định dạng, mã tham chiếu và đơn vị đo

Một cột khối lượng có thể chứa `1,250` từ hai hệ thống. Ở nguồn dùng dấu phẩy thập phân, nó có thể là 1,25. Ở nguồn dùng dấu phẩy phân nhóm hàng nghìn, nó có thể là 1250. Nếu xóa mọi dấu phẩy rồi ép kiểu, pipeline có thể chạy thành công nhưng làm giá trị sai một nghìn lần.

Chuẩn hóa dữ liệu là quá trình đưa cách biểu diễn khác nhau về một hợp đồng chung mà vẫn giữ đúng ý nghĩa. Công việc này bao gồm kiểu dữ liệu, định dạng, danh tính và đơn vị; nó cần kiểm tra ngữ cảnh trước khi chuyển đổi. Trong kho dữ liệu và lakehouse, tầng chuẩn hóa tốt giúp các phép join, tổng hợp, kiểm tra chất lượng và replay dùng cùng một cách hiểu.

Sau bài học, bạn có thể:

- Chọn kiểu dữ liệu theo ý nghĩa thay vì theo hình dạng ký tự.
- Phân tích số và thời gian theo quy ước nguồn xác định.
- Ánh xạ mã tham chiếu có phạm vi và phiên bản hiệu lực.
- Đổi đơn vị với quy tắc scale/offset và độ chính xác rõ ràng.
- Giữ raw, lỗi, mapping và lineage đủ để giải thích hoặc tính lại kết quả.

## 1. Chuẩn hóa không chỉ là ép kiểu

Bốn lớp cần phân biệt:

| Lớp | Ví dụ | Câu hỏi chính |
| --- | --- | --- |
| Kiểu | String, integer, decimal, timestamp | Giá trị thuộc miền nào và cần chính xác đến đâu? |
| Định dạng | `1.250,50`, `2026-11-12T08:00:00+07:00` | Chuỗi được giải mã theo quy ước nào? |
| Mã tham chiếu | `A-01` ở nguồn A, `A01` ở nguồn B | Hai mã có cùng chỉ một thực thể không? |
| Đơn vị đo | g, kg, °C, °F | Con số biểu thị đại lượng gì và phải đổi ra sao? |

Chuyển `"0012"` thành integer 12 có thể đúng nếu đó là số lượng. Nó có thể sai nếu đó là mã thiết bị và số 0 đầu là một phần danh tính.

Tương tự, hai chuỗi có thể cùng ép được thành decimal nhưng dùng đơn vị khác nhau. Một cột `value=100` không đủ cho người dùng nếu không biết nó là 100 g, 100 kg hay 100 sản phẩm.

### 1.1 Viết hợp đồng đầu ra trước

Một hợp đồng chuẩn hóa khối lượng có thể là:

```text
Grain: một lần đo của một thiết bị tại nguồn.
measurement_id: định danh string ổn định trong phạm vi nguồn.
device_id: string, giữ số 0 đầu.
product_id: mã chuẩn từ bảng ánh xạ theo nguồn và event time.
measured_at: một thời điểm xác định, chuẩn biểu diễn UTC.
mass_kg: decimal, đơn vị kilogram, lớn hơn 0.
mass_kg_unrounded: giá trị chuyển đổi trước làm tròn nếu cần audit.
quality_status: VALID hoặc trạng thái lỗi rõ ràng.
raw_reference: vị trí raw bất biến.
normalization_version và reference_version: truy vết quy tắc.
```

Chọn đơn vị kg và scale ở đây là quyết định của ví dụ, không phải yêu cầu chung cho mọi tập dữ liệu. Cần chọn theo độ lớn, độ phân giải và cách dùng thực tế.

### 1.2 Giữ giá trị nguồn để có thể sửa quy tắc

Một cấu trúc hữu ích gồm:

```mermaid
flowchart LR
    S[Nguồn và profile định dạng] --> R[Raw giữ nguyên]
    R --> P[Phân tích và kiểm tra kiểu]
    P --> M[Ánh xạ mã tham chiếu]
    M --> U[Chuyển đơn vị và kiểm tra miền]
    U --> C[Tập chuẩn dùng cho phân tích]
    P --> Q[Lỗi có reason code và raw reference]
    M --> Q
    U --> Q
    V[Phiên bản quy tắc và mapping] --> P
    V --> M
    V --> U
```

Không sửa tại chỗ raw rồi mất khả năng biết nguồn đã gửi gì. Khi một quy tắc locale sai được phát hiện, raw và phiên bản biến đổi cho phép tính lại tập bị ảnh hưởng.

Giữ raw không có nghĩa sao chép mọi dữ liệu nhạy cảm sang mọi bảng lỗi. Có thể lưu tham chiếu và phân quyền truy cập theo mục đích.

## 2. Chọn kiểu theo ngữ nghĩa và miền giá trị

| Dữ liệu | Lựa chọn thường phù hợp | Cạm bẫy |
| --- | --- | --- |
| Mã thiết bị, mã sản phẩm nguồn | String có quy tắc danh tính | Mất số 0 đầu khi cast integer |
| Số lượng nguyên | Integer/bigint theo miền | Overflow hoặc chấp nhận phần lẻ rồi cắt |
| Đại lượng cần thập phân chính xác | Decimal/numeric với precision/scale phù hợp | Làm tròn quá sớm hoặc vượt miền |
| Đo lường/xử lý số gần đúng | Floating point khi chấp nhận sai số | So sánh bằng tuyệt đối hoặc cộng sai kỳ vọng |
| Ngày nghiệp vụ | Date | Tự gắn giờ/múi giờ không có trong nguồn |
| Thời điểm thực tế | Timestamp/instant có quy tắc timezone | Diễn giải chuỗi local theo timezone của máy |
| Thời gian theo lịch địa phương | Local datetime kèm zone/quy tắc | Chỉ lưu UTC rồi mất ý nghĩa lịch lặp |
| Boolean | Boolean sau mapping tường minh | Mọi chuỗi không rỗng bị coi là true |

PostgreSQL phân biệt numeric/decimal chính xác với real/double precision gần đúng. Precision là tổng chữ số; scale là phần chữ số thập phân. Cột có scale khai báo có thể làm tròn giá trị khi lưu. Xem [PostgreSQL: numeric types](https://www.postgresql.org/docs/current/datatype-numeric.html).

Đây là ví dụ về một engine. Spark, kho dữ liệu hoặc thư viện khác có giới hạn precision, quy tắc overflow và chế độ cast riêng. Hợp đồng phải ghi cả kiểu logic lẫn cách nó được triển khai trong công cụ đang dùng.

### 2.1 Integer không phải cách “làm sạch” số lượng

Nếu count nguồn là `"3.7"` mà hợp đồng chỉ cho số nguyên, cần báo lỗi hoặc một quy tắc nghiệp vụ rõ. Không tự cắt thành 3 rồi gọi đó là chuẩn hóa.

Tương tự, mã `"0007"` và `"7"` có thể khác nhau. Việc cả hai chuyển thành integer 7 không chứng minh chúng cùng thực thể.

### 2.2 Null, rỗng, zero và parse error

| Giá trị/tình huống | Ý nghĩa có thể có |
| --- | --- |
| Null thật | Không cung cấp/chưa biết, theo hợp đồng |
| Chuỗi rỗng | Không có nội dung; có thể là missing hoặc lỗi |
| `"N/A"` | Mã biểu diễn thiếu nếu nguồn quy định |
| `"0"` | Giá trị số 0 thật |
| Chuỗi sai cú pháp | Không phân tích được, khác với thiếu |
| Ngoài miền hợp lệ | Phân tích được nhưng không được chấp nhận |
| Không có mapping | Giá trị nguồn có nhưng chưa liên kết được mã chuẩn |

Nếu dùng safe cast trả null cho mọi lỗi, vẫn cần giữ trạng thái parse. Nếu không, người dùng không biết mass null là nguồn không gửi hay pipeline không đọc được `"1.2.3"`.

Không dùng `COALESCE(parsed_mass,0)` để biến mọi lỗi thành zero. Nó làm tổng thấp đi và khiến pipeline trông như không có lỗi.

### 2.3 Ràng buộc kiểu chưa đủ

Một decimal có thể chứa khối lượng -5. Cấu trúc đúng nhưng miền nghiệp vụ sai nếu cột là khối lượng vật thể.

Nên tách kiểm tra:

```text
Cú pháp → Kiểu/miền biểu diễn → Đơn vị/đại lượng → Miền nghiệp vụ
```

Ví dụ, `"12.5"` đọc được thành decimal. Nhưng nếu unit là một mã thể tích, nó không thuộc cột mass_kg. Nếu unit đúng kg nhưng giá trị vượt ngưỡng thiết bị đo, cần cảnh báo hoặc cách ly theo hợp đồng.

Ngưỡng thiết bị là dữ kiện nghiệp vụ phải được cung cấp và có phiên bản. Không tự đặt một ngưỡng toàn hệ thống chỉ dựa trên vài dòng mẫu.

## 3. Phân tích định dạng theo profile nguồn

### 3.1 Profile là metadata có chủ sở hữu

Không đoán locale độc lập cho mỗi ô từ dấu chấm/phẩy. Một profile có thể ghi:

```yaml
source_id: scale_a
profile_version: 1
encoding: UTF-8
decimal_separator: ","
grouping_separator: forbidden
mass_fraction_digits_max: 6
timestamp_input: ISO-8601-with-explicit-offset
product_code_normalization: trim-ASCII-space-then-uppercase-ASCII
device_id_normalization: preserve
```

Đây là đặc tả minh họa, không phải cấu hình sẵn dùng của một connector.

Một nguồn khác có thể dùng decimal dot và dấu phẩy hàng nghìn. Profile cần được gắn với nguồn hoặc phiên bản feed, không lấy từ một trường tự do mà bất kỳ record nào cũng có thể đổi tùy ý.

### 3.2 Vì sao không xóa mọi dấu phân cách?

| Token | Profile | Cách đọc |
| --- | --- | --- |
| `1,250` | Decimal comma, không grouping | 1.250 |
| `1,250` | Decimal dot, comma grouping hợp lệ | 1250 |
| `1.250,50` | Dot grouping, comma decimal | 1250.50 |
| `1,250.50` | Comma grouping, dot decimal | 1250.50 |
| `1,25,0` | Không khớp profile cho phép | Lỗi định dạng |

Chỉ được xóa grouping separator sau khi kiểm tra vị trí grouping. Nếu xóa mọi dấu phẩy trong `1,25,0`, nó thành 1250 và che một bản ghi sai.

Tương tự, không tự thay cả dấu chấm lẫn phẩy theo một heuristic “dấu cuối là thập phân” nếu nguồn chưa cam kết. Heuristic có thể dùng trong khảo sát dữ liệu với mức tin cậy được công bố, nhưng không nên âm thầm trở thành quy tắc sản xuất.

### 3.3 Encoding và ký tự trắng

Dữ liệu có thể chứa space ASCII, non-breaking space, dấu trừ Unicode hoặc chữ số của hệ chữ khác. Hàm trim mặc định của engine chưa chắc xử lý toàn bộ như nhau.

Quy định rõ bộ ký tự được chấp nhận. Nếu một nguồn chỉ được gửi chữ số ASCII và dấu phân cách xác định, những ký tự khác cần được báo hoặc đưa qua mapping đã phê duyệt. Không bỏ mọi ký tự “trông lạ” rồi kỳ vọng số còn lại đúng.

Text phải được giải mã với encoding nguồn đã biết trước các bước làm sạch. Dấu tiếng Việt bị lỗi do giải mã sai không được sửa bằng cách bỏ dấu.

### 3.4 Unicode normalization không phải hợp nhất danh tính tùy ý

Một chữ có thể có nhiều chuỗi code point tương đương về mặt canonical, chẳng hạn ký tự ghép sẵn và chữ kèm dấu kết hợp. Unicode có các dạng chuẩn hóa như NFC và NFKC; compatibility normalization có thể làm mất một số phân biệt biểu diễn. Xem [Unicode UAX #15: normalization forms](https://www.unicode.org/reports/tr15/).

Có thể chọn NFC cho một nhóm text cần so sánh theo canonical equivalence. Nhưng điều đó không cho phép:

- Bỏ dấu tên người để làm khóa duy nhất.
- Xóa mọi khoảng trắng trong mã.
- Đổi hoa/thường mọi định danh mà không có hợp đồng.
- Dùng similarity để tự gộp hai nhà cung cấp khác nhau.

Chuẩn hóa biểu diễn và xác định “cùng một thực thể” là hai nhiệm vụ liên quan nhưng khác nhau.

## 4. Chuẩn hóa thời gian mà không làm đổi thời điểm

### 4.1 Một thời điểm, nhiều biểu diễn

Hai chuỗi sau biểu diễn cùng thời điểm:

```text
2026-11-12T08:00:00+07:00
2026-11-12T01:00:00Z
```

Chuyển về UTC thay cách biểu diễn, không dịch sự kiện thêm bảy giờ. Đừng xóa hậu tố offset trước rồi cast chuỗi local như UTC.

Trong PostgreSQL, timestamptz xử lý thời điểm với chuyển đổi timezone và hiển thị theo timezone session; nó không giữ nguyên tên zone gốc như một thuộc tính riêng. Thứ tự ngày/tháng của một số input còn chịu DateStyle. Xem [PostgreSQL: date/time types](https://www.postgresql.org/docs/current/datatype-datetime.html).

Nếu cần giải thích biểu diễn nguồn hoặc lịch địa phương, lưu raw timestamp và zone/offset nguồn riêng.

### 4.2 Chuỗi local thiếu timezone

`2026-11-12 08:00:00` chưa tự xác định một instant. Cần profile nguồn nói timezone nào được áp dụng.

Với vùng có chuyển giờ mùa hè, một giờ local có thể không tồn tại hoặc lặp hai lần. Chính sách cần giải quyết bằng offset, thông tin nguồn hoặc cách ly; không để timezone của server âm thầm chọn hộ.

Một số loại thời gian không nên chuyển thành instant tùy tiện:

- Ngày sinh chỉ là date.
- “Mở cửa lúc 08:00 hằng ngày” là giờ lịch địa phương.
- “Thời điểm thiết bị đo” là instant nếu nguồn cung cấp đủ ngữ cảnh.
- “Tháng báo cáo” có lịch và timezone nghiệp vụ riêng.

### 4.3 Parse chặt và kiểm tra lịch

Regex có thể kiểm tra hình dạng `YYYY-MM-DD` nhưng không chứng minh 2026-02-31 là một ngày hợp lệ. Cần parser có kiểm tra lịch, độ dài/phạm vi và quy tắc múi giờ.

Không tự sửa ngày sai thành ngày gần nhất. Nếu một thư viện cho phép parsing linh hoạt, phải kiểm tra chế độ và kết quả thực tế bằng dữ liệu biên.

Epoch timestamp cũng cần đơn vị và phạm vi: giây, mili giây, micro giây không thể dùng lẫn. Không chọn đơn vị chỉ vì một giá trị có mười hay mười ba chữ số nếu nguồn chưa có hợp đồng.

## 5. Chuẩn hóa mã tham chiếu có phạm vi và lịch sử

Mã tham chiếu nối biểu diễn nguồn với thực thể chuẩn. Công việc này cần bảng ánh xạ có chủ sở hữu, không chỉ một hàm replace.

### 5.1 Mã nguồn không phải mã chuẩn

Giả sử:

```text
scale_a: " a-01 " → A-01 → P100
scale_b: "A01"    → A01  → P100
```

Bước thứ nhất là chuẩn hóa biểu diễn theo hợp đồng từng nguồn. Bước thứ hai là ánh xạ danh tính đã được xác nhận.

Không tự xóa mọi dấu gạch ngang để kết luận A-01 và A01 là một sản phẩm. Ở một nguồn khác, chúng có thể là hai mã khác nhau.

Khóa mapping thường cần:

```text
source_system + code_system + normalized_source_code + thời gian hiệu lực
```

Nếu mã chỉ duy nhất trong tenant hoặc nhà cung cấp, bổ sung phạm vi đó. Không join theo mỗi raw_code rồi ngầm gộp nhiều hệ thống.

### 5.2 Mapping có hiệu lực theo thời gian

Ví dụ bảng mapping:

| Nguồn | Mã đã chuẩn hóa | Product chuẩn | valid_from UTC | valid_to UTC |
| --- | --- | --- | --- | --- |
| scale_a | A-01 | P100 | 2026-01-01 00:00 | 2026-12-01 00:00 |
| scale_a | A-01 | P300 | 2026-12-01 00:00 | Chưa có điểm kết thúc |
| scale_b | A01 | P100 | 2026-01-01 00:00 | Chưa có điểm kết thúc |
| scale_b | B02 | P200 | 2026-01-01 00:00 | Chưa có điểm kết thúc |

Dùng khoảng hiệu lực `[valid_from, valid_to)`. Một phép đo tháng 11 từ scale_a/A-01 gắn P100; phép đo từ 2026-12-01 gắn P300.

Nếu replay dữ liệu tháng 11 bằng mapping “mới nhất hiện nay”, nó có thể bị gắn P300 sai. Lưu mapping release/version và dùng event time theo hợp đồng.

### 5.3 Không để join làm nhân dòng

Một phép đo được thiết kế n:1 với mapping. Nếu hai khoảng của cùng nguồn/mã chồng nhau, nó có thể tạo hai dòng chuẩn và nhân tổng khối lượng.

Cần kiểm tra:

- Mỗi mã có tối đa một mapping phù hợp tại event time.
- Khoảng hiệu lực hợp lệ và không chồng.
- Product đích tồn tại và được chấp nhận.
- Mapping không đổi ý nghĩa tại chỗ mà thiếu version.
- Record không có mapping được giữ bằng chứng.

Dùng inner join có thể làm mọi mã chưa biết biến mất. Dùng left join giúp phân loại REFERENCE_UNMAPPED. Nhưng left join không tự bảo vệ khỏi hai mapping cùng khớp; phải kiểm tra cardinality.

### 5.4 Mã lạ không được tự đổi thành mã quen

Nếu nguồn gửi ZZ mà bảng mapping chưa có, có thể cách ly hoặc giữ mã nguồn với product_id chưa xác định tùy tầng dữ liệu. Không tự chọn P100 vì nó là sản phẩm phổ biến nhất.

Một nhóm có thể dùng product UNKNOWN trong mô hình phân tích, nhưng cần phân biệt UNKNOWN với mã thật và theo dõi phạm vi chưa ánh xạ. Một hàng UNKNOWN không tự giải quyết trách nhiệm bổ sung mapping.

Sửa mapping sau đó cần xác định dữ liệu bị ảnh hưởng và tính lại. Giữ lineage từ raw_code đến mapping_version và product_id giúp giới hạn phạm vi backfill.

## 6. Chuẩn hóa đơn vị: số và đơn vị phải đi cùng nhau

### 6.1 Kiểm tra đại lượng trước khi chuyển đổi

Một cột mass chỉ nhận đơn vị khối lượng. Không đổi một số đo thể tích sang kg chỉ bằng hệ số cố định nếu chưa có mật độ và điều kiện phù hợp.

Tương tự:

- Count “thùng” sang “sản phẩm” cần quy cách đóng gói có hiệu lực.
- Tiền tệ cần mã tiền và quy tắc tỷ giá; không phải đổi đơn vị đo bằng hằng số chung.
- Áp suất tuyệt đối và áp suất dư khác điểm tham chiếu.
- Phần trăm 15% khác tỷ lệ 0.15 về biểu diễn nhưng cần cùng định nghĩa mẫu số.

Không thể quyết định đúng chỉ từ tên cột value.

### 6.2 Quy tắc nhân hệ số

Đổi gram sang kilogram:

```text
mass_kg = mass_g / 1000
1250 g = 1.25 kg
```

Đây là chuyển đổi theo hệ số. Sau đổi, phải cập nhật cả unit metadata và tên/ngữ nghĩa cột. Nếu giữ value 1.25 nhưng unit vẫn g, bước sau có thể chia thêm 1000.

Một thiết kế an toàn dùng cột đầu ra rõ:

```text
mass_raw_value: "1,250.00"
mass_raw_unit: "g"
mass_value_parsed: 1250.00
mass_kg_unrounded: 1.25000
mass_kg: 1.250000
canonical_unit: "kg"
conversion_rule_version: "mass-v1"
```

Không ghi đè raw_unit rồi mất khả năng phát hiện việc chuyển đổi lặp.

### 6.3 Nhiệt độ cần scale và offset

Một mô hình tổng quát cho một số chuyển đổi là:

```text
y = a × x + b
```

Với nhiệt độ:

```text
C = (F - 32) / 1.8
K = C + 273.15

68 °F = 20 °C = 293.15 K
```

Quan hệ này được NIST công bố trong bảng chuyển đổi nhiệt độ. Xem [NIST: temperature conversion](https://www.nist.gov/pml/owm/si-units-temperature).

Chênh lệch nhiệt độ là một đại lượng khác với nhiệt độ tuyệt đối. Chênh 18 °F tương ứng chênh 10 °C; không trừ 32 cho một khoảng chênh. Bảng quy tắc phải ghi loại đại lượng, không chỉ nhãn F/C.

Với chuyển đổi phi tuyến hoặc phụ thuộc điều kiện, không ép mọi trường hợp vào một bảng chỉ có multiplier.

### 6.4 Mã đơn vị không phải nhãn hiển thị tùy ý

UCUM hướng tới biểu đạt đơn vị rõ ràng trong trao đổi điện tử, với quy tắc ký hiệu và các biến thể phân biệt/không phân biệt hoa thường. Không trộn hai dạng tùy tiện. Xem [UCUM specification](https://ucum.org/ucum).

Trong ứng dụng, có thể nhận alias nguồn như KG rồi map rõ sang kg. Nhưng không upper-case mọi mã đơn vị: ký hiệu và tiền tố có thể phân biệt hoa thường, chẳng hạn milli và mega khác nhau.

Nên tách:

- Raw unit label nguồn đã gửi.
- Unit code chuẩn dùng trong máy.
- Nhãn trình bày cho người dùng.
- Đại lượng và công thức chuyển đổi.
- Phiên bản alias/conversion rule.

Nếu một nhãn không có trong danh sách được phép, báo UNIT_UNKNOWN thay vì đoán từ chữ đầu.

### 6.5 Độ chính xác lưu trữ không tăng độ chính xác đo

Lưu 1.250000 kg không chứng minh cân đo chính xác tới một phần triệu kg. Scale của decimal là cách biểu diễn; độ phân giải, hiệu chuẩn và độ không đảm bảo đo đến từ thiết bị/quy trình.

Giữ đủ độ chính xác tính toán, rồi làm tròn ở ranh giới đã chọn. Ghi:

- Số chữ số hoặc bước lượng tử đầu ra.
- Quy tắc tie-breaking khi làm tròn.
- Làm tròn từng record hay sau tổng hợp.
- Có giữ giá trị trước làm tròn hay không.
- Cách xử lý overflow sau làm tròn.

Ví dụ, ba giá trị 0.004 kg:

```text
Làm tròn từng dòng tới 0.01 kg:
0.00 + 0.00 + 0.00 = 0.00 kg

Cộng trước, rồi làm tròn tới 0.01 kg:
0.012 → 0.01 kg
```

Hai kết quả trả lời hai quy tắc khác nhau. Hợp đồng phải chọn, không để kiểu cột quyết định ngầm.

## 7. Ví dụ tự chứa: hai nguồn đo khối lượng

Mọi record dưới đây là giả định học tập. Chúng là sáu phép đo riêng, không phải bản sao của nhau.

### 7.1 Profile của hai nguồn

| Thuộc tính | scale_a | scale_b |
| --- | --- | --- |
| Dấu thập phân | Phẩy | Chấm |
| Grouping hàng nghìn | Không cho phép | Phẩy, nhóm 3 chữ số |
| Số chữ số nguyên tối đa | 9 | 9 |
| Số chữ số phần lẻ tối đa | 6 | 6 |
| Product code | Trim space ASCII, uppercase mã ASCII | Trim space ASCII, uppercase mã ASCII |
| Device id | String, giữ nguyên | String, giữ nguyên |
| Timestamp | ISO-8601 có offset rõ | ISO-8601 có offset rõ |

Danh sách unit alias được phép của bài:

```text
Sau trim space ASCII:
"kg" hoặc "KG" → kg
"g" hoặc "G"   → g
Nhãn khác     → UNIT_UNKNOWN
```

Đây là alias riêng của ví dụ khối lượng, không phải quy tắc upper-case mọi đơn vị.

Khối lượng đầu ra phải lớn hơn 0. Không bổ sung một ngưỡng tối đa vật lý chưa được cung cấp; giới hạn độ dài số ở profile là giới hạn biểu diễn.

### 7.2 Input raw

| Row | Nguồn | Device id | Product code raw | Mass raw | Unit raw | Measured_at raw |
| --- | --- | --- | --- | --- | --- | --- |
| R1 | scale_a | 0012 | `" a-01 "` | `1,250` | `" kg "` | 2026-11-12T08:00:00+07:00 |
| R2 | scale_b | 0012 | `A01` | `1,250.00` | `g` | 2026-11-12T01:01:00Z |
| R3 | scale_b | 12 | `B02` | `2.5` | `KG` | 2026-11-12T01:02:00Z |
| R4 | scale_a | 0012 | `A-01` | `1.2.3` | `g` | 2026-11-12T08:03:00+07:00 |
| R5 | scale_a | 0012 | `ZZ` | `500` | `g` | 2026-11-12T08:04:00+07:00 |
| R6 | scale_a | 0012 | `A-01` | Chuỗi rỗng | `kg` | 2026-11-12T08:05:00+07:00 |

Dùng bảng mapping ở mục 5.2 và một release đã chốt chứa đúng các khoảng đó.

Khóa phép đo có thể là nguồn + row_id trong fixture. Trong hệ thống thật cần measurement_id ổn định; không lấy số thứ tự hiển thị của một query làm định danh lâu dài.

### 7.3 Trình tự chuẩn hóa

1. Giữ raw và profile_version.
2. Giải mã text, kiểm tra các trường bắt buộc.
3. Parse mass theo profile nguồn; giữ trạng thái lỗi.
4. Parse measured_at thành instant, xuất UTC.
5. Chuẩn hóa product code theo quy tắc được phép.
6. Chọn mapping theo source/code/event time và kiểm tra đúng một hàng.
7. Map unit alias, kiểm tra đại lượng khối lượng.
8. Đổi sang kg, kiểm tra mass > 0.
9. Làm tròn ở ranh giới lưu đầu ra đã chọn.
10. Công bố record VALID hoặc lỗi kèm raw_reference và reason_code.

Các bước độc lập có thể được kiểm tra để thu nhiều lỗi một lần. Nếu dùng một reason chính cho UI, vẫn nên giữ danh sách lỗi chi tiết; không để lỗi đầu tiên che các vấn đề cần sửa ở nguồn.

## 8. SQL minh họa parse số có ranh giới rõ

Đoạn sau dùng cú pháp PostgreSQL, tập trung vào số và đơn vị của fixture. Nó chưa là toàn bộ pipeline mapping/time/quarantine.

Giả sử raw_mass có các cột row_id, source_system, mass_raw, unit_raw. Trim trong ví dụ chỉ bỏ space ASCII hai đầu theo profile.

```sql
WITH tokens AS (
    SELECT
        row_id,
        source_system,
        mass_raw,
        unit_raw,
        btrim(mass_raw, ' ') AS mass_token,
        btrim(unit_raw, ' ') AS unit_token
    FROM raw_mass
),
classified AS (
    SELECT *,
        CASE
            WHEN mass_token IS NULL OR mass_token = ''
                THEN 'MASS_MISSING'
            WHEN source_system = 'scale_a'
                 AND mass_token ~ '^[0-9]{1,9}(,[0-9]{1,6})?$'
                THEN 'PARSE_OK'
            WHEN source_system = 'scale_b'
                 AND mass_token ~
                 '^([0-9]{1,9}|[0-9]{1,3}(,[0-9]{3}){1,2})([.][0-9]{1,6})?$'
                THEN 'PARSE_OK'
            WHEN source_system NOT IN ('scale_a', 'scale_b')
                 OR source_system IS NULL
                THEN 'PROFILE_UNKNOWN'
            ELSE 'MASS_FORMAT_INVALID'
        END AS parse_status
    FROM tokens
),
parsed AS (
    SELECT *,
        CASE
            WHEN parse_status = 'PARSE_OK'
                 AND source_system = 'scale_a'
                THEN replace(mass_token, ',', '.')::numeric
            WHEN parse_status = 'PARSE_OK'
                 AND source_system = 'scale_b'
                THEN replace(mass_token, ',', '')::numeric
            ELSE NULL
        END AS mass_value
    FROM classified
),
converted AS (
    SELECT *,
        CASE
            WHEN unit_token IN ('kg', 'KG') THEN mass_value
            WHEN unit_token IN ('g', 'G') THEN mass_value / 1000::numeric
            ELSE NULL
        END AS mass_kg_unrounded,
        CASE
            WHEN unit_token IN ('kg', 'KG') THEN 'kg'
            WHEN unit_token IN ('g', 'G') THEN 'g'
            ELSE NULL
        END AS recognized_source_unit
    FROM parsed
)
SELECT
    row_id,
    mass_raw,
    unit_raw,
    parse_status,
    mass_value,
    recognized_source_unit,
    mass_kg_unrounded,
    CASE
        WHEN parse_status <> 'PARSE_OK' THEN parse_status
        WHEN recognized_source_unit IS NULL THEN 'UNIT_UNKNOWN'
        WHEN mass_kg_unrounded <= 0 THEN 'MASS_OUT_OF_DOMAIN'
        ELSE 'MASS_CONVERSION_OK'
    END AS mass_status
FROM converted;
```

### 8.1 Vì sao cast được đặt sau kiểm tra?

Chỉ các token hợp lệ với profile và giới hạn chữ số mới đi vào nhánh cast. Không dùng một cast vô điều kiện rồi hy vọng WHERE ở sau sẽ chặn lỗi trước; thứ tự thực thi SQL không phải thứ tự dòng văn bản.

Regex ở đây cố ý chỉ nhận tập cú pháp nhỏ: không có dấu âm, số mũ, NaN/Infinity hoặc grouping ngoài profile. Nếu nguồn cần các dạng đó, phải mở rộng hợp đồng và kiểm tra, không âm thầm thay regex cho đến khi mọi dòng cast được.

CASE giữ parse_status riêng. Null ở mass_value không tự được coi là “nguồn không có số”; nó có lý do cụ thể.

### 8.2 Chưa làm tròn trong phép đổi

Một giá trị gram có sáu chữ số phần lẻ có thể tạo kg với chín chữ số phần lẻ. Ví dụ:

```text
1.234567 g → 0.001234567 kg
```

Nếu bảng phục vụ chọn numeric(18,6), giá trị trên làm tròn thành 0.001235 kg theo quy tắc phù hợp của engine. Có thể giữ mass_kg_unrounded hoặc raw để truy vết phần bị làm tròn.

Với phạm vi cú pháp của SQL, độ lớn sau đổi g/kg nằm trong miền numeric(18,6), nhưng vẫn phải kiểm tra miền nghiệp vụ và chính sách làm tròn. Thay đổi profile hoặc thêm đơn vị khác có thể làm giả định này không còn đúng.

Ngoài overflow, cần kiểm tra sau làm tròn: một mass dương rất nhỏ có thể thành 0 ở scale đầu ra. Nếu hợp đồng đòi mass_kg > 0, chọn độ phân giải phù hợp hoặc báo giá trị dưới độ phân giải; không âm thầm công bố zero. MASS_CONVERSION_OK của SQL chỉ xác nhận bước đổi, chưa phải trạng thái VALID cuối của record.

### 8.3 Hoàn thiện phần mapping và thời gian

Sau khi measured_at đã parse hợp lệ thành measured_at_utc, join khái niệm:

```sql
SELECT
    m.row_id,
    m.source_system,
    m.product_code_normalized,
    p.product_id,
    p.mapping_version
FROM parsed_measurements m
LEFT JOIN product_code_map p
  ON m.source_system = p.source_system
 AND m.product_code_normalized = p.source_code
 AND m.measured_at_utc >= p.valid_from
 AND (p.valid_to IS NULL OR m.measured_at_utc < p.valid_to);
```

Phải kiểm tra số mapping khớp mỗi row trước khi công bố. Không dùng DISTINCT để che fan-out.

SQL này giả định timestamp đã được parser lịch/timezone kiểm chứng. Nó không khẳng định một regex số có thể xác thực timestamp, và không cung cấp một safe-cast thời gian dùng chung cho mọi engine.

## 9. Kết quả mẫu và cách công bố lỗi

Với sáu record ở mục 7, bảng chuẩn có ba record VALID. Các dòng chưa đạt vẫn được giữ ở raw cùng bằng chứng lỗi.

| Row | Parse mass | Khối lượng kg trước làm tròn | Product chuẩn | Thời điểm UTC | Trạng thái cuối |
| --- | --- | --- | --- | --- | --- |
| R1 | 1.250 | 1.25 | P100 | 2026-11-12 01:00:00Z | VALID |
| R2 | 1250.00 | 1.25 | P100 | 2026-11-12 01:01:00Z | VALID |
| R3 | 2.5 | 2.5 | P200 | 2026-11-12 01:02:00Z | VALID |
| R4 | Không parse | Không có | P100 có thể xác định độc lập | 2026-11-12 01:03:00Z | MASS_FORMAT_INVALID |
| R5 | 500 | 0.5 | Chưa có | 2026-11-12 01:04:00Z | REFERENCE_UNMAPPED |
| R6 | Thiếu | Không có | P100 có thể xác định độc lập | 2026-11-12 01:05:00Z | MASS_MISSING |

Các thuộc tính đọc được ở dòng lỗi không biến cả dòng thành hợp lệ. Tùy cách tổ chức tầng, có thể giữ kết quả từng trường trong một bảng kiểm tra, nhưng chỉ công bố curated record khi các điều kiện bắt buộc đạt.

### 9.1 Tổng và grain của kết quả

Chỉ cộng ba phép đo hợp lệ:

```text
P100: 1.25 + 1.25 = 2.50 kg
P200: 2.50 kg
Tổng curated: 5.00 kg
```

R1 và R2 là hai phép đo độc lập đã được đề xác định. Việc cùng product_id và cùng mass không làm chúng thành duplicate. Chuẩn hóa không được tự khử trùng theo mọi cột giá trị.

R5 đã đổi được 0.5 kg nhưng chưa ánh xạ được product. Không được cộng nó vào P100 để tổng trông đầy đủ hơn. Có thể báo riêng “khối lượng đã parse/convert nhưng chưa gán sản phẩm” theo một chỉ số chất lượng có ngữ nghĩa rõ.

### 9.2 Đối soát số dòng và tính duy nhất

Với phân loại chính của fixture:

```text
6 input records
= 3 VALID
+ 1 MASS_FORMAT_INVALID
+ 1 REFERENCE_UNMAPPED
+ 1 MASS_MISSING
```

Đây là quan hệ trên record, không phải trên số lượng reason code. Một record có nhiều lỗi có thể tạo nhiều mục lỗi; không cộng mọi mục lỗi rồi đòi bằng số input.

Cần kiểm tra rằng mỗi input có một kết quả xử lý chính, mỗi record VALID có đúng một dòng chuẩn và không bị nhân bởi mapping join. Đồng thời, một record bị retry không được tạo thêm phép đo logic nếu nó giữ cùng định danh.

### 9.3 Lỗi có trạng thái xử lý, không chỉ một chuỗi text

Một dòng lỗi hữu ích:

```text
raw_reference
source_system và profile_version
measurement_id/row_id
field_name
reason_code
raw_value_reference
normalization_version
mapping_release nếu liên quan
first_seen_at và run_id
resolution_status
resolved_output_reference
```

Lý do nên phân biệt ít nhất:

- FIELD_MISSING.
- FORMAT_INVALID.
- PROFILE_UNKNOWN.
- OUT_OF_REPRESENTATION_RANGE.
- VALUE_OUT_OF_DOMAIN.
- UNIT_UNKNOWN hoặc UNIT_DIMENSION_MISMATCH.
- REFERENCE_UNMAPPED.
- REFERENCE_AMBIGUOUS.

Tên có thể khác trong dự án. Điều quan trọng là người phụ trách biết cần sửa nguồn, profile, mapping hay miền nghiệp vụ.

### 9.4 Sửa lỗi rồi tính lại

R5 có thể được xử lý khi mapping ZZ được bổ sung. Cần xác định:

- Mapping có hiệu lực tại event time của R5 không.
- Version mapping mới là gì.
- Đây là bổ sung tri thức cũ hay thay đổi danh tính từ một ngày mới.
- Record R5 sẽ thay thế dòng nào trong kết quả.
- Các tổng đã công bố có cần phiên bản mới không.

R4 không nên được “sửa” thành 123 g bằng cách bỏ dấu chấm. Nếu nguồn xác nhận giá trị đúng là 123, cần ghi correction hoặc một quy trình sửa raw/derived có lineage rõ; không viết lại lịch sử mà không có bằng chứng.

## 10. Tổ chức chuẩn hóa trong kho dữ liệu và lakehouse

### 10.1 Chia trách nhiệm theo tầng

Một cách tổ chức:

| Tầng | Trách nhiệm |
| --- | --- |
| Raw/landing | Giữ payload, vị trí nguồn và schema/profile reference |
| Staging | Parse kiểu, chuẩn tên trường, nhận diện null/lỗi theo nguồn |
| Conformed | Ánh xạ mã chuẩn, đơn vị chuẩn và ngữ nghĩa dùng chung |
| Serving/mart | Tạo chỉ số, chiều phân tích và định dạng trình bày |
| Quality/audit | Lỗi, số liệu kiểm soát, mapping/transform lineage |

Tên tầng có thể khác. Không để mỗi dashboard tự parse dấu phẩy và đổi g sang kg theo một công thức riêng.

Trong dbt, có thể dùng model staging theo nguồn và model conformed chung. Trong Spark, có thể triển khai các bước tương tự với schema và biểu thức chuyển đổi rõ ràng. Cần ánh xạ vào khả năng cast, decimal, timezone và lỗi của phiên bản công cụ đang chạy.

Bài dùng SQL để diễn đạt quy tắc; không giả định một file SQL là toàn bộ cơ chế vận hành, retry và công bố.

### 10.2 Quy tắc chuẩn hóa cần có phiên bản

Lưu metadata tối thiểu:

```text
source_profile_version
normalization_version
unit_alias_version
conversion_rule_version
reference_dataset_version
schema_version
input_snapshot/manifest
run_id và output_generation
```

Không cần lặp tất cả chuỗi dài trên từng hàng nếu có thể tham chiếu một manifest bất biến. Nhưng từ một dòng kết quả, người vận hành phải tìm được bộ quy tắc đã dùng.

Nếu mapping hoặc quy tắc unit thay đổi mà không có version, cùng raw có thể tạo hai kết quả khác nhau nhưng không giải thích được.

### 10.3 Tính lặp lại và chuyển đổi hai lần

Với cùng raw, profile và mapping release, chuẩn hóa cần cho cùng kết quả nghiệp vụ.

Một phép chuẩn hóa biểu diễn có thể được thiết kế idempotent: áp dụng lại không đổi kết quả. Tuy nhiên, phép đổi đơn vị viết như “chia value cho 1000” không idempotent nếu đầu vào đã là kg mà unit metadata còn ghi g.

Thiết kế rõ ranh giới:

```text
raw g → parsed g → canonical kg
```

Không cho bảng canonical đi lại vào cổng raw mà thiếu metadata. Có thể dùng schema/field names khác, trạng thái unit rõ và kiểm tra invariant.

Tính lặp lại còn phụ thuộc dữ liệu tham chiếu. Lookup “hiện tại” có thể làm replay khác; muốn tái hiện phải ghim release hoặc lưu phiên bản đã quan sát.

### 10.4 Thay quy tắc và backfill có kiểm soát

Ví dụ phát hiện một nguồn đã đổi dấu thập phân từ comma sang dot:

1. Xác định thời điểm hoặc feed version thực sự thay đổi.
2. Tạo profile mới, không sửa profile cũ tại chỗ.
3. Chạy trên tập raw hữu hạn vào output staging.
4. Đối soát số dòng, phân bố, tổng và khác biệt từng trường.
5. Kiểm tra mapping/unit đi kèm.
6. Công bố thế hệ mới sau khi giải thích được chênh lệch.
7. Giữ lineage và khả năng xem bản đã phát hành trước.

Không đổi profile cho toàn bộ lịch sử chỉ vì record mới thay định dạng. Một nguồn có thể đã sử dụng profile cũ đúng trong nhiều tháng.

### 10.5 Giá trị chuẩn và định dạng hiển thị

Trong bảng chuẩn, mass_kg nên là số có kiểu, measured_at là kiểu thời gian và product_id là mã. Dashboard có thể hiển thị `1,25 kg` hoặc `1.25 kg` theo ngôn ngữ người dùng.

Không lưu chuỗi `"1,25 kg"` làm cột số dùng chung rồi yêu cầu mọi consumer tự tách. Đồng thời, một API trao đổi dữ liệu cần công bố cách serialize decimal/time; kiểu trong database không tự trở thành hợp đồng wire format.

Một trình xuất CSV cần quote các trường chứa dấu phẩy đúng cách. Parse số và parse cấu trúc CSV là hai bước; locale không thay quy tắc escape/delimiter của file.

## 11. Kiểm tra chất lượng có khả năng phát hiện sai nghĩa

### 11.1 Kiểm tra từ đầu vào đến đầu ra

| Kiểm tra | Lỗi có thể phát hiện |
| --- | --- |
| Device id giữ đúng chuỗi | Mất số 0 đầu |
| Token số theo profile | Đọc nhầm dấu decimal/grouping |
| Parse status khác missing status | Safe-cast che lỗi thành null |
| Cùng instant sau đổi UTC | Bỏ offset hoặc dịch giờ hai lần |
| Mapping match_count tối đa 1 | Join nhân dòng |
| Unit dimension đúng | Đổi thể tích thành mass vô căn cứ |
| Giá trị sau đổi có đơn vị canonical | Chia/nhân sai hoặc đổi hai lần |
| Miền giá trị sau làm tròn | Số dương nhỏ thành zero hoặc vượt miền |
| Số record theo outcome | Dòng bị mất hoặc tạo thêm ngoài hợp đồng |
| Kết quả với fixture có đáp án | Nhiều bước cùng “thành công” nhưng sai nghĩa |

Một test chỉ khẳng định “cột mass_kg không null” chưa phát hiện 1250 kg thay vì 1.25 kg.

### 11.2 Các giá trị biên cần đưa vào fixture

Ngoài sáu dòng chính, có thể kiểm tra:

- `1,250` trong hai profile khác nhau.
- Grouping sai `1,25,0`.
- Device id `0012` và `12`.
- Null thật, chuỗi rỗng, `0` và token lỗi.
- Ngày không hợp lệ, timestamp thiếu timezone và offset rõ.
- Đúng điểm valid_to/valid_from của mapping.
- Unit alias đã cho phép và mã chưa biết.
- Giá trị g rất nhỏ, sau làm tròn kg có thể thành 0.
- Hai khoảng mapping chồng nhau.
- Đổi đơn vị ngược để kiểm tra công thức trong sai số cho phép.

Round-trip có thể phát hiện lỗi công thức nhưng không chứng minh nguồn dùng đúng đơn vị. Nếu raw ghi g trong khi thiết bị thực gửi kg, chuyển đi và đổi lại vẫn có thể khớp toán học mà sai ý nghĩa.

### 11.3 Đừng chỉ kiểm tra kiểu cột sau cast

Một pipeline luôn cho ra decimal vì nó thay mọi lỗi bằng 0 sẽ vượt kiểm tra type nhưng sai chất lượng.

Cần thu cả:

- Tỷ lệ parse lỗi theo source/profile.
- Tỷ lệ unit chưa biết.
- Tỷ lệ mã chưa ánh xạ hoặc ánh xạ nhiều hàng.
- Giá trị min/max/quantile theo nguồn và thiết bị.
- Tỷ lệ missing tách khỏi invalid.
- Chênh lệch tổng giữa phiên bản cũ/mới sau khi thống nhất đơn vị.
- Độ lớn sai lệch do làm tròn và số record bị ảnh hưởng.

Một thay đổi phân bố đột ngột ×1000 có thể báo nguồn đổi đơn vị hoặc parser hiểu sai grouping. Nó là tín hiệu điều tra; không tự chia tất cả record cho 1000 chỉ để đưa histogram về như cũ.

### 11.4 Đối soát đúng đại lượng

Không cộng trực tiếp raw g và raw kg để so với tổng canonical kg. Trước hết đưa về cùng đại lượng, tập record và quy tắc revision/quality.

Tương tự, không cộng nhiệt độ tuyệt đối như cách cộng khối lượng. Phép tổng hợp cần phù hợp nghĩa dữ liệu: nhiệt độ có thể được lấy trung bình theo thời gian với trọng số, không phải một tổng kho.

Chuẩn hóa đơn vị làm các giá trị so sánh được; nó chưa tự chọn phép tổng hợp nghiệp vụ đúng.

## 12. Bài tập

Làm trước khi xem phần hướng dẫn đáp án.

### Bài 1 — Chọn kiểu và phân loại lỗi

Với mỗi giá trị sau, nêu kiểu/ngữ nghĩa cần giữ và cách xử lý phù hợp:

a. Device id `"0012"`.

b. Count `"3.7"` trong hợp đồng chỉ cho số nguyên.

c. Mass chuỗi rỗng trong cột bắt buộc.

d. Mass `"1.2.3"`.

e. Date `"2026-02-31"`.

f. Boolean `"false"` trong một thư viện coi mọi string không rỗng là true.

### Bài 2 — Đọc cùng token ở hai profile

a. `1,250` được đọc thế nào ở scale_a và scale_b?

b. Với scale_b, `1,250.00 g` bằng bao nhiêu kg?

c. Vì sao không được dùng replace để xóa mọi dấu phân cách của `1,25,0` rồi cast?

d. Nếu nguồn không cung cấp profile đáng tin cậy, cần làm gì trước khi công bố số chuẩn?

### Bài 3 — Tính kết quả sáu dòng

Dùng fixture mục 7 và mapping mục 5.

a. Dòng nào VALID, dòng nào lỗi và vì sao?

b. Tổng kg theo P100/P200 và toàn curated là bao nhiêu?

c. R5 đổi được 0.5 kg có được tự đưa vào P100 không?

d. R1/R2 cùng 1.25 kg và cùng P100 có phải duplicate không?

### Bài 4 — Thời gian và mapping

a. Đổi `2026-11-12T08:00:00+07:00` sang UTC.

b. Scale_a/A-01 lúc 2026-11-12 ánh xạ product nào?

c. Cùng mã ở đúng 2026-12-01T00:00:00Z ánh xạ product nào?

d. Vì sao replay tháng 11 bằng mapping mới nhất có thể sai?

e. Regex đúng hình dạng timestamp có đủ chứng minh lịch và timezone hợp lệ không?

### Bài 5 — Đơn vị và làm tròn

a. 1250 g bằng bao nhiêu kg?

b. 68 °F bằng bao nhiêu °C?

c. Chênh 18 °F tương ứng chênh bao nhiêu °C? Có trừ 32 không?

d. Ba giá trị 0.004 kg cho tổng gì nếu làm tròn từng dòng tới 0.01 kg, và nếu cộng trước rồi làm tròn?

e. 0.000001 g chuyển sang kg rồi lưu sáu chữ số phần lẻ có vấn đề gì với hợp đồng mass_kg > 0?

### Bài 6 — Mapping làm nhân dòng

Một record đo H có một source_code nhưng bảng mapping có hai khoảng cùng hiệu lực, trỏ P100 và P200. Query left join tạo hai dòng và tổng tăng gấp đôi.

a. Left join đã bảo vệ tính đầy đủ đúng cách chưa?

b. DISTINCT có giải quyết được lỗi danh tính này không?

c. Cần kiểm tra và xử lý gì trước khi công bố?

### Bài 7 — Đánh giá một kế hoạch chuẩn hóa

Nhóm đề xuất:

```text
- Cast mọi mã gồm chữ số sang bigint.
- Xóa mọi dấu chấm/phẩy rồi cast số.
- Mọi lỗi cast đổi thành 0.
- Mọi unit upper-case.
- Lookup product theo mapping hiện tại.
- Lưu chuỗi "value + đơn vị" làm kết quả.
- Khi sửa quy tắc, ghi đè cả raw cho thống nhất.
```

Chỉ ra các rủi ro và đề xuất một thiết kế có thể truy vết, kiểm tra và replay.

## 13. Hướng dẫn đáp án

### Bài 1

a. Giữ string và số 0 đầu; cast integer có thể làm mất danh tính.

b. Báo sai miền/cú pháp số nguyên theo hợp đồng. Không tự cắt phần lẻ.

c. MASS_MISSING; không đổi thành 0.

d. FORMAT_INVALID; khác với missing.

e. Parser kiểm tra lịch phải từ chối; regex hình dạng không đủ.

f. Mapping boolean tường minh theo nguồn, chẳng hạn token false thành false. Không dùng truthiness của string để diễn giải nghiệp vụ.

### Bài 2

a. Scale_a: 1.250. Scale_b: 1250.

b. 1250.00 g / 1000 = 1.25 kg.

c. Token grouping sai sẽ bị “sửa” thành một số có vẻ hợp lệ mà chưa có bằng chứng. Cần kiểm tra grouping trước khi bỏ separator.

d. Xác định profile từ hợp đồng nguồn, metadata feed hoặc xác nhận chủ nguồn; giữ raw và trạng thái chưa xác định. Nếu dùng heuristic trong khảo sát, nêu rõ độ tin cậy và chưa coi đó là giá trị chuẩn được cam kết.

### Bài 3

a. R1/R2/R3 VALID. R4 sai cú pháp số của scale_a. R5 chưa có mapping ZZ. R6 thiếu mass bắt buộc.

b. P100=2.50 kg; P200=2.50 kg; tổng=5.00 kg.

c. Không. Đổi đơn vị được không chứng minh product. Giữ 0.5 kg cùng trạng thái chưa ánh xạ ở tầng phù hợp.

d. Không. Fixture đã xác định chúng là hai phép đo riêng. Dedup cần định danh/hợp đồng, không dựa chỉ vào các giá trị trùng nhau.

### Bài 4

a. 2026-11-12T01:00:00Z.

b. P100.

c. P300 theo khoảng đóng trái/mở phải.

d. Mã A-01 hiện có thể trỏ P300 nhưng dữ liệu tháng 11 thuộc thời gian hiệu lực P100. Cần mapping temporal hoặc release đủ để tái hiện.

e. Không. Cần kiểm tra lịch, phạm vi, offset/timezone và các trường hợp local time không xác định hoặc nhập nhằng.

### Bài 5

a. 1.25 kg.

b. `(68 - 32) / 1.8 = 20 °C`.

c. `18 / 1.8 = 10 °C` chênh lệch; không trừ 32 cho khoảng chênh.

d. Làm tròn từng dòng: 0.00 kg. Cộng trước: 0.012 kg rồi làm tròn thành 0.01 kg.

e. Nó bằng 0.000000001 kg và có thể làm tròn thành 0.000000 ở scale 6. Cần scale lớn hơn hoặc một chính sách báo dưới độ phân giải đầu ra; không công bố zero như một khối lượng dương hợp lệ.

### Bài 6

a. Left join giữ record không mapping nhưng không bảo đảm n:1; nó vẫn có thể nhân dòng.

b. Không. Hai product khác nhau là xung đột ngữ nghĩa, không phải hai dòng giống nhau có thể xóa bằng DISTINCT.

c. Kiểm tra khoảng hiệu lực/uniqueness theo key, ghi REFERENCE_AMBIGUOUS và giữ bằng chứng. Sửa mapping có chủ sở hữu, rồi tính lại phạm vi ảnh hưởng trước công bố.

### Bài 7

Các vấn đề:

- Mã số có thể mất số 0 đầu hoặc vượt miền bigint.
- Xóa separator bỏ ngữ cảnh decimal/grouping và che token sai.
- Zero làm lẫn thiếu, lỗi và giá trị thật, gây sai tổng.
- Upper-case đơn vị có thể đổi ý nghĩa ký hiệu/tiền tố.
- Mapping hiện tại làm replay sai lịch sử.
- Chuỗi ghép value/unit làm người đọc phải parse lại và khó kiểm tra kiểu.
- Ghi đè raw làm mất bằng chứng nguồn và khả năng sửa quy tắc.

Một thiết kế phù hợp giữ raw bất biến, profile theo nguồn/phiên bản, parse có trạng thái lỗi, mapping có phạm vi và hiệu lực, unit conversion đã kiểm tra đại lượng, kiểu đầu ra rõ và metadata lineage. Công bố một thế hệ kết quả sau đối soát; định dạng cho người dùng thực hiện ở tầng trình bày theo hợp đồng.
