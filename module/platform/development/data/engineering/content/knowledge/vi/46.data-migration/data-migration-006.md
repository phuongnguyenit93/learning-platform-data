# Xử lý khác biệt kiểu dữ liệu, SQL, múi giờ và độ chính xác

## Mục tiêu

Trong một dự án di chuyển dữ liệu, nạp được toàn bộ dòng sang hệ thống mới chưa đủ để kết luận thành công. Cùng một giá trị có thể bị đổi nghĩa sau khi đi qua driver, tệp trung gian, bộ xử lý và kho đích. Ví dụ, mã khách hàng mất số 0 đầu, một khoản tiền bị làm tròn qua số thực, hoặc một sự kiện bị chuyển sang ngày kinh doanh khác.

Bài học thuộc chương **Di chuyển dữ liệu** của Data Engineering. Phạm vi là bảo toàn ý nghĩa dữ liệu khi chuyển giữa cơ sở dữ liệu, kho dữ liệu và kiến trúc lakehouse, áp dụng cho cả nạp theo lô lẫn luồng thay đổi. Các nguyên tắc có thể đưa vào mô hình dbt, tác vụ Spark, kiểm tra chất lượng và quy trình DataOps.

Sau bài này, bạn có thể:

- Lập hợp đồng chuyển đổi cho kiểu dữ liệu và các biểu thức SQL.
- Phân biệt thời điểm tuyệt đối, thời gian địa phương, ngày nghiệp vụ và khoảng thời gian.
- Chọn chính sách độ chính xác có thể kiểm chứng, thay vì dựa vào ép kiểu ngầm.
- Thiết kế bộ dữ liệu biên, đối soát và điều kiện chặn chuyển đổi chính thức.

## 1. Bảo toàn ngữ nghĩa trước, chọn kiểu đích sau

Một phép chuyển đổi có thể thuộc một trong bốn nhóm:

| Nhóm | Ý nghĩa | Ví dụ |
|---|---|---|
| Không mất thông tin | Khôi phục được giá trị trong miền nguồn đã cam kết | Số nguyên 32 bit sang số nguyên có miền rộng hơn |
| Đổi biểu diễn, giữ ý nghĩa | Cách lưu khác nhưng nghĩa nghiệp vụ không đổi | Một thời điểm có offset được chuẩn hóa thành thời điểm UTC |
| Mất thông tin có chấp thuận | Có sai khác, mức mất mát được định nghĩa và phê duyệt | Giảm phần lẻ thời gian từ nano giây xuống micro giây |
| Không xác định được | Không đủ thông tin để chọn một kết quả đúng | Thời gian địa phương không kèm vùng giờ trong khoảng giờ bị lặp |

Nhóm cuối phải được bổ sung dữ kiện, cách ly hoặc xử lý bằng quy tắc nghiệp vụ được phê duyệt. Không tự chọn giá trị “có vẻ hợp lý” để làm cho pipeline chạy hết.

Mỗi cột và biểu thức quan trọng cần một hợp đồng, tối thiểu gồm:

1. Ý nghĩa nghiệp vụ, đơn vị và miền giá trị.
2. Kiểu nguồn, cách nguồn thực sự lưu dữ liệu và các giá trị đặc biệt.
3. Kiểu chuẩn trung gian và kiểu đích.
4. Quy tắc chuyển đổi, bao gồm xử lý rỗng, làm tròn, tràn miền và vùng giờ.
5. Mức sai khác chấp nhận được, người duyệt và phép kiểm chứng.
6. Cách lưu dữ liệu gốc, lý do từ chối và thông tin nguồn gốc.

Ví dụ một phần của bảng ánh xạ:

| Trường | Ý nghĩa | Quy tắc chuẩn hóa | Điều kiện từ chối |
|---|---|---|---|
| `customer_id` | Mã định danh, không phải đại lượng | Giữ chuỗi và số 0 đầu; không tự trim | Sai tập ký tự hoặc độ dài theo hợp đồng |
| `amount` | Số tiền theo đơn vị đồng tiền gốc | Decimal chính xác, scale đã thỏa thuận | Sai định dạng, tràn miền, thiếu đồng tiền |
| `occurred_at` | Thời điểm sự kiện | Parse offset/vùng giờ đã xác định; chuẩn hóa UTC | Thiếu thông tin vùng giờ, giờ địa phương không xác định được |
| `business_date` | Ngày giao dịch theo khu vực kinh doanh | Tính từ thời điểm trong vùng giờ nghiệp vụ | Không biết khu vực quyết định ngày giao dịch |
| `event_sequence` | Thứ tự sự kiện trong phạm vi nguồn đã định | Giữ chính xác; kết hợp khóa nguồn khi cần | Trùng tổ hợp khóa hoặc mất thành phần thứ tự |

Không suy luận ý nghĩa chỉ từ tên cột hoặc tên kiểu. Một cột `BIGINT` có thể chứa số lượng, mã số hoặc epoch; ba trường hợp cần ba chính sách khác nhau.

## 2. Kiểu số: miền giá trị và đường đi của giá trị

