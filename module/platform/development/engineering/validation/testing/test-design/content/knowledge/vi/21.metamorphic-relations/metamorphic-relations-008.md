# Kết hợp oracle từng phần với quan hệ biến đổi để tăng khả năng phát hiện lỗi

Trong nhiều bài toán, người kiểm thử không thể biết chính xác toàn bộ đầu ra cho mọi đầu vào. Một báo cáo có thể được tổng hợp từ hàng nghìn bản ghi; kết quả tìm kiếm phụ thuộc dữ liệu thay đổi; hệ thống đề xuất dùng mô hình phức tạp; hoặc một dịch vụ tính toán dựa trên quy tắc và dữ liệu tham chiếu khó tự tính lại. Khi không có expected result đầy đủ, việc kiểm tra chỉ dựa trên một vài ví dụ cố định sẽ để lại khoảng trống lớn.

Có thể tăng khả năng phát hiện lỗi bằng cách kết hợp hai nguồn kiểm chứng:

- **Oracle từng phần (partial oracle):** xác minh những phần đầu ra mà ta biết chắc, như cấu trúc, trường bắt buộc, giới hạn, tổng số phần tử hoặc một số giá trị đã xác định.
- **Quan hệ biến đổi (metamorphic relation):** xác minh mối quan hệ phải đúng giữa kết quả của nhiều lần chạy có đầu vào liên hệ với nhau.

Ví dụ, với API phân trang, có thể không biết trước toàn bộ thứ tự và nội dung mọi bản ghi trong một tập dữ liệu lớn. Tuy vậy, ta vẫn biết rằng khi giữ nguyên truy vấn và snapshot dữ liệu, việc thay đổi kích thước trang không được làm mất hoặc nhân đôi bản ghi trong kết quả tổng hợp. Đồng thời, mỗi phản hồi phải có cấu trúc đúng, số lượng bản ghi trong trang không vượt page size và tổng số bản ghi phải nhất quán.

Kết hợp hai cách này giúp kiểm thử cả tính hợp lệ của từng đầu ra lẫn tính nhất quán giữa các đầu ra liên quan. Chúng đặc biệt hữu ích khi oracle đầy đủ khó xây dựng, tốn kém hoặc không khả thi.

Sau bài học, người học có thể:

- Giải thích oracle đầy đủ, oracle từng phần và vấn đề oracle.
- Xác định phần đầu ra có thể kiểm tra chính xác và phần cần kiểm tra bằng quan hệ.
- Xây dựng quan hệ biến đổi gồm đầu vào gốc, phép biến đổi, điều kiện áp dụng và quan hệ đầu ra mong đợi.
- Kết hợp assertion từng phần với quan hệ giữa các lần chạy.
- Thiết kế test cho phân trang, lọc, tổng hợp, chuẩn hóa và xử lý dữ liệu.
- Nhận diện quan hệ sai, giả định ẩn và các yếu tố gây nhiễu.
- Phân tích lỗi khi quan hệ bị vi phạm và lưu bằng chứng có thể tái lập.

## 1. Vấn đề oracle trong kiểm thử

Oracle là nguồn hoặc cơ chế xác định kết quả thực tế có đúng với kết quả mong đợi hay không. Trong test case thông thường, oracle thường là một expected result cụ thể được tính từ yêu cầu.

Ví dụ:

```text
Input:  subtotal = 200.000, discount = 20.000
Expected: payable = 180.000
```

Ở đây expected result dễ tính và có thể kiểm tra trực tiếp.

Nhưng có những hệ thống mà việc tính toàn bộ kết quả mong đợi khó hơn nhiều:

- Báo cáo tổng hợp dữ liệu lớn, có nhiều phép biến đổi và quy tắc làm tròn.
- Công cụ tìm kiếm hoặc đề xuất, trong đó thứ hạng phụ thuộc nhiều tín hiệu.
- Mô hình học máy hoặc thuật toán heuristic.
- Hệ thống chuyển đổi dữ liệu phức tạp, có nhiều định dạng và quy tắc tương thích.
- Dịch vụ tích hợp bên ngoài mà nhóm không biết toàn bộ thuật toán nội bộ.

Đây là một dạng **oracle problem**: khó hoặc tốn kém để xác định chính xác đầu ra đúng cho mọi đầu vào. Điều đó không có nghĩa là không thể kiểm thử. Ta có thể kiểm tra một phần đầu ra đã biết và các quan hệ cần được bảo toàn khi đầu vào thay đổi theo cách xác định.

### 1.1. Oracle đầy đủ và oracle từng phần

| Loại oracle | Nội dung kiểm tra | Ví dụ |
|---|---|---|
| Oracle đầy đủ | Toàn bộ đầu ra phải bằng expected result | Tổng tiền của giỏ có ba mặt hàng với quy tắc đơn giản |
| Oracle từng phần | Một tập thuộc tính hoặc trường đã biết phải đúng | Báo cáo có đủ cột, đúng mã tiền tệ, tổng số dòng hợp lệ |
| Oracle quan hệ | Hai hay nhiều lần chạy phải thỏa quan hệ đầu ra | Đổi page size không làm thay đổi tập bản ghi tổng hợp |

