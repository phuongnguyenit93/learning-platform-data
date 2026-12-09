# Tài liệu hóa hợp đồng, ví dụ và các trường hợp không được hỗ trợ

Một DSL (Domain-Specific Language) cho phép người dùng mô tả truy vấn, quy tắc, pipeline hoặc trạng thái mong muốn bằng một ngôn ngữ phù hợp với miền ứng dụng. Người dùng chỉ có thể viết đặc tả đúng khi họ hiểu ngôn ngữ đó chấp nhận cấu trúc nào, biểu thức có ý nghĩa gì, engine thực thi ra sao và giới hạn nào cần được tôn trọng.

Vì vậy, tài liệu DSL cần mô tả **hợp đồng của ngôn ngữ** (*language contract*), minh họa bằng ví dụ có kết quả xác định và công khai những trường hợp chưa được hỗ trợ. Tài liệu không chỉ là danh sách từ khóa hay cú pháp. Nó là cầu nối giữa người viết đặc tả, người triển khai engine và hệ thống sử dụng kết quả.

Một hợp đồng tốt trả lời được: đầu vào nào hợp lệ, mỗi cấu trúc có nghĩa gì, kiểu và giá trị nào được chấp nhận, thứ tự đánh giá nào được bảo đảm, tác dụng phụ nào có thể xảy ra, lỗi được biểu diễn thế nào và hành vi nào nằm ngoài phạm vi hỗ trợ. Những điều chưa được bảo đảm phải được nói rõ để người dùng không dựa vào hành vi tình cờ của một phiên bản engine.

## 1. Tài liệu DSL phải mô tả hợp đồng có thể kiểm chứng

Giả sử một DSL hỗ trợ định nghĩa pipeline báo cáo:

```text
pipeline monthly_sales {
    source "orders.csv"
    where status == "PAID"
    group by region
    aggregate sum(amount) as revenue
}
```

Chỉ nhìn ví dụ này, người dùng vẫn chưa biết:

- `source` nhận đường dẫn tương đối theo thư mục nào.
- `status` có phân biệt chữ hoa/chữ thường không.
- `amount` phải là kiểu số nào và null được xử lý ra sao.
- `group by` có giữ thứ tự nhóm không.
- `sum` bỏ qua hay từ chối giá trị null.
- Pipeline có đọc file ngay khi khai báo hay chỉ khi được thực thi.
- File lớn có được xử lý streaming không.
- Nguồn JSON, database hoặc nhiều file cùng lúc có được hỗ trợ không.

Tài liệu hợp đồng cần trả lời các câu hỏi có ảnh hưởng tới tính đúng đắn và khả năng vận hành. Nếu chưa có bảo đảm, hãy ghi rõ giới hạn thay vì để người dùng suy đoán.

### 1.1. Phân biệt ba lớp tài liệu

Một bộ tài liệu DSL có thể chia thành ba lớp liên kết:

1. **Reference:** mô tả chính xác cú pháp, từ khóa, kiểu, toán tử, hàm, tham số và quy tắc.
2. **Guide/tutorial:** hướng dẫn người dùng giải quyết một nhiệm vụ cụ thể bằng DSL.
3. **Compatibility và limitations:** nêu phiên bản, nền tảng, tính năng chưa hỗ trợ, giới hạn và hành vi có điều kiện.

Reference trả lời “ngôn ngữ quy định điều gì”; guide trả lời “dùng ngôn ngữ để làm việc gì”; compatibility/limitations trả lời “điều gì không được bảo đảm trong môi trường hiện tại”.

### 1.2. Một ví dụ không thay thế đặc tả

Ví dụ chỉ minh họa một trường hợp. Không nên để người dùng phải suy ra từ một ví dụ rằng:

- Mọi biểu thức đều có cùng precedence.
- Mọi nguồn dữ liệu đều có cùng schema.
- Mọi phép biến đổi đều thuần hoặc có thể chạy song song.
- Mọi lỗi đều dừng toàn bộ pipeline.
- Mọi phiên bản đều hỗ trợ cùng tính năng.

Hãy kết hợp ví dụ với quy tắc tổng quát, điều kiện biên và danh sách trường hợp không hỗ trợ.

## 2. Dùng ngôn ngữ quy phạm nhất quán

Tài liệu kỹ thuật nên phân biệt điều bắt buộc, điều được khuyến nghị và điều tùy chọn. Có thể dùng quy ước từ khóa sau:

| Từ khóa | Ý nghĩa trong tài liệu |
| --- | --- |
| **MUST / PHẢI** | Yêu cầu bắt buộc để một implementation hoặc đặc tả phù hợp hợp đồng. |
| **MUST NOT / KHÔNG ĐƯỢC** | Hành vi bị cấm theo hợp đồng. |
| **SHOULD / NÊN** | Khuyến nghị mạnh; chỉ lệch khi có lý do và hiểu rõ hệ quả. |
| **SHOULD NOT / KHÔNG NÊN** | Thực hành thường gây rủi ro; ngoại lệ cần được cân nhắc. |
| **MAY / CÓ THỂ** | Tùy chọn được phép, không phải bảo đảm mọi implementation đều cung cấp. |