### 2.1. Số nguyên và định danh

Kiểm tra cả giá trị hiện có lẫn miền mà ứng dụng nguồn được phép sinh trong tương lai:

- Có dấu hay không dấu.
- Giá trị nhỏ nhất, lớn nhất và dấu âm có được phép hay không.
- Có dùng giá trị đặc biệt như `-1` cho “chưa biết” hay không.
- Driver hoặc định dạng trao đổi có đổi số nguyên sang số thực hay không.

Số nguyên không dấu 64 bit có thể vượt miền của số nguyên có dấu 64 bit. Nếu đích không có kiểu tương đương, một kiểu như `DECIMAL(20,0)` có thể chứa miền không dấu đó, với điều kiện các công cụ trung gian cũng hỗ trợ chính xác. Không chỉ kiểm tra bảng đích rồi bỏ qua giới hạn của bộ đọc hoặc bộ ghi.

Với định danh, “toàn chữ số” không có nghĩa là nên dùng kiểu số:

```text
Mã nguồn:      "000123"
Ép sang số:    123
Đổi lại chuỗi: "123"
```

Thông tin độ dài đã mất. Mã bưu chính, mã sản phẩm hoặc khóa ngoài còn có thể đổi cấu trúc trong tương lai. Chỉ dùng số khi phép toán và thứ tự số thực sự là ý nghĩa mong muốn.

### 2.2. Decimal: precision và scale là hai ràng buộc khác nhau

Với `DECIMAL(p,s)`:

- `p` là tổng số chữ số.
- `s` là số chữ số phần thập phân.
- Phần nguyên có tối đa `p - s` chữ số.

Chuyển `DECIMAL(12,2)` sang `DECIMAL(12,4)` tăng khả năng biểu diễn phần lẻ nhưng giảm số chữ số phần nguyên từ 10 xuống 8. Đây không phải phép mở rộng miền đơn giản.

Chẳng hạn, `123456789.12` có 9 chữ số phần nguyên: phù hợp với `DECIMAL(12,2)` nhưng không phù hợp với `DECIMAL(12,4)`.

Đối với tiền hoặc đại lượng cần tính chính xác:

- Đọc và tính bằng decimal chính xác hoặc số nguyên theo đơn vị nhỏ nhất đã quy định.
- Không đi vòng qua `float`/`double` rồi mới ép lại decimal.
- Chỉ rõ đơn vị: đơn vị tiền chính, đơn vị tiền nhỏ nhất, phần trăm hay tỷ lệ.
- Tách đồng tiền thành trường riêng và đối soát theo từng đồng tiền.
- Kiểm tra miền sau phép tính và sau làm tròn, vì làm tròn có thể làm tăng phần nguyên.

Ví dụ, nếu miền đích kết thúc ở `999.99`, giá trị `999.995` làm tròn thành `1000.00` có thể tràn dù phần nguyên ban đầu trông vẫn phù hợp.

Quy tắc làm tròn phải nêu tên và kết quả mẫu. Với quy tắc **làm tròn đến gần nhất, khi đúng nửa thì ra xa 0**:

| Đầu vào | Làm tròn đến 2 chữ số phần lẻ |
|---|---:|
| `1.004` | `1.00` |
| `1.005` | `1.01` |
| `-1.005` | `-1.01` |

Nếu dùng quy tắc khác, kết quả tại điểm giữa có thể khác. Không giả định mọi hàm `ROUND`, thư viện hay kiểu số đều có cùng quy tắc.

Vị trí làm tròn cũng là một phần hợp đồng. Với hai dòng đều là `0.005`, làm tròn từng dòng theo quy tắc trên rồi cộng cho `0.02`; cộng trước rồi làm tròn cho `0.01`. Đối soát phải so cùng một chính sách.

### 2.3. Số thực xấp xỉ

Số thực nhị phân không biểu diễn chính xác mọi phân số thập phân. Nó còn có các trường hợp như `NaN`, vô cực và số 0 có dấu tùy kiểu và hệ thống.

Khi đo lường cho phép sai số, có thể sử dụng tiêu chí:

```text
|a - b| <= max(sai_so_tuyet_doi,
              sai_so_tuong_doi * max(|a|, |b|))
```

Trong đó `a` và `b` là các giá trị hữu hạn, không rỗng, cùng đơn vị. Chính sách cho null, `NaN` và vô cực phải kiểm tra riêng. Chọn sai số từ yêu cầu nghiệp vụ và cách đo, không chọn chỉ để phép kiểm thử đang thất bại chuyển sang thành công.

Không dùng dung sai số thực để so khóa, số đếm, tiền yêu cầu chính xác hoặc vị trí trong log thay đổi. Với các trường này, sai một đơn vị vẫn là sai.

## 3. Chuỗi, giá trị rỗng và dữ liệu bán cấu trúc

### 3.1. Chuỗi có nhiều lớp ngữ nghĩa

Khi chuyển kiểu chuỗi, cần phân biệt:

- Độ dài tính bằng byte, mã Unicode hay ký tự hiển thị.
- Encoding và khả năng giải mã dữ liệu lỗi.
- Chuỗi cố định độ dài và chuỗi độ dài thay đổi.
- Quy tắc so sánh, sắp xếp và phân biệt hoa thường, dấu.
- Chuẩn hóa Unicode và khoảng trắng.

Hai chuỗi nhìn giống nhau có thể gồm các mã Unicode khác nhau. Ngược lại, bộ so sánh ở đích có thể coi hai chuỗi khác nhau là bằng nhau, làm vi phạm ràng buộc duy nhất. Đây là rủi ro đặc biệt với tên đăng nhập và khóa nghiệp vụ.

Trước khi đổi collation hoặc chuẩn hóa Unicode, kiểm tra số nhóm sẽ bị gộp và danh sách khóa bị va chạm. Không tự loại dấu, chuyển chữ thường hoặc trim khóa chỉ vì làm như vậy giúp join được nhiều dòng hơn.

### 3.2. Null, chuỗi rỗng và giá trị quy ước

Phân biệt ít nhất:

```text
NULL
""
" "
"NULL"
"N/A"
0
```

Chúng có thể mang nghĩa khác nhau. Một số hệ thống xử lý chuỗi rỗng đặc biệt; các định dạng xuất dữ liệu cũng có thể làm mất khác biệt giữa ô rỗng và null.

Hợp đồng phải quy định token null, quy tắc quote/escape của tệp và cách giữ chuỗi literal trùng token. Sau khi nhập, đếm riêng null, chuỗi rỗng và chuỗi chỉ gồm khoảng trắng. Không dùng `COALESCE(amount, 0)` để che số tiền thiếu nếu nghiệp vụ chưa cho phép.

Boolean cũng cần ánh xạ tường minh: `true/false`, `1/0` hoặc `Y/N` không tự động có nghĩa giống nhau. Giá trị ngoài danh sách phải bị phát hiện, không mặc định biến thành `false`.

### 3.3. JSON, mảng và binary

Đối với JSON hoặc cấu trúc lồng nhau:

- Phân biệt thuộc tính không tồn tại, thuộc tính có giá trị null và chuỗi `"null"`.
- Không ép số nguyên lớn hoặc decimal sang số thực trong bước parse.
- Không sắp xếp lại mảng nếu thứ tự của mảng có ý nghĩa.
- Nêu chính sách với khóa JSON trùng, kiểu không đồng nhất và cấu trúc ngoài schema.
- Với binary, xác định đang truyền byte gốc, chuỗi hex hay Base64; không hash nhầm biểu diễn văn bản.

Không dùng thứ tự khóa trong văn bản JSON làm bằng chứng hai đối tượng khác nhau về nghiệp vụ. Ngược lại, cũng không mặc định mọi tài liệu JSON có thể chuẩn hóa theo một quy tắc duy nhất mà không xét nội dung.

## 4. Chuyển SQL là chuyển hành vi, không chỉ thay tên hàm

Cú pháp chạy được không chứng minh câu truy vấn mới cho kết quả tương đương.

| Điểm khác biệt | Rủi ro | Cách kiểm chứng |
|---|---|---|
| Phép chia và ép kiểu | Chia nguyên, mất phần lẻ hoặc tràn số | Thử số âm, số lẻ, giá trị biên và kiểu của biểu thức trung gian |
| Null và logic ba giá trị | Bộ lọc bỏ hoặc giữ sai dòng | Thử null ở mọi phía của điều kiện |
| So sánh chuỗi | Join tăng/giảm số dòng, trùng khóa | Thử hoa thường, dấu, khoảng trắng, Unicode |
| Hàm ngày giờ | Đổi ngày, tuần hoặc ranh giới khoảng | Thử sát nửa đêm, ranh tháng/năm và vùng giờ nghiệp vụ |
| Window function | Chọn bản ghi khác khi hòa thứ tự | Định nghĩa thứ tự đầy đủ và chính sách null |
| Ép kiểu ngầm | Một nơi báo lỗi, nơi khác cắt hoặc trả null | Dùng phép chuyển đổi tường minh và đo lỗi |
| Kiểu kết quả của aggregate | Tràn hoặc giảm độ chính xác | Kiểm tra kiểu trung gian, tổng lớn và nhóm rỗng |

### 4.1. Null trong điều kiện và anti-join

Trong logic SQL, biểu thức so sánh với null thường tạo kết quả “không xác định”, không phải `true` hoặc `false` thông thường. Vì vậy, `x = NULL` không phải phép kiểm tra null.

Một trường hợp dễ bỏ sót:

```sql
-- Nếu tập con có NULL, kết quả NOT IN có thể không như mong muốn.
SELECT a.customer_id
FROM customers a
WHERE a.customer_id NOT IN (
    SELECT b.customer_id
    FROM blocked_customers b
);
```

Nếu ý định là lấy khách hàng không có bản ghi khớp, có thể biểu diễn bằng `NOT EXISTS`:

```sql
SELECT a.customer_id
FROM customers a
WHERE NOT EXISTS (
    SELECT 1
    FROM blocked_customers b
    WHERE b.customer_id = a.customer_id
);
```