Oracle từng phần và oracle quan hệ có thể dùng cùng lúc. Ví dụ, kiểm tra mỗi trang có schema đúng (partial oracle), rồi ghép các trang với nhau để kiểm tra không thiếu và không trùng bản ghi (metamorphic relation).

### 1.2. Partial oracle không phải là assertion yếu tùy tiện

Oracle từng phần phải dựa trên điều đã biết chắc từ hợp đồng hoặc quy tắc. Ví dụ:

- `status` phải thuộc enum được công bố.
- `currency` phải là mã tiền tệ được yêu cầu.
- Số phần tử trong trang không vượt `pageSize`.
- `totalCount` không âm và nhất quán với tập dữ liệu snapshot.
- Các trường định danh bắt buộc không được rỗng.

Một assertion như “response không null” có thể hữu ích ở mức smoke, nhưng thường quá yếu để làm oracle từng phần cho chức năng. Hãy chọn thuộc tính có ý nghĩa và có căn cứ.

## 2. Quan hệ biến đổi (metamorphic relation) là gì?

Kiểm thử quan hệ biến đổi (metamorphic testing) kiểm tra cách đầu ra thay đổi hoặc được bảo toàn khi đầu vào được biến đổi theo một quy tắc đã biết.

Thay vì phải biết chính xác `f(x)`, ta có thể biết quan hệ giữa `f(x)` và `f(T(x))`, trong đó:

- `x` là đầu vào gốc.
- `T` là phép biến đổi đầu vào.
- `f` là hệ thống hoặc hàm đang kiểm thử.
- `R` là quan hệ đầu ra mong đợi.

Biểu diễn tổng quát:

\[
R\big(f(x),\ f(T(x))\big) = \text{true}
\]

Quan hệ có thể yêu cầu hai đầu ra bằng nhau, một đầu ra là tập con của đầu ra kia, một giá trị không đổi, một đại lượng tăng/giảm theo quy tắc, hoặc hai kết quả có quan hệ toán học cụ thể.

### 2.1. Ví dụ đơn giản: tính tổng không phụ thuộc thứ tự

Giả sử hàm tính tổng danh sách số:

```text
sum([10, 20, 30]) = 60
sum([30, 10, 20]) = 60
```

Không cần tính lại expected result cho mọi hoán vị. Nếu `T` chỉ hoán vị thứ tự phần tử, quan hệ là:

```text
sum(x) == sum(permutation(x))
```

Điều kiện áp dụng: phép tính là tổng thông thường, không có logic phụ thuộc thứ tự, không có thay đổi dữ liệu giữa hai lần chạy và không có sai số làm tròn khiến kết quả biểu diễn khác nhau. Với số thực dấu phẩy động, cần xác định tolerance phù hợp hoặc dùng kiểu số chính xác theo hợp đồng.

### 2.2. Ví dụ: chuẩn hóa là idempotent

Một hàm chuẩn hóa mã định danh có thể yêu cầu:

```text
normalize(normalize(value)) == normalize(value)
```

Sau khi dữ liệu đã được chuẩn hóa một lần, chuẩn hóa lần thứ hai không được làm thay đổi thêm. Quan hệ này giúp phát hiện lỗi như trim lặp sai, thêm tiền tố nhiều lần hoặc biến đổi chữ hoa/thường không ổn định.

Điều kiện áp dụng: phép chuẩn hóa được định nghĩa là phép chuẩn hóa dạng canonical và không phụ thuộc trạng thái ngoài hoặc thời gian.

## 3. Thành phần của một quan hệ biến đổi tốt

Không phải mọi biến đổi đầu vào đều tạo ra một quan hệ đúng. Cần định nghĩa đủ điều kiện để quan hệ không tạo false positive.

Một quan hệ nên có:

1. **Đầu vào gốc (source input):** dữ liệu ban đầu dùng để chạy hệ thống.
2. **Điều kiện áp dụng (preconditions):** miền dữ liệu, trạng thái và giả định cần đúng.
3. **Phép biến đổi (input transformation):** cách tạo đầu vào liên quan từ đầu vào gốc.
4. **Đầu vào theo sau (follow-up input):** dữ liệu sau biến đổi.
5. **Quan hệ đầu ra (output relation):** điều phải đúng giữa các kết quả.
6. **Phần oracle từng phần:** các thuộc tính có thể xác minh trực tiếp trên từng kết quả.
7. **Bằng chứng và giới hạn:** dữ liệu, snapshot, tolerance và yếu tố cần kiểm soát.

### 3.1. Mẫu mô tả

```text
MR ID:
Mục tiêu:
Source input:
Preconditions:
Input transformation:
Follow-up input:
Partial oracle trên từng output:
Metamorphic relation giữa các output:
Các yếu tố phải giữ nguyên:
Expected behavior nếu quan hệ bị vi phạm:
Evidence/replay data:
```

### 3.2. Quan hệ phải xuất phát từ quy tắc có căn cứ

Ví dụ “thêm một bộ lọc thì kết quả không thể tăng” chỉ đúng nếu bộ lọc mới thực sự thu hẹp điều kiện, cùng dữ liệu, cùng quyền, cùng snapshot và không có cơ chế thay đổi kết quả khác. Nếu bộ lọc mới là OR hoặc thay đổi cách nhóm dữ liệu, quan hệ tập con có thể không còn đúng.