Nếu dùng các từ này theo nghĩa quy phạm, hãy định nghĩa ngay trong tài liệu. Tránh dùng “thường”, “có lẽ” hoặc “tùy engine” cho hành vi mà người dùng cần một bảo đảm cụ thể.

### 2.1. Viết rõ chủ thể của mỗi yêu cầu

Ví dụ mơ hồ:

> Các pipeline nên xử lý lỗi dữ liệu phù hợp.

Ví dụ rõ hơn:

> Khi `on_error = "fail"`, engine PHẢI dừng pipeline tại lỗi đầu tiên và trả về diagnostic có mã lỗi cùng vị trí nguồn. Khi `on_error = "skip_record"`, engine CÓ THỂ bỏ qua record lỗi nếu connector hỗ trợ định danh record; engine PHẢI tăng bộ đếm record bị bỏ qua.

Câu thứ hai chỉ rõ điều kiện, chủ thể, hành vi và kết quả quan sát được.

### 2.2. Tách guarantee khỏi implementation detail

Hợp đồng nên mô tả hành vi người dùng có thể dựa vào, không hứa hẹn một thuật toán nội bộ không cần thiết.

Ví dụ, có thể cam kết “engine được phép đẩy các phép lọc thuần xuống nguồn nếu kết quả tương đương”, nhưng không cần cam kết optimizer luôn dùng một thuật toán cụ thể. Nếu tài liệu hứa “luôn dùng hash join”, việc thay optimizer có thể bị xem là breaking change dù kết quả truy vấn không đổi.

## 3. Ghi rõ phạm vi và đối tượng sử dụng

Phần đầu tài liệu nên nêu:

- DSL giải quyết loại vấn đề nào.
- Ai là người viết đặc tả và ai là người thực thi.
- Đầu vào và đầu ra ở mức khái quát.
- Engine hoặc môi trường nào triển khai DSL.
- Phiên bản tài liệu áp dụng.
- Những vấn đề nằm ngoài phạm vi.

Ví dụ:

> FlowSpec là DSL khai báo pipeline xử lý dữ liệu dạng bảng. Tài liệu này mô tả cú pháp và semantics của FlowSpec 2.x trên engine chuẩn. Nó tập trung vào nguồn CSV, phép lọc, nhóm và tổng hợp. Tích hợp database trực tiếp và thực thi code người dùng không thuộc phạm vi của phiên bản này.

Nêu phạm vi giúp người dùng hiểu một tính năng chưa có là giới hạn sản phẩm hay chỉ là nội dung chưa được giải thích.

## 4. Tài liệu cú pháp bằng grammar và ví dụ

Reference cần cho biết cấu trúc hợp lệ. Có thể dùng EBNF hoặc một notation tương đương để mô tả grammar.

Ví dụ grammar rút gọn:

```ebnf
pipeline       = "pipeline", identifier, "{", statement*, "}" ;
statement      = source-statement
               | where-statement
               | group-statement
               | aggregate-statement ;
source-statement = "source", string-literal ;
where-statement  = "where", expression ;
group-statement  = "group", "by", identifier-list ;
aggregate-statement = "aggregate", aggregate-call, "as", identifier ;
identifier-list  = identifier, { ",", identifier } ;
```

Grammar cho biết cấu trúc token và quan hệ cú pháp. Nó chưa mô tả đầy đủ kiểu, scope, ý nghĩa toán tử, giới hạn dữ liệu hoặc tác dụng phụ. Những phần đó cần được tài liệu riêng.

### 4.1. Giải thích token và quy ước lexical

Tài liệu nên nói rõ:

- Identifier có phân biệt hoa/thường không.
- Từ khóa có thể dùng làm tên trường không.
- Chuỗi dùng dấu nháy đơn, nháy kép hay cả hai.
- Escape sequence nào được hỗ trợ.
- Comment có dạng nào và có thể đặt ở đâu.
- Số thập phân dùng dấu chấm hay dấu phẩy.
- Literal ngày/giờ theo định dạng nào.
- Unicode có được hỗ trợ trong identifier không.

Ví dụ:

```text
source "orders.csv"       // chuỗi dùng dấu nháy kép
where amount >= 100.50     // dấu chấm là dấu thập phân
```

Nếu DSL không hỗ trợ dấu phẩy thập phân theo locale, cần nói rõ. Không nên để người dùng suy ra grammar literal từ định dạng số trên giao diện.

### 4.2. Giải thích precedence và associativity

Với biểu thức:

```text
where amount + tax * rate > threshold
```

tài liệu cần cho biết `*` có ưu tiên cao hơn `+` hay không, toán tử so sánh kết hợp thế nào và có cho phép nối nhiều phép so sánh không.

Nếu precedence theo quy tắc quen thuộc, có thể viết:

```text
amount + (tax * rate) > threshold
```

Nếu DSL có quy tắc khác, hãy nêu rõ và cung cấp ví dụ có ngoặc để tránh hiểu nhầm.

## 5. Tài liệu hệ thống kiểu và schema dữ liệu

Người dùng cần biết mỗi biểu thức trả về kiểu gì và các kiểu nào có thể kết hợp.

Một bảng kiểu cơ bản:

| Kiểu | Ý nghĩa | Literal hoặc ví dụ |
| --- | --- | --- |
| `Boolean` | Giá trị đúng/sai | `true`, `false` |
| `Integer` | Số nguyên | `12` |
| `Decimal` | Số thập phân chính xác theo semantics engine | `12.50` |
| `String` | Chuỗi ký tự | `"north"` |
| `Date` | Ngày lịch | `date("2026-12-09")` |
| `Timestamp` | Thời điểm theo quy ước timezone/offset đã nêu | `timestamp("2026-12-09T10:00:00Z")` |
| `List<T>` | Danh sách giá trị kiểu `T` | `[1, 2, 3]` |

Đừng chỉ liệt kê tên kiểu. Hãy giải thích nullability, conversion, precision, overflow, timezone và cách so sánh nếu chúng ảnh hưởng kết quả.

### 5.1. Kiểu đầu ra của biểu thức

Ví dụ reference:

| Biểu thức | Kiểu đầu vào | Kiểu đầu ra |
| --- | --- | --- |
| `amount > 100` | `Decimal`, `Integer` | `Boolean` nếu phép so sánh được hỗ trợ |
| `lower(name)` | `String` | `String` |
| `count(*)` | Tập record | `Integer` |
| `sum(amount)` | `Decimal` | `Decimal` hoặc null theo quy tắc tổng hợp được công bố |

Nếu một hàm có overload, tài liệu cần nói rõ quy tắc chọn overload và cách xử lý khi có nhiều ứng viên.

### 5.2. Null, missing và empty

Đây là các trạng thái khác nhau:

- `null`: có trường nhưng giá trị rỗng theo semantics dữ liệu.
- `missing`: trường không tồn tại trong record hoặc không được khai báo.
- `empty`: giá trị có tồn tại nhưng là chuỗi/danh sách rỗng.

Ví dụ:

```json
{}
{ "note": null }
{ "note": "" }
```

Tài liệu cần nói rõ `where note == null` có khớp trường missing không, `count` có đếm null không và `sum` xử lý tập toàn null như thế nào. Không nên để người dùng tự suy từ semantics của một ngôn ngữ khác.

### 5.3. Conversion và coercion

Nếu DSL tự chuyển `Integer` thành `Decimal`, hãy nói rõ khi nào conversion xảy ra và có mất thông tin không. Nếu `String` không tự chuyển sang số, ví dụ `"100"` so với `100` phải được giải thích.

Phân biệt:

- **Explicit conversion:** người viết gọi hàm hoặc toán tử chuyển đổi.
- **Implicit coercion:** engine tự chuyển kiểu theo quy tắc.
- **Validation:** kiểm tra giá trị có thuộc miền hợp lệ không.

Không dùng từ “convert” chung chung cho cả ba trường hợp.

## 6. Mô tả semantics của từng cấu trúc

Với mỗi statement, operator hoặc function, reference nên mô tả một mẫu nhất quán:

1. Cú pháp.
2. Kiểu đầu vào và đầu ra.
3. Ý nghĩa.
4. Preconditions hoặc giới hạn.
5. Null/error behavior.
6. Tác dụng phụ hoặc đặc tính thực thi.
7. Ví dụ hợp lệ và ví dụ không hợp lệ.

Ví dụ cho `where`:

| Thuộc tính | Hợp đồng minh họa |
| --- | --- |
| Cú pháp | `where <Boolean expression>` |
| Đầu vào | Một biểu thức trả về `Boolean` cho mỗi record. |
| Đầu ra | Chỉ các record mà biểu thức được đánh giá là `true`. |
| Null | Nếu kết quả là `null`, record bị loại; quy tắc này phải được công bố rõ. |
| Side effect | Predicate phải thuần để engine được phép tối ưu/đẩy xuống nguồn. |
| Lỗi | Lỗi chuyển kiểu có thể phát sinh diagnostic theo policy của pipeline. |

Đây chỉ là semantics giả định của ví dụ FlowSpec. Một DSL khác có thể chọn cách xử lý null hoặc lỗi khác, nhưng phải tài liệu hóa nhất quán.

### 6.1. Toán tử so sánh

Reference nên nêu:

- Các kiểu có thể so sánh.
- Có cho phép so sánh giữa kiểu khác nhau không.
- So sánh chuỗi có phân biệt hoa/thường không.
- Locale/collation nào áp dụng.
- So sánh null trả về false, null hay lỗi.
- So sánh số thực có dùng tolerance hay so sánh chính xác.

### 6.2. Hàm tổng hợp

Với `sum`, `avg`, `min`, `max`, `count`, cần mô tả:

- Kiểu dữ liệu được hỗ trợ.
- Null được bỏ qua hay làm kết quả null.
- Tập rỗng cho kết quả gì.
- Overflow hoặc precision được xử lý ra sao.
- Thứ tự tính có ảnh hưởng tới kết quả số thực không.
- Có thể chạy phân tán/song song không và sai số nào được chấp nhận.

### 6.3. Cấu trúc điều khiển khai báo

Nếu DSL có `when`, `case`, `retry`, `transaction` hoặc `cache`, hãy mô tả rõ điều kiện kích hoạt, phạm vi áp dụng, thứ tự và giới hạn. Không nên chỉ ghi tên cấu trúc cùng một ví dụ.