Đây không phải phép thay thế mù quáng: cần quyết định có giữ `customer_id` null của bảng ngoài hay không. Với điều kiện so sánh trên, dòng null ở bảng ngoài không có dòng khớp và sẽ được giữ. Thêm điều kiện loại null nếu hợp đồng yêu cầu.

### 4.2. Window function và tính xác định

Một mô hình lấy “bản ghi mới nhất” như sau thiếu quy tắc khi hai dòng cùng thời gian:

```sql
ROW_NUMBER() OVER (
    PARTITION BY entity_id
    ORDER BY updated_at DESC
)
```

Sau di chuyển, thứ tự vật lý hoặc kế hoạch thực thi khác có thể làm kết quả thay đổi. Cần khóa phân xử theo thứ tự nguồn có ý nghĩa, chẳng hạn `source_sequence` và định danh sự kiện, đồng thời xác định cách xử lý null. Nếu nguồn không cung cấp đủ thứ tự, không tự coi một UUID bất kỳ là bằng chứng về thứ tự phát sinh.

Tương tự, không kiểm chứng `LIMIT`/`TOP` hoặc các bản ghi “đầu tiên” mà thiếu thứ tự xác định. Thứ tự hiển thị không phải thuộc tính được đảm bảo của một tập dòng không có `ORDER BY`.

### 4.3. So sánh kết quả ở cùng mức hạt

Trước khi so tổng doanh thu, xác định một dòng biểu diễn điều gì: đơn hàng, dòng hàng, lần thanh toán hay sự kiện cập nhật. Join sai cardinality có thể nhân đôi số tiền trong khi bản thân kiểu decimal vẫn đúng.

Nên kiểm tra:

- Số dòng trước và sau từng join quan trọng.
- Tính duy nhất của khóa được dùng ở phía kỳ vọng là duy nhất.
- Số dòng không khớp và số dòng khớp nhiều lần.
- Tổng theo ngày nghiệp vụ, đồng tiền và trạng thái tại cùng một điểm cắt dữ liệu.

Một câu SQL mới chỉ tương đương khi các quy tắc và mức hạt này đều tương đương.

## 5. Thời gian: xác định thứ đang được biểu diễn

### 5.1. Bốn khái niệm cần tách riêng

| Khái niệm | Ví dụ | Cách xử lý |
|---|---|---|
| Thời điểm tuyệt đối | Một giao dịch đã xảy ra tại một thời điểm | Chuẩn hóa theo UTC để so sánh; giữ thông tin nguồn cần thiết |
| Ngày giờ địa phương | Lịch hẹn “09:00 tại địa điểm này” | Giữ ngày giờ và vùng giờ; cần quy tắc cho chuyển giờ theo mùa |
| Ngày lịch/ngày nghiệp vụ | Ngày sinh, ngày khóa sổ | Dùng kiểu ngày hoặc định nghĩa ngày nghiệp vụ; không tự coi là nửa đêm UTC |
| Khoảng thời gian | Chờ 90 phút hoặc cộng một tháng lịch | Phân biệt thời lượng cố định với phép tính theo lịch |

“Cộng một ngày lịch” và “cộng 24 giờ” có thể khác nhau tại vùng có thay đổi offset. Lịch chạy “09:00 mỗi ngày tại địa phương” cũng không tương đương với lặp lại một thời điểm UTC sau mỗi 24 giờ.

### 5.2. Offset không thay thế hoàn toàn vùng giờ

- **Offset** cho biết độ lệch UTC tại một thời điểm, ví dụ `+07:00`.
- **Vùng giờ có tên** mô tả tập quy tắc theo thời gian, ví dụ `Asia/Ho_Chi_Minh` hoặc `America/New_York`.

Một timestamp có offset đủ để xác định thời điểm đó, nhưng offset hiện tại không đủ để tính lịch hẹn tương lai trong một vùng có thay đổi quy tắc.

Ở vùng có chuyển giờ theo mùa, một giờ địa phương có thể:

- Không tồn tại khi đồng hồ nhảy tới.
- Xuất hiện hai lần khi đồng hồ lùi lại.

Với giờ không tồn tại, cần chính sách từ chối hoặc dịch chuyển được phê duyệt. Với giờ bị lặp, cần offset, thông tin phân biệt hai lần xuất hiện hoặc quy tắc nghiệp vụ rõ ràng. Không để mặc thư viện chọn mặc định.

Lưu phiên bản cơ sở dữ liệu vùng giờ và cấu hình liên quan trong hồ sơ chạy nếu việc tái lập phụ thuộc vào chúng. Không giả định mọi máy worker đều dùng cùng quy tắc.

### 5.3. UTC cho thời điểm, vùng nghiệp vụ cho ngày giao dịch

Xét dữ liệu mẫu:

```text
Thời gian nguồn: 2025-07-01T00:15:00+07:00
Thời điểm UTC:   2025-06-30T17:15:00Z
Ngày nghiệp vụ tại vùng +07 trong ví dụ: 2025-07-01
Ngày lịch UTC:                            2025-06-30
```