Hãy ghi rõ giả định và đối chiếu với đặc tả. Không biến một trực giác hợp lý thành oracle nếu chưa xác nhận quy tắc.

## 4. Kết hợp partial oracle với metamorphic relation

Hai kỹ thuật bổ sung cho nhau theo hai hướng:

- Partial oracle kiểm tra từng lần chạy có đáp ứng những điều kiện đã biết không.
- Metamorphic relation kiểm tra các lần chạy có nhất quán với nhau theo quy tắc biến đổi không.

### 4.1. Mô hình kiểm tra kết hợp

```mermaid
flowchart TD
    A[Chọn source input x] --> B[Chạy hệ thống với x]
    B --> C[Partial oracle trên output y]
    A --> D[Áp dụng biến đổi T(x)]
    D --> E[Chạy hệ thống với T(x)]
    E --> F[Partial oracle trên output y']
    C --> G[So sánh theo metamorphic relation R]
    F --> G
    G --> H{Mọi assertion đều đúng?}
    H -->|Có| I[Ghi nhận bằng chứng cho quan hệ đã thử]
    H -->|Không| J[Phân tích lỗi, lưu replay và thu hẹp dữ liệu]
```

### 4.2. Ví dụ kết hợp

Giả sử API tạo báo cáo có nhiều trường và phép tính phức tạp. Ta chưa có oracle độc lập cho mọi giá trị, nhưng biết:

- Response phải có `reportId`, `currency`, `rows` và `totalCount`.
- `totalCount` phải bằng số bản ghi trong tập kết quả đã truy xuất đủ trang.
- Mọi dòng phải có `recordId` duy nhất.
- Khi giữ nguyên snapshot và truy vấn, thay đổi page size không làm thay đổi tập bản ghi cuối cùng.

Partial oracle kiểm tra schema, currency, kiểu dữ liệu, ID không rỗng và không trùng trong từng kết quả. Metamorphic relation kiểm tra tập ID sau khi ghép các trang bằng nhau giữa page size 10 và page size 25.

Ngay cả khi không biết toàn bộ thứ tự và nội dung báo cáo đúng, ta vẫn có thể phát hiện lỗi mất bản ghi, lặp bản ghi, đếm sai hoặc phân trang không nhất quán.

## 5. Ví dụ chi tiết: kiểm thử phân trang

Phân trang là một trường hợp phù hợp vì thường khó viết expected result đầy đủ cho mọi tập dữ liệu, nhưng có các quan hệ mạnh giữa những cách truy vấn tương đương.

### 5.1. Điều kiện và giả định

Giả sử API hỗ trợ:

```text
GET /records?page=1&pageSize=10&sort=id
```

Các điều kiện cần giữ:

- Cùng truy vấn lọc và cùng quyền truy cập.
- Cùng snapshot hoặc dữ liệu không thay đổi trong thời gian lấy các trang.
- Có thứ tự sắp xếp xác định và khóa phụ duy nhất để tránh bản ghi đổi vị trí giữa các trang.
- Không có giới hạn hoặc chính sách đặc biệt khiến page size lớn bị cắt mà không báo.

Nếu không có snapshot ổn định hoặc dữ liệu đang thay đổi, việc ghép nhiều trang có thể khác nhau một cách hợp lệ. Khi đó cần kiểm tra hợp đồng nhất quán riêng.

### 5.2. Quan hệ biến đổi

Phép biến đổi đầu vào: thay đổi `pageSize` từ 10 thành 25, giữ nguyên filter, sort, quyền và snapshot.

Quan hệ đầu ra:

```text
concat(all pages with pageSize=10).recordIds
    == concat(all pages with pageSize=25).recordIds
```

Nếu thứ tự sắp xếp là xác định, có thể so sánh cả chuỗi ID. Nếu hợp đồng chỉ đảm bảo cùng tập bản ghi mà không đảm bảo thứ tự, so sánh tập ID và kiểm tra không trùng riêng.

### 5.3. Partial oracle cho từng trang

- `items` là mảng.
- `items.length <= pageSize`.
- `totalCount` là số nguyên không âm.
- Mỗi item có `recordId` không rỗng.
- `page` và `pageSize` trong response khớp yêu cầu hoặc phản ánh chính sách chuẩn hóa được công bố.
- Không có ID trùng trong một trang.

### 5.4. Test case mẫu

| ID | Source input | Biến đổi | Partial oracle | Quan hệ mong đợi |
|---|---|---|---|---|
| MR-PAGE-01 | `pageSize=10` | `pageSize=25` | Schema đúng; item count trong giới hạn; ID không rỗng | Ghép tất cả trang phải có cùng chuỗi ID nếu sort ổn định |
| MR-PAGE-02 | `pageSize=10` | `pageSize=1` | `totalCount` là số nguyên không âm | Tập ID cuối cùng giống nhau; không mất hoặc trùng |
| MR-PAGE-03 | `page=1` | Truy xuất trang tiếp theo tuần tự | Mỗi trang có metadata hợp lệ | Các trang không giao nhau về ID nếu mỗi bản ghi chỉ xuất hiện một lần |

### 5.5. Lỗi có thể phát hiện