## 7. Ví dụ phải có đầu vào, đặc tả và kết quả mong đợi

Một ví dụ hữu ích cần đủ dữ liệu để người đọc kiểm chứng. Tối thiểu nên có:

- Mục tiêu cần đạt.
- Dữ liệu đầu vào hoặc schema.
- Đoạn DSL.
- Kết quả mong đợi hoặc hành vi quan sát được.
- Giải thích các bước quan trọng.
- Điều kiện hoặc giả định của ví dụ.

### 7.1. Ví dụ hoàn chỉnh

Mục tiêu: tính doanh thu đã thanh toán theo vùng.

Đầu vào:

| order_id | region | status | amount |
| --- | --- | --- | ---: |
| 101 | NORTH | PAID | 120.00 |
| 102 | SOUTH | PAID | 80.00 |
| 103 | NORTH | PENDING | 50.00 |
| 104 | NORTH | PAID | 30.00 |

Đặc tả:

```text
pipeline paid_revenue_by_region {
    source "orders.csv"
    where status == "PAID"
    group by region
    aggregate sum(amount) as revenue
}
```

Kết quả mong đợi:

| region | revenue |
| --- | ---: |
| NORTH | 150.00 |
| SOUTH | 80.00 |

Giải thích:

1. Đọc bốn record từ nguồn CSV.
2. Giữ các record có `status == "PAID"`.
3. Nhóm record theo `region`.
4. Cộng `amount` trong từng nhóm.

Ví dụ cần ghi rõ giả định rằng `amount` là Decimal không null và `region` không null. Nếu không, kết quả và cách nhóm null phải được mô tả thêm.

### 7.2. Ví dụ nhỏ cho một tính năng

Ngoài ví dụ xuyên suốt, mỗi tính năng nên có ví dụ nhỏ cô lập. Khi minh họa `sum`, không cần thêm retry, cache và nhiều join nếu chúng không liên quan. Ví dụ nhỏ giúp người đọc nhận biết chính xác tính năng nào đang được giải thích.

### 7.3. Ví dụ đối chiếu đúng và sai

| Trường hợp | DSL | Kết quả |
| --- | --- | --- |
| Hợp lệ | `where amount > 100` | Chấp nhận nếu `amount` là kiểu số được hỗ trợ. |
| Sai kiểu | `where amount > "100"` | Từ chối nếu không có coercion số-chuỗi. |
| Sai tên | `group by regoin` | Từ chối nếu schema không có field `regoin`. |
| Sai giá trị | `retry max_attempts = 0` | Từ chối nếu giới hạn tối thiểu là 1. |

Mỗi ví dụ sai nên gắn với diagnostic hoặc lỗi tương ứng. Không nên chỉ ghi “invalid”.

## 8. Tài liệu hóa thứ tự đánh giá và tối ưu hóa

Người dùng cần biết phần nào của đặc tả được bảo đảm thứ tự và phần nào engine có thể biến đổi.

Ví dụ pipeline:

```text
source -> filter -> map -> aggregate -> write
```

Tài liệu nên phân biệt:

- **Logical order:** quan hệ dữ liệu và semantics mà đặc tả biểu đạt.
- **Physical plan:** cách engine thực hiện, có thể khác thứ tự văn bản.
- **Observable order:** thứ tự mà người dùng hoặc hệ thống bên ngoài được phép quan sát.

Nếu phép lọc thuần có thể được đẩy xuống nguồn, tài liệu có thể nói engine được phép làm vậy khi kết quả tương đương. Nếu có `limit`, `sort` hoặc side effect, cần giải thích điều kiện biến đổi.

### 8.1. Có `ORDER BY` hay không?

Nếu DSL trả về tập record không có thứ tự, đừng hứa kết quả ổn định theo thứ tự file hoặc thứ tự engine đọc. Nếu người dùng cần thứ tự, cung cấp operator `order by` và mô tả tie-breaker.

Ví dụ:

```text
order by created_at asc, order_id asc
```

Khóa phụ `order_id` giúp xác định thứ tự khi nhiều record có cùng `created_at`.

### 8.2. Parallel execution

Nếu engine có thể chạy song song, hãy nói rõ:

- Những phép toán nào có thể chạy song song.
- Encounter order có được giữ không.
- Aggregation có yêu cầu hàm kết hợp phù hợp không.
- Side effect có bị cấm hoặc giới hạn không.
- Kết quả số thực có thể sai khác do thứ tự reduction không.

Không nên hứa “pipeline chạy song song” chung chung nếu chỉ một số stage có thể parallelize.

### 8.3. Lazy evaluation

Nếu pipeline chỉ thực thi khi có terminal operation hoặc khi engine nhận lệnh chạy, tài liệu cần nói rõ thời điểm đọc nguồn và phát sinh lỗi. Việc tạo một specification không nhất thiết đã đọc file hoặc kết nối database.

## 9. Tài liệu hóa lỗi và chính sách xử lý lỗi

Hợp đồng phải nói lỗi được phát hiện ở giai đoạn nào và pipeline phản ứng thế nào.

Một bảng phân loại:

| Nhóm lỗi | Ví dụ | Thời điểm thường phát hiện |
| --- | --- | --- |
| Lexical/syntax | Token sai, thiếu dấu đóng | Parse time |
| Name/type | Field không tồn tại, kiểu không tương thích | Validation/compile time |
| Configuration | Tham số ngoài miền hợp lệ | Configuration time |
| Data validation | Record không chuyển được sang kiểu mong đợi | Runtime hoặc ingestion |
| Environment | File không tồn tại, thiếu quyền | Runtime/setup |
| Resource limit | Vượt timeout, bộ nhớ hoặc quota | Runtime |

### 9.1. Fail-fast, skip và quarantine

Nếu DSL hỗ trợ các policy xử lý record lỗi, hãy mô tả rõ:

- `fail`: dừng tại lỗi đầu tiên hay sau khi thu thập lỗi?
- `skip`: bỏ qua record nào, có ghi nhận số lượng không?
- `quarantine`: lưu record lỗi ở đâu, có bảo vệ dữ liệu nhạy cảm không?
- `retry`: lỗi nào được retry, số lần và backoff ra sao?

Không được dùng một tên option chung mà không định nghĩa semantics. Ví dụ `on_error = "skip"` có thể bỏ record, bỏ stage hoặc bỏ toàn pipeline; tài liệu phải nói chính xác.

### 9.2. Diagnostic có cấu trúc

Thông báo lỗi nên có code ổn định, severity, source range, nguyên nhân, dữ kiện thực tế và hướng sửa. Nếu một lỗi xuất phát từ schema hoặc file ngoài, có thể liên kết vị trí trong DSL với vị trí dữ liệu gây lỗi.

### 9.3. Không hứa rollback nếu không có transaction contract

Nếu pipeline ghi file, gửi message và cập nhật database, lỗi ở giữa không tự làm mọi tác dụng phụ quay lại. Tài liệu cần nêu rõ ranh giới transaction, partial output, cleanup và khả năng retry.

## 10. Tài liệu hóa side effect và quyền truy cập

Các stage có thể chỉ tính toán hoặc có thể tương tác với hệ thống bên ngoài. Mỗi stage nên được đánh dấu rõ:

| Loại | Ví dụ | Câu hỏi cần trả lời |
| --- | --- | --- |
| Pure transformation | `map`, `filter`, `group` thuần | Có thể reorder hoặc cache không? |
| Read effect | Đọc file, query database | Snapshot ở thời điểm nào? Có thể đọc lại không? |
| Write effect | Ghi file, cập nhật bảng | Có transaction hoặc atomicity không? |
| External effect | Gửi email, gọi HTTP, publish event | Retry/idempotency/compensation ra sao? |

Nếu một phép toán có side effect, đừng mô tả nó như một hàm thuần chỉ vì cú pháp trông giống expression.

### 10.1. Quyền truy cập

Tài liệu cần nói rõ engine dùng danh tính nào để truy cập nguồn: người dùng, service account hay credential cấu hình. Nếu quyền được kiểm tra tại runtime, người dùng cần biết lỗi authorization có thể xuất hiện khi thực thi.

### 10.2. Secret và dữ liệu nhạy cảm

Không nên yêu cầu nhúng password hoặc token trực tiếp vào DSL source. Hãy mô tả cơ chế secret reference, quyền đọc và cách redaction trong diagnostics/logs.

### 10.3. Retry và idempotency

Nếu stage ghi dữ liệu hoặc gọi API có thể được retry, tài liệu cần nêu điều kiện retry, loại lỗi transient, số lần thử, backoff và cách chống tác dụng phụ trùng. Không nên mặc định mọi thao tác đều an toàn để retry.

## 11. Công khai các trường hợp không được hỗ trợ

Một tài liệu đáng tin cậy nói rõ không chỉ tính năng được hỗ trợ mà cả những gì nằm ngoài hợp đồng. Điều này giúp người dùng tránh dựa vào hành vi chưa được kiểm thử hoặc chưa được cam kết.

Có thể phân loại:

1. **Không thuộc phạm vi thiết kế:** DSL không nhằm giải quyết loại bài toán đó.
2. **Chưa được triển khai:** có thể nằm trong roadmap nhưng hiện chưa dùng được.
3. **Bị cấm vì an toàn hoặc tính đúng:** không cho phép vì có thể gây rủi ro.
4. **Có điều kiện:** chỉ hỗ trợ trên một engine, connector, phiên bản hoặc cấu hình cụ thể.
5. **Không được bảo đảm:** có thể tình cờ hoạt động nhưng người dùng không được dựa vào.

### 11.1. Ví dụ bảng hỗ trợ

| Tính năng | Trạng thái | Ghi chú |
| --- | --- | --- |
| Nguồn CSV UTF-8 | Supported | Có header; delimiter cấu hình được. |
| Nguồn JSON Lines | Supported từ 2.1 | Mỗi dòng là một object JSON. |
| Kết nối database trực tiếp | Not supported | Dùng bước ingestion riêng để tạo nguồn được hỗ trợ. |
| Thực thi Java/JavaScript tùy ý trong biểu thức | Not supported | DSL chỉ cho phép function được đăng ký. |
| Regex lookbehind | Unsupported trong engine chuẩn | Dùng tập con regex được tài liệu hóa. |
| Parallel aggregation với hàm tùy chỉnh có side effect | Not supported | Hàm tổng hợp phải thuần và đáp ứng contract reduction. |