Nếu báo cáo cần ngày nghiệp vụ nhưng mô hình đích lấy ngày trực tiếp từ timestamp UTC, doanh thu sẽ lệch ngày mà tổng toàn kỳ có thể vẫn bằng nhau.

Ví dụ minh họa **riêng cho PostgreSQL**, không phải SQL dùng được nguyên xi trên mọi kho:

```sql
SET TIME ZONE 'UTC';

WITH src AS (
    SELECT TIMESTAMPTZ '2025-07-01 00:15:00+07:00' AS occurred_at
)
SELECT
    occurred_at,
    occurred_at AT TIME ZONE 'UTC' AS utc_wall_clock,
    (occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date AS business_date
FROM src;
```

Trong ví dụ này, `occurred_at` là thời điểm có ngữ nghĩa múi giờ; cách hiển thị chịu tác động của session. Biểu thức `AT TIME ZONE` áp dụng lên kiểu đó trả về biểu diễn giờ địa phương không kèm vùng giờ. Không lấy `utc_wall_clock` rồi coi nó tự mang thông tin UTC khi xuất ra nơi khác.

Tên kiểu `timestamp with time zone` hay `timestamp without time zone` không có hành vi hoàn toàn giống nhau trên mọi sản phẩm. Cũng không mặc định kiểu “with time zone” sẽ giữ nguyên tên vùng hoặc offset gốc. Khi cần truy vết, lưu riêng chuỗi nguồn và vùng/offset nguồn.

### 5.4. Epoch và định dạng trao đổi

Một giá trị epoch chỉ có nghĩa khi biết:

- Mốc thời gian.
- Đơn vị: giây, mili giây, micro giây hay nano giây.
- Miền giá trị và cách xử lý giá trị âm.
- Độ chính xác còn được giữ qua driver và định dạng trao đổi.

Không đoán đơn vị chỉ từ số chữ số. Nếu parse bằng phép chia số thực, phần lẻ hoặc chữ số lớn có thể mất trước khi đến đích.

Với chuỗi thời gian, dùng định dạng không mơ hồ, có offset khi biểu diễn thời điểm. Định dạng như `01/02/2025` phải có quy tắc rõ về ngày/tháng. Ghi rõ cách xử lý dữ liệu ngày lịch không hợp lệ và giá trị ngày đặc biệt của hệ thống nguồn.

## 6. Độ chính xác thời gian và thứ tự sự kiện

Độ phân giải thường gặp:

| Đơn vị | Số chữ số phần lẻ của giây |
|---|---:|
| Mili giây | 3 |
| Micro giây | 6 |
| Nano giây | 9 |

Khi giảm độ phân giải, phải chọn **cắt phần dư** hay **làm tròn**. Hai cách không tương đương:

```text
Nguồn:                   12:00:00.123456789
Cắt xuống micro giây:    12:00:00.123456
Làm tròn gần nhất:       12:00:00.123457
```

Tại cuối giây hoặc cuối ngày, làm tròn có thể đưa giá trị sang giây/ngày tiếp theo. Nếu dùng cách cắt, vẫn phải kiểm tra nhiều sự kiện bị gộp vào cùng timestamp.

Các hệ quả cần xử lý:

1. Khóa gồm `entity_id + timestamp` có thể không còn duy nhất.
2. Hai sự kiện trở nên đồng thời tại đích dù nguồn có thứ tự.
3. Watermark chỉ dùng `timestamp > last_timestamp` có thể bỏ sót dữ liệu cùng mốc.
4. Hash khác nhau nếu nguồn và đích dùng số chữ số phần lẻ khác nhau.
5. Bộ phân tích trung gian có thể đã làm tròn trước khi bước “cắt phần dư” được áp dụng.

Trong CDC, ưu tiên vị trí/thứ tự log, transaction và thứ tự trong transaction theo khả năng của nguồn. Không dùng đồng hồ sự kiện như thay thế mặc định cho thứ tự commit.

Với nạp tăng dần, có thể dùng con trỏ ghép timestamp và khóa phân xử khi nguồn đảm bảo đủ thứ tự. Nếu chỉ có thời gian, cần thiết kế vùng đọc chồng lấn, điều kiện bắt dữ liệu đến muộn và ghi lặp an toàn theo khóa sự kiện ổn định. Vùng chồng lấn phải có giới hạn và chính sách dữ liệu đến quá muộn; nó không tự giải quyết mọi trường hợp.

## 7. Thiết kế pipeline chuyển đổi dễ kiểm chứng

Một kiến trúc thực dụng:

```text
Nguồn / snapshot / CDC
        |
        v
Raw hoặc landing: giữ giá trị gốc + metadata nguồn
        |
        v
Parse và phân loại lỗi
        |----------------------> Quarantine: dữ liệu lỗi + mã lỗi
        v
Canonical: kiểu và quy tắc chuẩn đã thống nhất
        |
        v
Mô hình nghiệp vụ / warehouse / lakehouse
        |
        v
Đối soát + kiểm tra chất lượng + điều kiện chuyển đổi
```