- Bỏ sót bản ghi ở ranh giới trang.
- Lặp một bản ghi ở hai trang liên tiếp.
- Offset hoặc cursor được tính sai khi page size thay đổi.
- `totalCount` không nhất quán với dữ liệu trả về.
- Sort không ổn định khiến bản ghi dịch chuyển hoặc biến mất giữa các trang.

Nếu phát hiện khác biệt, lưu snapshot ID, truy vấn, sort key, page size, toàn bộ page token/cursor và danh sách ID từng trang. Chỉ lưu trang đầu thường chưa đủ để tái hiện lỗi.

## 6. Quan hệ thu hẹp kết quả khi thêm bộ lọc

Một quan hệ thường gặp trong tìm kiếm là thêm điều kiện AND phải tạo ra tập kết quả bằng hoặc nhỏ hơn tập ban đầu.

Giả sử:

- `Q` là truy vấn gốc.
- `P` là điều kiện lọc bổ sung.
- `Q'` là `Q AND P`.

Nếu dữ liệu, quyền và snapshot không đổi, quan hệ là:

\[
Results(Q') \subseteq Results(Q)
\]

Do đó:

\[
|Results(Q')| \leq |Results(Q)|
\]

### 6.1. Ví dụ

Truy vấn gốc trả về tất cả đơn hàng của một khách hàng. Truy vấn biến đổi thêm điều kiện `status = PAID`. Kết quả mới phải là tập con của kết quả gốc; mọi đơn trả về phải có trạng thái `PAID`.

Partial oracle:

- Mỗi kết quả có `orderId`.
- `status` thuộc enum hợp lệ.
- Mọi kết quả của truy vấn mới có `status=PAID`.
- `totalCount` không âm.

Metamorphic relation:

- Tập ID sau lọc là tập con của tập ID ban đầu.
- Số lượng kết quả sau lọc không lớn hơn số lượng ban đầu.

### 6.2. Điều kiện cần chú ý

Quan hệ này chỉ đúng nếu bộ lọc mới là điều kiện thu hẹp theo AND. Nó có thể sai nếu:

- Truy vấn thay đổi từ AND sang OR.
- Hai truy vấn chạy trên snapshot khác nhau.
- Quyền truy cập thay đổi giữa hai lần chạy.
- Một bộ lọc kích hoạt chế độ tìm kiếm khác hoặc mở rộng kết quả liên quan.
- Phân trang chỉ so sánh một trang thay vì toàn bộ tập kết quả.

Với kết quả phân trang, nên so sánh tập kết quả đầy đủ hoặc dùng cursor/snapshot tương ứng; không suy luận tập con từ riêng trang đầu.

## 7. Quan hệ bất biến với hoán vị dữ liệu đầu vào

Một số phép xử lý phải độc lập với thứ tự đầu vào. Đây là nguồn quan hệ biến đổi đơn giản và hiệu quả.

Ví dụ với API tổng hợp số liệu:

- Source input là danh sách giao dịch `x`.
- Biến đổi là hoán vị thứ tự các giao dịch.
- Quan hệ là tổng theo từng loại tiền và số lượng giao dịch không đổi.

```text
aggregate(x).count == aggregate(permutation(x)).count
aggregate(x).totals == aggregate(permutation(x)).totals
```

### 7.1. Partial oracle

- Response có schema đúng.
- Mỗi loại tiền là mã được hỗ trợ.
- Số lượng giao dịch không âm.
- Các tổng không phải giá trị không hợp lệ như NaN hoặc vô cực nếu hợp đồng cấm.
- Các nhóm có khóa định danh duy nhất.

### 7.2. Các trường hợp cần xác định trước

- Nếu thứ tự đầu vào có ý nghĩa nghiệp vụ, không được áp dụng quan hệ bất biến thứ tự.
- Nếu kết quả dùng số thực, phép cộng có thể không giao hoán tuyệt đối do sai số biểu diễn. Dùng số thập phân chính xác, số nguyên theo đơn vị nhỏ nhất hoặc tolerance đã được xác nhận.
- Nếu có giao dịch trùng ID, cần xác định hệ thống deduplicate hay tính mỗi dòng; không giả định.
- Nếu xử lý theo batch hoặc thời gian, hoán vị có thể ảnh hưởng giới hạn batch hoặc thứ tự sự kiện.

### 7.3. Test case mẫu

| ID | Đầu vào gốc | Biến đổi | Partial oracle | Quan hệ |
|---|---|---|---|---|
| MR-AGG-01 | 100 giao dịch cố định | Hoán vị thứ tự | Schema, currency và count hợp lệ | Tổng theo currency không đổi |
| MR-AGG-02 | Danh sách có nhiều nhóm | Đảo ngược danh sách | Khóa nhóm duy nhất | Tập nhóm và giá trị từng nhóm không đổi |
| MR-AGG-03 | Danh sách có một phần tử | Thêm phần tử có giá trị 0 nếu miền cho phép | Count tăng đúng một | Tổng không đổi, count tăng một |

MR-AGG-03 chỉ đúng nếu giao dịch giá trị 0 được phép và được tính vào count. Điều kiện này cần được xác nhận trước khi dùng.

## 8. Quan hệ với dữ liệu trùng và nhân bản đầu vào

Nhân bản đầu vào có thể tạo quan hệ đầu ra, nhưng phải hiểu rõ semantics của hệ thống.

Ví dụ với hàm tính tổng danh sách số, nếu thêm một phần tử `v`, tổng mới phải bằng tổng cũ cộng `v`:

\[
sum(x \mathbin{+!!+} [v]) = sum(x) + v
\]

Với API nhập giao dịch, điều này chỉ đúng nếu mỗi dòng đầu vào đại diện cho một giao dịch riêng và hệ thống không deduplicate theo ID. Nếu API dùng idempotency key hoặc chống trùng, gửi lại cùng bản ghi có thể phải giữ nguyên số lượng giao dịch.

Vì vậy, cần phân biệt:

- Thêm một phần tử mới với định danh mới.
- Gửi lại cùng phần tử cùng định danh.
- Gửi lại cùng yêu cầu với idempotency key.
- Tạo bản sao có nội dung giống nhau nhưng định danh khác.

Partial oracle có thể kiểm tra số lượng bản ghi, ID, trạng thái và tổng. Quan hệ biến đổi phải dựa trên quy tắc xử lý trùng đã được xác nhận.

## 9. Quan hệ idempotence và round-trip

### 9.1. Idempotence

Một thao tác `g` là idempotent nếu áp dụng nhiều lần không làm thay đổi kết quả sau lần đầu:

\[
g(g(x)) = g(x)
\]

Ví dụ:

- Chuẩn hóa một mã định danh.
- Đặt một cấu hình về trạng thái đã chỉ định.
- Gửi lại yêu cầu có idempotency key theo hợp đồng thanh toán.

Không phải mọi thao tác đều idempotent. `incrementCounter()` hoặc `appendRecord()` thường không idempotent. Không áp đặt quan hệ này nếu hợp đồng không yêu cầu.

### 9.2. Round-trip

Với cặp chuyển đổi encode/decode, quan hệ có thể là:

```text
decode(encode(x)) == x
```

Quan hệ này cần điều kiện về miền dữ liệu và encoding. Nếu quá trình chuyển đổi có chuẩn hóa hoặc mất thông tin được thiết kế có chủ đích, quan hệ đúng có thể là:

```text
decode(encode(x)) == canonicalize(x)
```

Ví dụ với ngày giờ, round-trip có thể chuẩn hóa về UTC; so sánh phải theo instant hoặc quy tắc timezone đã xác định, không nhất thiết so sánh chuỗi ban đầu.

### 9.3. Partial oracle cho round-trip

Ngay cả khi không so sánh toàn bộ đối tượng, có thể kiểm tra:

- Loại dữ liệu và schema được bảo toàn.
- Trường định danh không đổi.
- Các trường bắt buộc không mất.
- Giá trị đã chuẩn hóa tuân theo định dạng công bố.
- Không xuất hiện trường hoặc ký tự ngoài hợp đồng.

Quan hệ round-trip kiểm tra tính nhất quán giữa hai phép chuyển đổi; partial oracle kiểm tra các thuộc tính riêng của từng bước.

## 10. Quan hệ đơn điệu và biến đổi theo tỷ lệ

Một số chức năng có quan hệ tăng/giảm có thể dự đoán, nhưng cần thận trọng với ngưỡng, làm tròn và chính sách giới hạn.

### 10.1. Quan hệ đơn điệu

Nếu tăng một đầu vào mà các điều kiện khác giữ nguyên, đầu ra có thể phải không giảm hoặc không tăng theo quy tắc.

Ví dụ:

- Tăng số lượng đặt hàng không được làm tổng tiền trước giảm giá giảm, nếu đơn giá cố định và không có chiết khấu theo bậc.
- Tăng số lượng kết quả yêu cầu trong API không được làm số lượng trả về vượt giới hạn page size.
- Thêm điều kiện lọc AND không được làm tập kết quả rộng hơn.

Không áp dụng quan hệ đơn điệu một cách máy móc nếu có chiết khấu theo bậc, giá động, giới hạn, thuế lũy tiến hoặc chính sách thay đổi theo ngưỡng.

### 10.2. Quan hệ tỷ lệ

Nếu một hàm tuyến tính theo một tham số trong miền xác định, có thể kiểm tra quan hệ tỷ lệ. Ví dụ, chi phí lưu trữ theo dung lượng với đơn giá cố định và không có mức tối thiểu:

```text
cost(2 * size) == 2 * cost(size)
```

Điều kiện: không có phí cố định, làm tròn theo bậc, mức tối thiểu hoặc giới hạn. Nếu có các yếu tố đó, cần thay đổi quan hệ cho phù hợp hoặc không dùng MR này.

### 10.3. Tolerance và số học

Với số thực, quan hệ có thể dùng tolerance:

\[
|y_1 - y_2| \leq \epsilon
\]

Giá trị `epsilon` phải dựa trên độ chính xác được hợp đồng cho phép, không chọn tùy tiện để test luôn pass. Với tiền tệ, ưu tiên đơn vị nhỏ nhất hoặc kiểu decimal theo quy tắc làm tròn của sản phẩm.

## 11. Quan hệ biến đổi cho tìm kiếm và xếp hạng

Tìm kiếm thường khó có oracle đầy đủ vì kết quả phụ thuộc chỉ mục, ranking, đồng nghĩa, cá nhân hóa và dữ liệu thay đổi. Có thể dùng partial oracle và MR để kiểm tra các thuộc tính đã biết.

Ví dụ:

- Truy vấn có bộ lọc danh mục phải chỉ trả về sản phẩm thuộc danh mục đó.
- Thêm điều kiện AND cụ thể phải thu hẹp hoặc giữ nguyên tập kết quả.
- Cùng truy vấn và cùng snapshot phải có cùng tập ID nếu dịch vụ được cam kết deterministic.
- Thay đổi page size không được làm mất hoặc nhân đôi ID.

Partial oracle:

- Mỗi kết quả có ID, tên và trường giá cần thiết.
- Giá không âm nếu miền nghiệp vụ quy định.
- Danh mục của kết quả phù hợp bộ lọc.
- Ranking score nằm trong miền được công bố nếu có.

Không khẳng định thứ tự xếp hạng phải bất biến khi hệ thống có cá nhân hóa, thử nghiệm A/B hoặc ranking ngẫu nhiên. Khi đó, cần cố định người dùng, phiên bản mô hình, feature flag và seed nếu hệ thống hỗ trợ; nếu không, chỉ kiểm tra các quan hệ ổn định mà hợp đồng bảo đảm.

## 12. Quan hệ biến đổi cho chuyển đổi và chuẩn hóa dữ liệu

Các pipeline nhập/xuất dữ liệu thường có thể kiểm tra bằng một phần oracle và các quan hệ round-trip, idempotence hoặc bảo toàn thông tin.

### 12.1. Chuẩn hóa văn bản

Ví dụ với hàm trim khoảng trắng đầu/cuối:

```text
trim("  hello  ") == trim("hello")
trim(trim(x)) == trim(x)
```

Partial oracle:

- Kết quả là chuỗi.
- Không còn khoảng trắng ở hai đầu nếu quy tắc yêu cầu.
- Nội dung bên trong không bị thay đổi ngoài chính sách.
- Chuỗi rỗng vẫn được xử lý đúng theo hợp đồng.

Với Unicode, cần xác định dạng chuẩn hóa NFC/NFD hoặc quy tắc tương đương. Không giả định hai chuỗi nhìn giống nhau luôn được xem là giống nhau trong mọi miền, đặc biệt với mật khẩu, chữ ký hoặc mã định danh.

### 12.2. Chuyển đổi định dạng

Với CSV → JSON → CSV, không nhất thiết văn bản đầu ra giống từng byte với đầu vào vì dấu nháy, thứ tự trường hoặc line ending có thể được chuẩn hóa. Quan hệ phù hợp có thể là dữ liệu sau round-trip tương đương về trường và giá trị theo dialect được hỗ trợ.

Partial oracle kiểm tra schema, kiểu và số dòng; MR kiểm tra các giá trị nghiệp vụ được bảo toàn qua chuỗi chuyển đổi.

### 12.3. Ảnh hoặc dữ liệu đa phương tiện

Nếu xử lý ảnh, kích thước hoặc metadata có thể được kiểm tra từng phần dù không có expected image chính xác. Ví dụ, phép resize phải tạo ảnh có chiều rộng/chiều cao theo yêu cầu; phép đổi định dạng không được làm mất orientation metadata nếu hợp đồng yêu cầu giữ; resize cùng tỷ lệ phải bảo toàn tỷ lệ khung hình trong tolerance xác định.

Không dùng quan hệ “ảnh đầu ra phải giống hệt” nếu thuật toán nén hoặc xử lý có tính mất dữ liệu. Cần chọn quan hệ phù hợp với mục tiêu và chất lượng được cam kết.

## 13. Kết hợp nhiều quan hệ và oracle từng phần

Một đầu vào có thể tham gia nhiều quan hệ. Kết hợp chúng giúp kiểm tra nhiều góc độ nhưng cần tránh tạo các assertion trùng lặp hoặc mâu thuẫn.

Ví dụ với API báo cáo phân trang:

1. Schema của mỗi response hợp lệ.
2. `items.length` không vượt page size.
3. ID trong mỗi trang không trùng.
4. Ghép tất cả trang theo cùng snapshot tạo tập ID duy nhất.
5. Thay page size không đổi tập ID.
6. Thêm filter AND tạo tập kết quả là tập con.
7. `totalCount` phù hợp với số bản ghi đầy đủ.

Các assertion này bao phủ cấu trúc, tính nhất quán trong một response, tính nhất quán giữa nhiều response và quan hệ với biến đổi truy vấn.

### 13.1. Quan hệ có thể kết hợp theo chuỗi

Nếu `T1` và `T2` là hai phép biến đổi có điều kiện rõ, có thể kiểm tra:

```text
x -> T1(x) -> T2(T1(x))
```

Ví dụ chuẩn hóa văn bản rồi encode. Tuy nhiên, không suy ra rằng quan hệ giữa đầu vào và đầu ra của `T2` luôn giữ nguyên nếu `T1` thay đổi miền hoặc ý nghĩa dữ liệu. Cần xác định quan hệ hợp thành và điều kiện cho từng bước.

### 13.2. Tránh oracle vòng tròn

Không tính expected relation bằng cách gọi lại chính hàm hoặc module đang kiểm thử. Ví dụ, nếu test kiểm tra `normalize(normalize(x)) == normalize(x)`, việc gọi cùng một hàm hai lần vẫn có thể bỏ sót lỗi nếu hàm luôn trả một giá trị sai nhưng ổn định.

Hãy kết hợp thêm partial oracle độc lập, ví dụ định dạng canonical phải phù hợp regex/hợp đồng, không mất ký tự được phép, hoặc một số fixture có kết quả đã biết.

## 14. Quy trình thiết kế test kết hợp

### Bước 1: xác định phần nào có oracle đầy đủ

Liệt kê các trường, trạng thái hoặc quy tắc có thể xác minh chính xác. Không cố tạo expected result cho phần mà nhóm chưa hiểu hoặc không có nguồn đáng tin cậy.

### Bước 2: xác định phần chưa có oracle đầy đủ

Ghi rõ vì sao khó biết đầu ra: độ phức tạp thuật toán, dữ liệu lớn, mô hình bên ngoài, ranking động hoặc quy tắc chưa rõ. Phân biệt khó tính expected với thiếu đặc tả; metamorphic testing không thay thế việc làm rõ yêu cầu.

### Bước 3: xác định quan hệ biến đổi

Tìm phép biến đổi có ý nghĩa: hoán vị, thêm/bớt phần tử, thay page size, thêm filter, chuẩn hóa, encode/decode, thay đổi tỷ lệ hoặc lặp thao tác idempotent.

### Bước 4: xác định precondition

Ghi các điều kiện cần giữ: cùng snapshot, cùng quyền, cùng locale, cùng cấu hình, cùng version, cùng seed hoặc cùng trạng thái ban đầu.

### Bước 5: xác định partial oracle

Chọn các trường và bất biến có expected rõ: schema, enum, miền giá trị, ID, số lượng, trạng thái, không có tác động phụ.

### Bước 6: xác định quan hệ đầu ra

Nêu rõ bằng nhau, tập con, không đổi, đơn điệu, tỷ lệ, round-trip hoặc idempotence. Xác định so sánh theo thứ tự hay theo tập, có tolerance hay không.

### Bước 7: sinh source input và follow-up input

Chọn dữ liệu đại diện và dữ liệu biên. Dùng generator để tạo nhiều nguồn và biến thể nếu phù hợp; lưu seed hoặc dữ liệu cụ thể.

### Bước 8: chạy cả hai lần và kiểm tra

Thực thi hệ thống với source input và follow-up input trong điều kiện tương đương. Áp dụng partial oracle cho từng output rồi kiểm tra quan hệ giữa chúng.

### Bước 9: phân tích vi phạm

Nếu MR thất bại, chưa thể kết luận ngay lần chạy nào sai. Kiểm tra dữ liệu đầu vào, điều kiện, trạng thái, snapshot, output từng phần và các nguồn biến động.

### Bước 10: lưu regression test và truy vết

Lưu input gốc, phép biến đổi, input theo sau, output, assertion thất bại và bằng chứng. Nếu lỗi được xác nhận, chuyển thành test hồi quy với dữ liệu ổn định.

## 15. Mẫu test case kết hợp partial oracle và MR

| Trường | Ví dụ |
|---|---|
| Test ID | MR-PAGE-01 |
| Mục tiêu | Xác minh tập bản ghi không phụ thuộc page size |
| Yêu cầu liên quan | API phân trang theo snapshot và sort ổn định |
| Source input | Query Q, pageSize=10, snapshot S |
| Preconditions | Cùng quyền, filter, sort, snapshot S; dữ liệu không đổi |
| Transformation | Thay pageSize=10 thành 25 |
| Follow-up input | Query Q, pageSize=25, snapshot S |
| Partial oracle | Schema hợp lệ; page size không vượt giới hạn; ID không rỗng; totalCount không âm |
| Metamorphic relation | Chuỗi ID ghép từ mọi trang phải bằng nhau giữa hai page size |
| Expected result | Mọi partial assertion và quan hệ đều đúng |
| Evidence | Snapshot ID, page token, danh sách ID từng trang, response và thời điểm |
| Failure handling | Lưu cả hai lần chạy, so sánh trang đầu tiên khác nhau và tạo replay |

## 16. Những sai lầm thường gặp

**Dùng MR mà không nêu precondition.** Hai lần chạy khác snapshot hoặc quyền có thể tạo kết quả khác hợp lệ. Hãy kiểm soát điều kiện trước khi so sánh.

**Chọn quan hệ theo trực giác.** Không phải mọi phép biến đổi đều phải giữ nguyên đầu ra. Cần căn cứ vào hợp đồng và semantics.

**Chỉ so sánh hai output mà không kiểm tra từng output.** Hai output có thể cùng sai theo một cách. Partial oracle độc lập giúp phát hiện một số lỗi chung.

**Partial oracle quá yếu.** Chỉ kiểm tra response không rỗng không chứng minh dữ liệu hợp lệ. Chọn các thuộc tính có ý nghĩa.

**Dùng cùng logic SUT để tạo expected relation.** Điều này tạo oracle vòng tròn. Hãy viết quan hệ độc lập dựa trên quy tắc.

**So sánh thứ tự khi hợp đồng không đảm bảo thứ tự.** Dùng tập hoặc multiset khi thứ tự không có ý nghĩa; chỉ so sánh chuỗi khi sort ổn định được cam kết.

**Bỏ qua số học và tolerance.** Số thực, làm tròn và timezone có thể tạo sai khác hợp lệ. Xác định độ chính xác và chuẩn hóa trước khi so sánh.

**Không lưu đầu vào gốc và biến thể.** Khi quan hệ thất bại, cần cả hai bộ dữ liệu và output để tái lập.

**Coi MR thất bại là đã xác định nguyên nhân.** MR chỉ chỉ ra quan hệ không đúng; cần điều tra từng lần chạy và các giả định.

**Bỏ qua hành vi ngẫu nhiên hoặc cá nhân hóa.** Ranking, đề xuất và mô hình xác suất có thể không deterministic. Cần quan hệ thống kê hoặc cố định môi trường nếu có thể.

## 17. Checklist đánh giá quan hệ biến đổi

Trước khi dùng MR trong bộ test, hãy kiểm tra:

- Có biết chính xác mục tiêu và giới hạn của oracle hiện tại không?
- Partial oracle có dựa trên hợp đồng hoặc quy tắc đã xác nhận không?
- Source input và follow-up input có thể tái tạo không?
- Phép biến đổi có ý nghĩa và có precondition rõ không?
- Các yếu tố phải giữ nguyên đã được cố định chưa?
- Quan hệ đầu ra có đúng theo semantics và được diễn đạt rõ không?
- So sánh theo thứ tự, tập, multiset hay tolerance đã được xác định chưa?
- Mỗi output có được kiểm tra riêng bằng partial oracle không?
- Quan hệ có độc lập với logic triển khai đang kiểm thử không?
- Có xem xét nondeterminism, dữ liệu thay đổi, cache và trạng thái không?
- Khi thất bại, có lưu cả source, transformation, follow-up và hai output không?
- Có thể thu hẹp trường hợp lỗi và chuyển thành regression test không?

## 18. Tự kiểm tra kiến thức

1. Oracle đầy đủ khác oracle từng phần ở điểm nào?
2. Metamorphic relation giúp gì khi không biết chính xác toàn bộ expected output?
3. Vì sao đổi page size chỉ có thể dùng làm phép biến đổi hợp lệ khi giữ cùng snapshot, filter và sort?
4. Nếu thêm filter AND, vì sao tập kết quả phải là tập con của kết quả ban đầu?
5. Quan hệ `normalize(normalize(x)) == normalize(x)` kiểm tra điều gì và cần partial oracle nào để tránh oracle vòng tròn?
6. Nếu hai output vi phạm quan hệ biến đổi, có thể kết luận ngay output thứ hai sai không?
7. Khi nào không nên áp dụng quan hệ hoán vị bất biến cho dữ liệu đầu vào?

**Gợi ý trả lời:**

1. Oracle đầy đủ kiểm tra toàn bộ kết quả; oracle từng phần kiểm tra một tập thuộc tính hoặc trường đã biết chắc.
2. Nó cung cấp expected relation giữa nhiều lần chạy có đầu vào liên hệ, dù không cần biết chính xác toàn bộ từng output.
3. Vì dữ liệu thay đổi, quyền hoặc thứ tự không ổn định có thể làm tập kết quả khác hợp lệ; khi đó khác biệt không nhất thiết là lỗi phân trang.
4. Vì điều kiện AND bổ sung chỉ giữ các phần tử thỏa cả điều kiện cũ và điều kiện mới, nên không thể thêm phần tử ngoài tập ban đầu.
5. Nó kiểm tra tính idempotent của chuẩn hóa. Partial oracle có thể kiểm tra định dạng canonical, trường không bị mất và các fixture có kết quả chuẩn đã biết.
6. Không. Có thể output gốc sai, output theo sau sai, hoặc precondition không được giữ. Cần kiểm tra từng output bằng oracle từng phần và điều tra điều kiện.
7. Khi thứ tự có ý nghĩa nghiệp vụ, ảnh hưởng thứ tự ưu tiên, xử lý sự kiện, batch, hoặc thuật toán có hành vi phụ thuộc thứ tự.

## 19. Ghi nhớ khi kết hợp oracle từng phần và quan hệ biến đổi

- Oracle từng phần kiểm tra những thuộc tính của một output mà ta biết chắc; metamorphic relation kiểm tra quan hệ giữa nhiều output.
- Một MR cần source input, precondition, phép biến đổi, follow-up input và quan hệ đầu ra rõ ràng.
- Giữ nguyên snapshot, quyền, cấu hình, trạng thái và các yếu tố khác có thể ảnh hưởng kết quả.
- Chọn quan hệ theo semantics: bất biến, tập con, đơn điệu, tỷ lệ, idempotence hoặc round-trip.
- Kiểm tra từng output riêng để tránh hai kết quả cùng sai nhưng vẫn thỏa quan hệ.
- Không dùng chính logic SUT làm oracle độc lập; bổ sung fixture và partial assertion có căn cứ.
- Xác định cách so sánh thứ tự, tập, độ chính xác và hành vi không xác định.
- Khi MR thất bại, lưu cả hai lần chạy, kiểm tra precondition và thu hẹp trường hợp trước khi kết luận nguyên nhân.
- Chuyển quan hệ và lỗi đã xác nhận thành test có thể lặp lại, có expected result và truy vết.