Đây là ví dụ minh họa cách trình bày; mỗi sản phẩm phải thay bằng trạng thái thực tế của mình.

### 11.2. Nêu cách thay thế khi một tính năng không hỗ trợ

Chỉ nói “không hỗ trợ” có thể chưa đủ. Nếu có đường đi khác an toàn, hãy nêu rõ:

> DSL hiện không đọc trực tiếp database JDBC. Hãy dùng connector ingestion được hỗ trợ để xuất dữ liệu thành nguồn bảng, sau đó tham chiếu nguồn đó trong pipeline.

Không nên đề xuất workaround nếu nó làm mất semantics, bảo mật hoặc tính toàn vẹn dữ liệu.

### 11.3. Phân biệt unsupported với invalid

- **Invalid:** cấu trúc hoặc giá trị vi phạm grammar/contract của DSL.
- **Unsupported:** yêu cầu có thể hợp lệ trong một ngôn ngữ hoặc hệ thống khác nhưng DSL/engine hiện tại không triển khai.
- **Unavailable:** tính năng được hỗ trợ nhưng môi trường hiện tại không đáp ứng, ví dụ connector chưa được cài.

Thông báo và tài liệu nên phân biệt ba trường hợp để người dùng biết nên sửa source, đổi thiết kế hay cấu hình môi trường.

### 11.4. Không dựa vào hành vi chưa được cam kết

Nếu engine hiện tại vô tình giữ thứ tự record dù không có `order by`, tài liệu không được biến điều đó thành guarantee. Nếu implementation hiện tại chấp nhận một cú pháp ngoài grammar do parser dễ dãi, không nên coi đó là tính năng được hỗ trợ.

## 12. Tài liệu hóa giới hạn tài nguyên và quy mô

Một đặc tả hợp lệ về cú pháp vẫn có thể vượt khả năng vận hành của engine. Cần công khai giới hạn quan trọng:

- Kích thước file hoặc payload tối đa.
- Số lượng stage, biểu thức hoặc nested block.
- Độ sâu đệ quy hoặc kích thước AST.
- Số lượng record/partition xử lý.
- Timeout mặc định và giới hạn tối đa.
- Bộ nhớ, concurrency và quota.
- Giới hạn độ dài chuỗi hoặc số phần tử collection.
- Kích thước output và số lượng lỗi được thu thập.

Nếu giới hạn phụ thuộc triển khai, hãy nói rõ cách xem cấu hình runtime và cách engine báo khi vượt ngưỡng.

### 12.1. Giới hạn cứng và giới hạn cấu hình

Phân biệt:

- Giới hạn cứng của grammar hoặc engine.
- Giới hạn mặc định có thể cấu hình.
- Quota do môi trường hoặc tenant áp dụng.
- Giới hạn do connector hoặc nguồn dữ liệu áp dụng.

Không nên ghi một con số như thể nó là đặc tính ngôn ngữ nếu thực tế nó đến từ cấu hình deployment.

### 12.2. Độ phức tạp và hiệu năng

Không cần hứa thời gian chạy tuyệt đối. Nhưng có thể mô tả đặc tính như `sort` cần bộ nhớ theo số record, `group by` có thể cần state theo số nhóm, hoặc regex có thể có độ phức tạp cao. Nếu có giới hạn an toàn, hãy nêu rõ.

## 13. Tài liệu hóa phiên bản và tương thích

DSL phát triển theo thời gian. Tài liệu cần gắn với phiên bản language, engine và connector.

### 13.1. Version language khác version engine

Một engine mới có thể triển khai thêm phiên bản ngôn ngữ hoặc một tập tính năng mới. Cần chỉ rõ:

- Phiên bản grammar.
- Phiên bản semantics.
- Phiên bản engine.
- Phiên bản connector/plugin có liên quan.
- Phiên bản schema hoặc config format.

Không nên dùng một con số phiên bản duy nhất nếu các thành phần có vòng đời độc lập.

### 13.2. Ma trận tương thích

Ví dụ:

| Language version | Engine 2.0 | Engine 2.1 | Engine 3.0 |
| --- | --- | --- | --- |
| 1.x | Supported | Supported | Deprecated mode |
| 2.0 | Not supported | Supported | Supported |
| 2.1 | Not supported | Partial | Supported |

Ma trận phải phản ánh trạng thái đã kiểm chứng. Nếu chỉ hỗ trợ một số connector hoặc tính năng, ghi chú phạm vi partial.

### 13.3. Breaking và non-breaking changes

Các thay đổi có thể phá hợp đồng:

- Xóa hoặc đổi nghĩa từ khóa.
- Đổi precedence hoặc null semantics.
- Thay đổi kiểu đầu ra của function.
- Thay đổi thứ tự observable.
- Đổi cách xử lý lỗi hoặc side effect.
- Thu hẹp tập giá trị được chấp nhận.
- Thay đổi default làm kết quả khác.