Lớp raw cần giữ đủ thông tin để đọc lại đúng giá trị gốc. Chỉ lưu một timestamp đã bị parser làm tròn không thể giúp khôi phục các chữ số đã mất.

Metadata hữu ích gồm:

- Hệ thống, bảng và khóa nguồn.
- Batch, snapshot hoặc vị trí log.
- Schema và phiên bản quy tắc chuyển đổi.
- Thời gian trích xuất và thời gian xử lý.
- Vùng giờ, locale, chế độ ép kiểu và cấu hình quan trọng.
- Mã lỗi và giá trị gốc cho dòng bị từ chối, theo quyền truy cập dữ liệu phù hợp.

Không ghi thông tin nhạy cảm tràn lan vào log. Dữ liệu cách ly cũng cần phân quyền và thời hạn giữ.

### 7.1. Tránh “thành công” bằng cách biến lỗi thành null

Một phép parse an toàn có thể trả null thay vì dừng tác vụ, nhưng cần phân biệt:

- Nguồn vốn là null.
- Nguồn có dữ liệu nhưng không parse được.
- Nguồn parse được nhưng vượt miền đích.
- Nguồn hợp lệ nhưng bị mất thông tin theo chính sách được duyệt.

Nếu gộp cả bốn thành null, báo cáo tỷ lệ lỗi không còn đáng tin. Nên tạo các mã như `MISSING_REQUIRED_VALUE`, `INVALID_FORMAT`, `OUT_OF_RANGE` và `AMBIGUOUS_LOCAL_TIME`.

Chọn rõ đơn vị cách ly: cả bản ghi, riêng trường hay cả batch. Ví dụ, thiếu số tiền bắt buộc thường không thể “sửa” bằng cách ghi bản ghi đó với amount null vào mô hình doanh thu.

### 7.2. dbt, Spark và điều phối DataOps

- Với **dbt**, đặt logic chuyển đổi tường minh ở lớp staging hoặc lớp chuẩn hóa, bổ sung kiểm tra không null, duy nhất, miền hợp lệ và kiểm tra đối soát tùy chỉnh. Macro theo adapter cần có cùng hợp đồng đầu vào/đầu ra, không chỉ cùng tên hàm.
- Với **Spark**, khai báo schema cho trường nhạy cảm, giữ decimal đúng precision/scale và kiểm soát các cấu hình ảnh hưởng đến ép kiểu, timestamp, vùng giờ session và đọc/ghi tệp. Không dựa vào suy luận schema từ một mẫu nhỏ.
- Với **công cụ điều phối**, truyền cấu hình rõ ràng, chạy kiểm tra trước khi phát hành phân vùng, lưu batch/rule version và không bỏ qua tác vụ chất lượng bị lỗi.
- Với **DataOps**, đưa bộ dữ liệu biên và phép so sánh vào quy trình kiểm thử, quản lý phiên bản ánh xạ và duy trì lineage tới dữ liệu nguồn.

Cấu hình phải được xác nhận trên đúng bộ phiên bản triển khai. Cùng mã chuyển đổi nhưng khác session, driver hoặc bộ đọc tệp vẫn có thể cho kết quả khác.

## 8. Đối soát theo nhiều lớp

### 8.1. Cố định phạm vi so sánh

Chỉ so hai phía tại cùng một snapshot hoặc cùng điểm cắt log. Nếu nguồn tiếp tục thay đổi trong khi đích chưa bắt kịp, chênh lệch không nhất thiết do chuyển đổi kiểu.

Chia theo bảng, phân vùng, ngày nghiệp vụ và các chiều quan trọng. Một tổng toàn bảng có thể che hai nhóm sai lệch triệt tiêu nhau.

Bộ kiểm tra nên gồm:

| Lớp | Kiểm tra |
|---|---|
| Schema | Kiểu, miền, nullability, scale và độ phân giải thời gian đúng hợp đồng |
| Số lượng | Dòng đầu vào, dòng chấp nhận, dòng cách ly và dòng mất không giải thích được |
| Khóa | Null, trùng, va chạm sau chuẩn hóa và tính toàn vẹn quan hệ |
| Phân bố | Min/max, tỷ lệ null/rỗng, số giá trị phân biệt, phân bố ngày |
| Giá trị | So theo khóa; phân loại sai khác từng cột |
| Nghiệp vụ | Tổng theo đồng tiền, trạng thái, ngày nghiệp vụ, loại giao dịch |
| Hành vi | Kết quả truy vấn quan trọng, thứ tự cập nhật và tính lặp an toàn |

Nếu pipeline đổi mức hạt hoặc có lọc hợp lệ, định nghĩa phương trình cân bằng tương ứng. Không áp đặt “số dòng phải bằng nhau” cho mọi phép biến đổi.

### 8.2. So sánh theo khóa và xử lý null đúng

Ví dụ sau dùng PostgreSQL. Giả sử `source_expected` là kết quả kỳ vọng sau áp dụng hợp đồng, `target_actual` là dữ liệu đích; `order_id` đã được kiểm tra không null và duy nhất ở cả hai phía:

```sql
SELECT
    COALESCE(s.order_id, t.order_id) AS order_id,
    s.amount AS expected_amount,
    t.amount AS actual_amount,
    s.business_date AS expected_date,
    t.business_date AS actual_date
FROM source_expected s
FULL OUTER JOIN target_actual t
    ON s.order_id = t.order_id
WHERE
    s.order_id IS NULL
    OR t.order_id IS NULL
    OR s.amount IS DISTINCT FROM t.amount
    OR s.currency IS DISTINCT FROM t.currency
    OR s.occurred_at IS DISTINCT FROM t.occurred_at
    OR s.business_date IS DISTINCT FROM t.business_date;
```

`IS DISTINCT FROM` trong ví dụ cho phép phát hiện khác biệt theo cách xét null tường minh. Nếu đích không có toán tử tương đương, triển khai cùng logic bằng biểu thức phù hợp với hệ đích.

Kết quả kỳ vọng nên được xác định độc lập bằng bộ mẫu đã duyệt hoặc cách tính tham chiếu đủ tin cậy. Dùng chính cùng hàm có lỗi để tạo cả kỳ vọng và kết quả thực tế có thể khiến kiểm thử luôn bằng nhau.

### 8.3. Hash là công cụ khoanh vùng, không thay thế hợp đồng

Hash dòng hoặc phân vùng có thể giúp tìm vùng khác biệt nhanh, nhưng phải thống nhất cách biểu diễn trước khi hash:

- Thứ tự cột, kiểu và đơn vị.
- Biểu diễn null khác chuỗi rỗng.
- Số chữ số phần lẻ và quy tắc số âm/số đặc biệt.
- UTC và định dạng thời gian.
- Encoding, chuẩn hóa chuỗi và cấu trúc lồng nhau.

Không nối cột bằng một ký tự phân cách rồi giả định không có va chạm biểu diễn. Ví dụ, các thành phần chứa chính ký tự phân cách có thể tạo cùng chuỗi nối. Dùng biểu diễn có kiểu, độ dài hoặc escape rõ ràng.

Hash bằng nhau không phải chứng minh tuyệt đối mọi giá trị đúng. Sau khi phát hiện nhóm khác biệt, cần đối soát khóa và cột cụ thể.

## 9. Tình huống thực hành: chuyển dữ liệu thanh toán từ tệp xuất sang lakehouse

Đây là dữ liệu học tập giả lập, không yêu cầu truy cập dịch vụ hay chạy di chuyển thật.

### 9.1. Đề bài và hợp đồng

Tệp xuất lưu các trường sau dưới dạng chuỗi. Mọi khoản tiền đều là **USD theo đơn vị dollar**; số âm là hoàn tiền hợp lệ. Mỗi `event_id` duy nhất.

| event_id | customer_id | amount_raw | occurred_at_raw | event_sequence |
|---|---|---|---|---:|
| E001 | 000123 | 1250.00 | 2025-07-01T00:15:00.123456789+07:00 | 1001 |
| E002 | 000124 | 1.005 | 2025-07-01T00:15:00.123456990+07:00 | 1002 |
| E003 | 000125 | -1.005 | 2025-07-01T00:15:00.123457001+07:00 | 1003 |
| E004 | 000126 | 10,50 | 2025-07-01T00:15:01+07:00 | 1004 |
| E005 | 000127 | 8.00 | 2025-07-01T00:15:02 | 1005 |

Hợp đồng đích đã được phê duyệt cho bài tập:

1. Giữ `customer_id` đúng chuỗi nguồn, bao gồm số 0 đầu.
2. `amount_raw` bắt buộc theo cú pháp thập phân dùng dấu chấm, không có dấu phân nhóm. Lưu `DECIMAL(20,2)`; làm tròn đến gần nhất, đúng nửa thì ra xa 0. Kiểm tra miền sau làm tròn.
3. Timestamp bắt buộc có offset. Chuẩn hóa thời điểm sang UTC, cắt phần dư xuống micro giây; lưu chuỗi raw để truy vết. Việc giảm độ phân giải đã được chấp thuận.
4. Ngày nghiệp vụ dùng offset cố định `+07:00` theo giả định riêng của bài tập.
5. Giữ `event_sequence` chính xác và dùng nó để phân xử thứ tự trong luồng nguồn này, không dùng timestamp đích làm khóa duy nhất.
6. Cả bản ghi bị cách ly nếu sai amount hoặc thiếu offset; không sửa dấu phẩy thành dấu chấm và không tự gán vùng giờ.

Hãy xác định:

- Bản ghi được nhận và bị cách ly, cùng mã lỗi.
- Amount và timestamp UTC của từng bản ghi được nhận.
- Ngày nghiệp vụ, tổng amount được nhận và phương trình cân bằng số dòng.
- Cặp sự kiện có cùng timestamp sau chuyển đổi và cách giữ thứ tự.
- Các kiểm tra nào sẽ phát hiện một triển khai dùng `double`, bỏ số 0 đầu hoặc lấy ngày UTC làm ngày nghiệp vụ.

### 9.2. Tự đối chiếu

Chỉ đọc phần này sau khi tự làm.

| event_id | amount chuẩn | occurred_at UTC ở độ phân giải micro giây | business_date | Kết quả |
|---|---:|---|---|---|
| E001 | 1250.00 | 2025-06-30T17:15:00.123456Z | 2025-07-01 | Nhận |
| E002 | 1.01 | 2025-06-30T17:15:00.123456Z | 2025-07-01 | Nhận |
| E003 | -1.01 | 2025-06-30T17:15:00.123457Z | 2025-07-01 | Nhận |
| E004 | Không ghi vào bảng chuẩn | Không cần phát hành vào bảng chuẩn | Không phát hành | `INVALID_AMOUNT_FORMAT` |
| E005 | Không ghi vào bảng chuẩn | Không xác định theo hợp đồng | Không phát hành | `MISSING_TIME_OFFSET` |

Kết quả đối soát:

- `5 đầu vào = 3 nhận + 2 cách ly`; không có dòng mất không giải thích được.
- Tổng amount được nhận: `1250.00 + 1.01 - 1.01 = 1250.00 USD`.
- Mã khách hàng vẫn là `"000123"`, `"000124"` và `"000125"`.
- E001 và E002 cùng timestamp đích. `event_sequence` vẫn phân biệt 1001 trước 1002 trong luồng nguồn giả lập.
- Nếu lấy ngày UTC, cả ba dòng được nhận sẽ bị gán `2025-06-30` thay vì `2025-07-01`.

Tổng bằng nhau trong ví dụ không đủ chứng minh chính sách làm tròn đúng: sai khác ở E002 và E003 có thể triệt tiêu nhau. Cần so từng dòng và kiểm thử riêng số dương, số âm.

Bổ sung một ca kiểm thử độc lập với chuỗi decimal `"9007199254740993.01"`. Giá trị này nằm trong miền `DECIMAL(20,2)` nhưng không được phép đi vòng qua số thực nhị phân 64 bit mà vẫn kỳ vọng giữ nguyên. Ca này giúp phát hiện mất chính xác mà các số tiền nhỏ chưa bộc lộ.

Khi xử lý nano giây, parser phải còn giữ đủ phần lẻ trước lúc áp dụng chính sách cắt. Không parse vào một kiểu chỉ giữ micro giây rồi tuyên bố rằng bước sau đã cắt nano giây đúng.

## 10. Triển khai an toàn và tiêu chí hoàn tất

Trước khi chuyển đổi chính thức, nên chạy song song hoặc chạy đối chiếu trên phạm vi có kiểm soát. Mọi ngoại lệ có chủ sở hữu và bằng chứng phê duyệt; không để “tạm thời bỏ qua” trở thành quy tắc ngầm.

### Danh sách kiểm tra

- [ ] Mỗi cột quan trọng có ý nghĩa, đơn vị, miền và quy tắc chuyển đổi.
- [ ] Đã kiểm tra driver, tệp trung gian và parser, không chỉ schema đích.
- [ ] Khóa, null, chuỗi rỗng, Unicode và collation có chính sách rõ.
- [ ] Decimal không đi vòng qua số thực; precision, scale và làm tròn được kiểm thử.
- [ ] Phân biệt thời điểm, giờ địa phương, ngày nghiệp vụ và thời lượng.
- [ ] Vùng giờ session, offset nguồn, phiên bản quy tắc và độ phân giải được ghi nhận.
- [ ] Các giờ địa phương thiếu hoặc bị lặp không được xử lý ngầm.
- [ ] SQL đã kiểm thử null, join, phép chia, aggregate và thứ tự hòa.
- [ ] Dòng bị từ chối có lý do; số lượng và giá trị bị mất thông tin được đo.
- [ ] Đối soát dùng cùng snapshot/điểm cắt, cùng mức hạt và cùng đơn vị.
- [ ] Nạp tăng dần không mất sự kiện có timestamp trùng hoặc đến muộn.
- [ ] Có phương án đọc lại raw, chạy lại và hoàn tác theo phạm vi đã xác định.

Các lỗi như mất khóa, sai số tiền ngoài hợp đồng, đổi ngày nghiệp vụ hoặc sai thứ tự thay đổi cần chặn phát hành, không chỉ tạo cảnh báo. Chỉ chuyển sang hệ thống đích khi bộ kiểm tra và các truy vấn nghiệp vụ quan trọng đều đạt tiêu chí đã thống nhất.

## Kết luận

Di chuyển dữ liệu đáng tin cậy đòi hỏi bảo toàn cả **giá trị, ý nghĩa và hành vi truy vấn**. Kiểu dữ liệu chỉ là một phần của hợp đồng đó. Ánh xạ tường minh, giữ dữ liệu gốc, kiểm thử các giá trị biên và đối soát độc lập giúp đưa cùng một quy tắc qua batch, streaming, dbt, Spark và lớp phục vụ dữ liệu mà không âm thầm đổi nghĩa.