Thêm function mới thường ít rủi ro hơn, nhưng vẫn có thể gây xung đột tên hoặc thay đổi overload resolution. Hãy đánh giá tác động thay vì chỉ dựa vào tên loại thay đổi.

### 13.4. Deprecation và migration

Khi một cấu trúc sắp bị loại bỏ, tài liệu nên ghi:

- Phiên bản bắt đầu deprecate.
- Lý do.
- Cách viết thay thế.
- Diagnostic hoặc cảnh báo tương ứng.
- Phiên bản dự kiến loại bỏ nếu đã quyết định.
- Công cụ migration nếu có.

Không nên âm thầm thay đổi semantics của đặc tả cũ.

## 14. Ví dụ cần có cả trường hợp không được hỗ trợ

Một bộ ví dụ cân bằng nên gồm:

1. Happy path: trường hợp chuẩn chạy thành công.
2. Boundary: giá trị ở sát giới hạn.
3. Invalid syntax/type: đặc tả không hợp lệ.
4. Unsupported feature: yêu cầu nằm ngoài khả năng DSL.
5. Runtime failure: đặc tả hợp lệ nhưng môi trường/dữ liệu gây lỗi.
6. Side effect: minh họa ranh giới commit, retry hoặc output.

Ví dụ cho `order by`:

**Được hỗ trợ:**

```text
order by created_at asc, order_id asc
```

**Không được hỗ trợ:**

```text
order by random()
```

Nếu DSL không hỗ trợ hàm volatile trong `order by`, tài liệu phải nói rõ. Không nên để ví dụ này chỉ thất bại bằng một lỗi runtime không giải thích.

**Giới hạn có điều kiện:**

```text
order by created_at desc
```

Nếu connector nguồn không hỗ trợ sort pushdown, engine có thể sort tại runtime nhưng chịu giới hạn bộ nhớ. Tài liệu nên phân biệt semantics được hỗ trợ với khả năng tối ưu của connector.

## 15. Tài liệu hóa tương tác với hệ thống bên ngoài

Nếu DSL có nguồn dữ liệu, connector, plugin hoặc function ngoài, cần nêu:

- Loại connector và phiên bản được hỗ trợ.
- Kiểu schema được ánh xạ.
- Cách xử lý null, decimal, timestamp và timezone.
- Authentication và authorization.
- Timeout, retry, pagination và rate limit.
- Transaction hoặc consistency guarantee.
- Hành vi khi mất kết nối giữa chừng.
- Cách xử lý dữ liệu thay đổi trong khi pipeline chạy.

Ví dụ connector database có thể trả snapshot theo transaction isolation, còn file CSV là nội dung tại thời điểm đọc. Hai nguồn có semantics nhất quán khác nhau dù DSL biểu diễn cả hai dưới dạng relation.

Không nên che giấu khác biệt này sau một abstraction chung nếu nó ảnh hưởng tới kết quả hoặc khả năng tái lập.

## 16. Ví dụ nên chạy được và được kiểm thử tự động

Ví dụ tài liệu thường lỗi thời khi grammar, function hoặc default thay đổi. Nên biến ví dụ quan trọng thành executable documentation.

### 16.1. Doctest

Một ví dụ có thể khai báo input và expected output:

````text
```flowspec-test
input:
  - { region: NORTH, status: PAID, amount: 120.00 }
  - { region: NORTH, status: PENDING, amount: 50.00 }
  - { region: SOUTH, status: PAID, amount: 80.00 }

spec:
  pipeline paid_revenue {
      where status == "PAID"
      group by region
      aggregate sum(amount) as revenue
  }

expect:
  - { region: NORTH, revenue: 120.00 }
  - { region: SOUTH, revenue: 80.00 }
```
````

Đây là định dạng minh họa. Test runner của DSL có thể dùng fixture riêng, nhưng nên giữ input, source và expected output cạnh nhau để người đọc hiểu ví dụ.

### 16.2. Test cả ví dụ lỗi

Ví dụ không hợp lệ cũng có thể là executable test:

````text
```flowspec-test
spec: |
  where amount > "100"

expect-diagnostic:
  code: DSL-TYPE-004
  severity: error
```
````

Test này xác nhận tài liệu không chỉ đúng về cú pháp mà còn mô tả đúng loại lỗi engine phát ra.

### 16.3. Tách test nội dung khỏi test trình bày

- Test parser/engine xác nhận ví dụ có kết quả đúng.
- Test diagnostic xác nhận code, severity và source range.
- Test renderer xác nhận định dạng code block và output.
- Link checker xác nhận tài liệu tham chiếu không bị hỏng.
- Version check xác nhận ví dụ dùng đúng phiên bản DSL.

### 16.4. Môi trường test phải xác định

Ví dụ phụ thuộc timezone, locale, random, clock hoặc dữ liệu ngoài cần fixture cố định. Nếu không, doctest có thể chập chờn hoặc cho kết quả khác nhau trên CI và máy người đọc.

## 17. Cấu trúc một trang reference cho mỗi tính năng

Có thể dùng mẫu thống nhất:

```text
Tên tính năng
  - Trạng thái hỗ trợ và phiên bản
  - Mục đích
  - Cú pháp
  - Kiểu đầu vào/đầu ra
  - Semantics
  - Null và lỗi
  - Thứ tự đánh giá / side effect
  - Giới hạn và trường hợp không hỗ trợ
  - Ví dụ thành công
  - Ví dụ sai và diagnostic
  - Liên kết tới tính năng liên quan
```

Không phải tính năng nào cũng cần mọi mục. Nhưng mẫu giúp người viết tài liệu không quên phần quan trọng, đặc biệt là giới hạn và lỗi.

## 18. Những anti-pattern trong tài liệu DSL

| Anti-pattern | Rủi ro | Cách cải thiện |
| --- | --- | --- |
| Chỉ liệt kê cú pháp | Người dùng không hiểu semantics | Thêm kiểu, kết quả, null/error behavior và ví dụ. |
| Chỉ có happy path | Không biết giới hạn | Thêm boundary, invalid, unsupported và runtime failure. |
| Dùng từ “hỗ trợ” không nêu phiên bản | Không biết môi trường nào áp dụng | Gắn trạng thái với language/engine/connector version. |
| Không nói thứ tự | Người dùng dựa vào hành vi tình cờ | Mô tả logical, physical và observable order. |
| Không mô tả null | Kết quả lọc/tổng hợp khó đoán | Định nghĩa null, missing và empty riêng. |
| Ví dụ không có output | Không thể kiểm chứng cách hiểu | Thêm input, expected result và giả định. |
| Ví dụ phụ thuộc dữ liệu thật | Doctest không ổn định | Dùng fixture nhỏ, cố định và độc lập. |
| Không công khai unsupported cases | Người dùng dựa vào tính năng chưa có | Có bảng support status và workaround an toàn. |
| Gọi unsupported là invalid | Người dùng sửa sai chỗ | Phân biệt invalid, unsupported và unavailable. |
| Hứa implementation detail | Hạn chế optimizer hoặc refactor | Cam kết semantics, không cam kết thuật toán không cần thiết. |
| Tài liệu và engine kiểm thử riêng | Ví dụ lỗi thời | Chạy doctest và contract test trong CI. |

## 19. Quy trình xây dựng tài liệu hợp đồng DSL

Khi bổ sung một tính năng hoặc phát hành phiên bản DSL, hãy làm theo các bước:

1. **Xác định phạm vi:** đối tượng sử dụng, bài toán và môi trường hỗ trợ.
2. **Viết grammar:** token, cú pháp, precedence và associativity.
3. **Ghi type contract:** input/output type, nullability, conversion và schema.
4. **Định nghĩa semantics:** kết quả, thứ tự, error behavior và side effect.
5. **Nêu giới hạn:** unsupported, unavailable, quota và điều kiện theo connector.
6. **Tạo ví dụ:** happy path, boundary, invalid, unsupported và runtime failure.
7. **Ghi expected output:** dữ liệu đầu vào, kết quả và giả định phải rõ.
8. **Version hóa:** language, engine, connector và schema/config version.
9. **Viết migration:** deprecation, breaking change và đường nâng cấp.
10. **Tự động hóa kiểm tra:** doctest, diagnostic test, link check và version check.
11. **Review semantics:** xác nhận tài liệu không hứa điều engine không bảo đảm.
12. **Cập nhật release notes:** nêu tính năng mới, thay đổi và trường hợp không còn hỗ trợ.

## 20. Liên hệ với lập trình khai báo

Trong lập trình khai báo, người viết mô tả kết quả, quy tắc hoặc trạng thái mong muốn. Engine quyết định cách phân tích, tối ưu và thực thi đặc tả. Vì vậy, hợp đồng của DSL phải phân biệt rõ:

- Cấu trúc nào được chấp nhận bởi grammar.
- Biểu thức có kiểu và semantics nào.
- Engine được phép thay đổi thứ tự hoặc tối ưu đến đâu.
- Những kết quả và tác dụng phụ nào người dùng có thể quan sát.
- Giới hạn nào là một phần của hợp đồng.
- Hành vi nào chưa được hỗ trợ hoặc không được bảo đảm.

Ví dụ có kết quả mong đợi giúp người dùng hiểu semantics; ví dụ lỗi cho thấy giới hạn; bảng unsupported giúp ngăn việc dựa vào hành vi tình cờ. Khi các ví dụ được chạy tự động, tài liệu trở thành một phần có thể kiểm chứng của đặc tả.

## Kết luận

Tài liệu DSL cần mô tả hợp đồng từ cú pháp đến semantics, kiểu dữ liệu, null, lỗi, thứ tự, side effect, giới hạn và tương thích phiên bản. Ví dụ nên có đầu vào, đoạn DSL, kết quả mong đợi và giả định rõ ràng. Các trường hợp không được hỗ trợ phải được công khai, phân biệt với cú pháp sai hoặc môi trường chưa sẵn sàng, và nếu có thể nên kèm hướng thay thế an toàn.

Khi reference dùng ngôn ngữ quy phạm nhất quán, guide có ví dụ chạy được và CI kiểm tra doctest, người dùng có thể dựa vào tài liệu như một phần của hợp đồng sản phẩm. Điều đó giúp engine thay đổi cách thực thi bên trong mà vẫn giữ những bảo đảm mà người viết đặc tả cần.
