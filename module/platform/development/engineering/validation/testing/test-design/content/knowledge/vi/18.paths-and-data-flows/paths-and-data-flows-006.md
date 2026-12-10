# Def-use pair và lựa chọn đường đi kiểm tra dữ liệu

Một lỗi có thể xuất hiện không phải vì một câu lệnh riêng lẻ sai, mà vì giá trị được tạo ở bước này bị dùng sai ở bước khác. Ví dụ, hệ thống tính `discountRate`, sau đó một nhánh xử lý ghi đè biến này, rồi bước tính hóa đơn sử dụng nhầm giá trị cũ. Kiểm tra riêng từng chức năng có thể không phát hiện được lỗi nếu test không đi qua đúng chuỗi tạo và sử dụng dữ liệu.

Phân tích luồng dữ liệu (data-flow testing) tập trung vào nơi một biến hoặc trường dữ liệu được định nghĩa và nơi giá trị đó được sử dụng. **Def-use pair** liên kết một lần định nghĩa với một lần sử dụng có thể nhận giá trị từ định nghĩa đó trên một đường đi không bị định nghĩa lại ở giữa. Từ các cặp này, người kiểm thử chọn đường đi và dữ liệu đầu vào để kiểm tra việc truyền, biến đổi và tiêu thụ dữ liệu.

Trong **VALIDATION_TESTING_TEST_DESIGN**, mục tiêu là biến quy tắc nghiệp vụ thành test case có đầu vào, expected result và khả năng truy vết rõ ràng. Def-use testing bổ sung góc nhìn này bằng cách chỉ ra giá trị nào cần được tạo, điều kiện nào giữ cho giá trị tồn tại trên đường đi và nơi nào phải quan sát kết quả. Bài viết này giải thích các khái niệm definition/use, các tiêu chí bao phủ dữ liệu và cách chọn đường đi khả thi theo rủi ro.

## 1. Phân tích luồng dữ liệu là gì?

Phân tích luồng dữ liệu xem xét vòng đời của giá trị trong chương trình hoặc quy trình: giá trị được tạo ở đâu, có thể bị thay đổi hoặc hủy hiệu lực ở đâu, và được đọc hoặc dùng để quyết định điều gì ở đâu.

Ví dụ, khi tạo đơn hàng:

1. Hệ thống đọc danh sách sản phẩm và số lượng.
2. Tính tổng tiền hàng.
3. Xác định tỷ lệ giảm giá theo loại khách hàng.
4. Tính số tiền giảm.
5. Tính số tiền phải thanh toán.
6. Lưu hóa đơn và trả kết quả.

Một test chỉ xác nhận API trả HTTP 200 chưa chắc kiểm tra được dữ liệu đã đi qua các bước đúng. Test cần xác minh số tiền phải thanh toán khớp với đầu vào và chính sách, đồng thời có đường đi kích hoạt các định nghĩa và lần sử dụng dữ liệu quan trọng.

### 1.1. Các khái niệm cơ bản

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Definition (def) | Một thao tác tạo hoặc gán giá trị cho biến/trường | `total = sum(items)` |
| Use | Một thao tác đọc hoặc sử dụng giá trị đã được định nghĩa | `payable = total - discount` |
| Computational use (c-use) | Dùng giá trị trong phép tính, biểu thức hoặc đầu ra | `discount = total * rate` |
| Predicate use (p-use) | Dùng giá trị trong điều kiện quyết định luồng điều khiển | `if total >= threshold` |
| Kill / redefine | Giá trị cũ không còn là giá trị đang được định nghĩa sau khi biến bị gán lại hoặc mất hiệu lực theo mô hình | `rate = memberRate` ghi đè `rate = 0` |
| Def-clear path | Đường đi từ một def tới use mà biến không bị định nghĩa lại ở giữa | `rate = 0` đi tới phép tính khi nhánh thành viên không ghi đè `rate` |
| Def-use pair (DU pair) | Cặp gồm một def và một use mà def có thể truyền giá trị tới use qua def-clear path | `rate = memberRate` → `discount = total * rate` |
| DU path | Một đường đi cụ thể từ def tới use, không có lần định nghĩa lại biến ở giữa | Đường qua nhánh thành viên và ngưỡng đủ điều kiện |

Một biến có thể có nhiều định nghĩa và nhiều lần sử dụng. Một def có thể tới được nhiều use; một use có thể nhận giá trị từ nhiều def tùy nhánh. Vì vậy, chỉ đếm số lần biến xuất hiện trong mã không đủ để đánh giá bao phủ luồng dữ liệu.

### 1.2. Definition có thể xuất hiện ở đâu?

Một definition thường xuất hiện khi:

- Gán giá trị mới: `status = "PENDING"`.
- Khởi tạo biến: `retryCount = 0`.
- Nhận tham số hoặc dữ liệu đầu vào: hàm nhận `customerId` từ request.
- Đọc kết quả từ hàm hoặc dịch vụ: `paymentResult = gateway.charge(...)`.
- Nhận giá trị trả về hoặc dữ liệu giải mã: `profile = parse(response)`.
- Cập nhật trường hoặc phần tử cấu trúc dữ liệu: `order.total = calculatedTotal`.
- Tăng/giảm biến: `retryCount = retryCount + 1` vừa đọc giá trị cũ vừa tạo definition mới.

Khi phân tích, cần xác định rõ phạm vi biến, vòng đời đối tượng, trường dữ liệu và tác động của hàm được gọi. Một hàm có thể thay đổi biến qua tham chiếu hoặc cập nhật một trường dùng chung; nếu bỏ qua side effect, danh sách def/use sẽ không đầy đủ.

### 1.3. Use: c-use và p-use

**C-use** xảy ra khi giá trị tham gia tính toán, được trả về, ghi ra hoặc truyền cho một hàm. Ví dụ: `payable = total - discount` dùng cả `total` và `discount`.

**P-use** xảy ra khi giá trị được dùng trong biểu thức điều kiện để quyết định nhánh hoặc đường đi. Ví dụ: `if accountActive` dùng `accountActive` để chọn nhánh xử lý. Trong đồ thị luồng điều khiển, p-use thường được gắn với cạnh đi ra từ nút quyết định vì kết quả true/false quyết định cạnh được đi.

Một giá trị có thể vừa được dùng trong c-use vừa được dùng trong p-use. Ví dụ `total` được dùng để so sánh với ngưỡng và sau đó dùng trong phép tính số tiền.

## 2. Def-use pair và def-clear path

Một def-use pair của biến `x` gồm một điểm định nghĩa `d` và một điểm sử dụng `u`, khi tồn tại đường đi từ `d` đến `u` mà `x` không bị định nghĩa lại ở giữa. Đường đi này gọi là def-clear path đối với `x`.

Ví dụ:

```text
1  rate = 0
2  if isMember:
3      rate = memberRate
4  discount = total * rate
```

Có hai definition cho `rate`:

- D1 ở dòng 1: `rate = 0`.
- D2 ở dòng 3: `rate = memberRate`.

Use U1 ở dòng 4: phép tính `total * rate`.

Các DU pair có thể xảy ra:

- D1 → U1 trên đường `isMember = false`, vì không có gán lại `rate` trước khi dùng.
- D2 → U1 trên đường `isMember = true`, vì definition ở dòng 3 truyền giá trị tới phép tính.

Không có DU pair D1 → U1 trên đường `isMember = true`, vì D2 đã ghi đè giá trị ban đầu trước khi U1 sử dụng.

### 2.1. Vì sao phải xét đường đi?

Chỉ biết có một definition và một use trong mã chưa chứng minh rằng giá trị từ definition đó thực sự có thể tới use. Nhánh điều kiện, lệnh gán lại, vòng lặp, exception và lời gọi hàm có thể ngăn hoặc thay đổi luồng dữ liệu.

Khi xác định một DU pair, hãy kiểm tra:

- Có đường điều khiển từ def tới use không?
- Điều kiện trên đường đi có thể đồng thời thỏa mãn không?
- Biến có bị gán lại, reset hoặc thay đổi qua side effect ở giữa không?
- Use có thực sự đọc giá trị từ def đó trong phạm vi đang xét không?
- Đường đi có thể được thực thi trong môi trường test không?

Một cặp không có def-clear path khả thi không nên được coi là test bị thiếu. Ghi rõ lý do không khả thi và xem lại mô hình hoặc phân tích mã nếu cần.

### 2.2. DU pair khác với cặp đầu vào/đầu ra

Def-use pair là quan hệ trong luồng dữ liệu của chương trình. Test case vẫn cần mô tả đầu vào và expected result ở mức hợp đồng nghiệp vụ. Không nên nhầm DU pair với một cặp dữ liệu do người kiểm thử tự chọn.

Ví dụ, `customerType` được định nghĩa từ request và dùng trong điều kiện áp dụng ưu đãi. Test có thể kiểm tra khách thành viên và khách vãng lai, nhưng để chứng minh DU pair, nhóm cần xác định đường đi tương ứng thực sự sử dụng giá trị đó tại quyết định và kết quả đầu ra phản ánh đúng quy tắc.

## 3. Đồ thị luồng điều khiển và đồ thị luồng dữ liệu

Để xác định DU pair, thường bắt đầu từ đồ thị luồng điều khiển (Control Flow Graph - CFG). Nút biểu diễn câu lệnh hoặc khối lệnh; cạnh biểu diễn khả năng chuyển từ nút này sang nút khác. Sau đó, gắn các definition và use của từng biến vào nút hoặc cạnh phù hợp để tạo góc nhìn luồng dữ liệu.

Ví dụ giả mã tính ưu đãi:

```text
1  total = sum(items)
2  rate = 0
3  if customerType == MEMBER:
4      if total >= threshold:
5          rate = memberRate
6  discount = total * rate
7  payable = total - discount
8  return payable
```

Các điểm dữ liệu chính:

| Biến | Definition | Use | Loại use |
|---|---|---|---|
| `items` | Đầu vào của hàm | Dòng 1 | c-use khi tính tổng |
| `total` | Dòng 1 | Dòng 4, 6, 7 | p-use ở dòng 4; c-use ở dòng 6 và 7 |
| `customerType` | Đầu vào của hàm | Dòng 3 | p-use |
| `rate` | Dòng 2 và dòng 5 | Dòng 6 | c-use |
| `memberRate` | Đầu vào/cấu hình | Dòng 5 | c-use để tạo definition mới cho `rate` |
| `discount` | Dòng 6 | Dòng 7 | c-use |
| `payable` | Dòng 7 | Dòng 8 | c-use khi trả kết quả |

Sơ đồ rút gọn:

```mermaid
flowchart TD
    A[1: total = sum(items)] --> B[2: rate = 0]
    B --> C{3: customerType = MEMBER?}
    C -- Không --> F[6: discount = total * rate]
    C -- Có --> D{4: total >= threshold?}
    D -- Không --> F
    D -- Có --> E[5: rate = memberRate]
    E --> F
    F --> G[7: payable = total - discount]
    G --> H[8: return payable]
```

Ở nhánh thành viên nhưng tổng tiền dưới ngưỡng, `rate` vẫn dùng definition mặc định tại dòng 2. Ở nhánh thành viên và đạt ngưỡng, definition dòng 5 thay thế giá trị mặc định trước khi dòng 6 dùng `rate`.

## 4. Các tiêu chí bao phủ luồng dữ liệu

Các tiêu chí data-flow coverage khác nhau ở mức độ yêu cầu các definition và use phải được nối với nhau.

| Tiêu chí | Yêu cầu bao phủ | Câu hỏi kiểm tra |
|---|---|---|
| All-definitions (all-defs) | Mỗi definition có thể tới được ít nhất một use phải được bao phủ ít nhất một lần | Mọi giá trị được tạo có được dùng trên ít nhất một đường đi không? |
| All-uses | Mỗi DU pair khả thi từ một definition tới một use phải được bao phủ | Mỗi definition có được kiểm tra tại mọi use có thể nhận giá trị từ nó không? |
| All c-uses / some p-uses | Với mỗi definition, bao phủ các c-use; nếu không có c-use thì bao phủ ít nhất một p-use theo tiêu chí | Các giá trị có được kiểm tra ở nơi tính toán/đầu ra không? |
| All p-uses / some c-uses | Với mỗi definition, bao phủ các p-use; nếu không có p-use thì bao phủ ít nhất một c-use | Các giá trị có được kiểm tra ở điều kiện quyết định không? |
| All DU-paths | Bao phủ mọi def-clear path khả thi từ mỗi definition tới từng use liên quan | Có đường đi khác nhau nào đưa cùng definition tới use mà chưa được kiểm tra không? |

Tên gọi và chi tiết áp dụng có thể khác giữa tài liệu hoặc công cụ. Nhóm cần ghi rõ định nghĩa coverage được dùng, phạm vi hàm/module, cách xử lý biến toàn cục và điều kiện không khả thi.

### 4.1. All-definitions

All-defs yêu cầu mỗi definition được thực thi và giá trị từ nó được dùng ít nhất một lần. Tiêu chí này hữu ích để tìm definition bị bỏ quên hoặc đường đi mà giá trị không bao giờ được tiêu thụ.

Trong ví dụ trên, cần ít nhất một test đi qua nhánh không đạt điều kiện thành viên/threshold để `rate = 0` được dùng, và một test đi qua nhánh đủ điều kiện để `rate = memberRate` được dùng. Chỉ chạy test thành viên đạt ngưỡng sẽ không chứng minh definition mặc định tại dòng 2 truyền tới dòng 6.

### 4.2. All-uses

All-uses yêu cầu mọi DU pair khả thi được kiểm tra. Nếu một definition có thể tới nhiều use khác nhau, test suite phải bao phủ các quan hệ đó. Tiêu chí này mạnh hơn all-defs vì một definition có thể đã được dùng ở một nơi nhưng chưa được dùng ở nơi khác.

Ví dụ, `total` được dùng trong điều kiện ngưỡng, phép tính discount và phép tính payable. All-uses yêu cầu xem xét các cặp từ definition `total = sum(items)` tới từng use khả thi đó, không chỉ xác nhận `total` đã được dùng một lần.

### 4.3. All c-uses và all p-uses

Các tiêu chí này phân biệt nơi giá trị tham gia tính toán và nơi giá trị quyết định đường đi. Nếu một biến chỉ dùng trong điều kiện, p-use coverage có thể quan trọng hơn c-use. Nếu biến được dùng trong nhiều phép tính, cần kiểm tra những c-use có thể nhận giá trị từ mỗi definition.

Khi một definition có cả c-use và p-use, tiêu chí all-uses thường xem xét cả hai loại. Khi dùng các biến thể “all c-uses/some p-uses” hoặc “all p-uses/some c-uses”, phải ghi rõ cách xử lý trường hợp một loại use không tồn tại.

### 4.4. All DU-paths

All DU-paths yêu cầu bao phủ mọi đường đi def-clear khả thi từ một definition đến use tương ứng. Đây là tiêu chí mạnh hơn all-uses vì một DU pair có thể có nhiều đường đi khác nhau.

Với vòng lặp, đệ quy hoặc nhiều nhánh, số đường đi có thể rất lớn hoặc không giới hạn. Trong thực tế, nhóm có thể giới hạn độ dài đường đi, số lần lặp hoặc chọn đường đi theo rủi ro. Khi giới hạn, phải báo cáo rõ đây là bounded DU-path coverage, không gọi là all-DU-paths đầy đủ.

## 5. Ví dụ lập DU pair và chọn đường đi

Quay lại giả mã tính ưu đãi:

```text
1  total = sum(items)
2  rate = 0
3  if customerType == MEMBER:
4      if total >= threshold:
5          rate = memberRate
6  discount = total * rate
7  payable = total - discount
8  return payable
```

Các DU pair tiêu biểu:

| Biến | Definition | Use | Điều kiện đường đi |
|---|---|---|---|
| `total` | Dòng 1 | Dòng 4 (p-use) | Đi tới quyết định ngưỡng |
| `total` | Dòng 1 | Dòng 6 (c-use) | Đi tới phép tính discount mà không có gán lại `total` |
| `total` | Dòng 1 | Dòng 7 (c-use) | Đi tới phép tính payable |
| `rate` | Dòng 2 | Dòng 6 (c-use) | `customerType != MEMBER` hoặc thành viên nhưng `total < threshold` |
| `rate` | Dòng 5 | Dòng 6 (c-use) | Thành viên và `total >= threshold` |
| `discount` | Dòng 6 | Dòng 7 (c-use) | Đi tới phép tính payable |
| `payable` | Dòng 7 | Dòng 8 (c-use) | Đi tới lệnh return |

Một số đường đi và dữ liệu đại diện:

| Test ID | customerType | total | threshold | memberRate | Đường đi chính | Expected result |
|---|---|---:|---:|---:|---|---|
| DF-01 | GUEST | 600.000 | 500.000 | 10% | Definition `rate = 0` đi tới use ở dòng 6 | `discount = 0`, `payable = 600.000` |
| DF-02 | MEMBER | 400.000 | 500.000 | 10% | Nhánh thành viên đúng, điều kiện ngưỡng sai; definition mặc định của `rate` đi tới dòng 6 | `discount = 0`, `payable = 400.000` |
| DF-03 | MEMBER | 600.000 | 500.000 | 10% | Definition `rate = memberRate` ở dòng 5 đi tới use dòng 6 | `discount = 60.000`, `payable = 540.000` |

Ba test trên minh họa các đường đi quan trọng cho hai definition của `rate`. DF-01 và DF-02 cùng bao phủ DU pair từ dòng 2 tới dòng 6 nhưng đi theo hai đường khác nhau; DF-03 bao phủ DU pair từ dòng 5 tới dòng 6. Nếu tiêu chí là all-DU-paths, cả hai đường def-clear từ dòng 2 tới dòng 6 cần được xét; chỉ một test cho DU pair đó chưa đủ.

Các con số chỉ là dữ liệu minh họa. Trong test thực tế, cần kiểm tra quy tắc làm tròn, đơn vị tiền, thuế và các điều kiện khác của chính sách ưu đãi.

## 6. Chọn đường đi khả thi

Một đường đi có thể tồn tại trong CFG nhưng không thể thực thi với bất kỳ đầu vào hợp lệ nào vì điều kiện trên đường đi mâu thuẫn nhau. Ví dụ, cùng một biến không thể vừa thỏa `age < 18` vừa thỏa `age >= 18` tại cùng một thời điểm nếu không có lần định nghĩa lại.

Khi chọn đường đi, cần xem xét:

- **Điều kiện điều khiển:** mọi nhánh trên đường đi có thể đồng thời thỏa mãn không?
- **Ràng buộc dữ liệu:** các giá trị có nằm trong miền hợp lệ và nhất quán không?
- **Definition chen giữa:** biến có bị gán lại trước use không?
- **Trạng thái và lịch sử:** có thể đưa đối tượng tới trạng thái cần thiết qua luồng hợp lệ không?
- **Tác động bên ngoài:** dịch vụ hoặc dữ liệu phụ thuộc có thể tạo điều kiện test ổn định không?
- **Khả năng quan sát:** có thể xác minh use qua đầu ra, API, dữ liệu nghiệp vụ hoặc bằng chứng phù hợp không?

Không nên tạo fixture bằng cách cập nhật trực tiếp trạng thái nội bộ nếu việc đó phá vỡ bất biến cần kiểm tra. Nếu cần kiểm tra dữ liệu hỏng hoặc trạng thái không nhất quán, đánh dấu rõ đó là integrity test và dùng cơ chế chuẩn bị dữ liệu có kiểm soát.

### 6.1. Đường đi khả thi và đường đi không khả thi

| Loại đường đi | Dấu hiệu | Hành động |
|---|---|---|
| Khả thi | Có đầu vào và tiền điều kiện hợp lệ để đi qua mọi nhánh | Tạo test với dữ liệu đại diện và expected result |
| Không khả thi do điều kiện mâu thuẫn | Các predicate trên đường đi không thể cùng đúng | Ghi constraint, loại khỏi mẫu số đường đi khả thi và xem lại mã/mô hình |
| Không khả thi do trạng thái không thể đạt | Không có chuỗi sự kiện hợp lệ dẫn tới trạng thái nguồn | Xác minh mô hình trạng thái và yêu cầu; không giả lập tùy tiện |
| Không khả thi do môi trường | Phụ thuộc ngoài không thể tạo trong môi trường hiện tại | Dùng stub/sandbox hoặc ghi rõ giới hạn môi trường |
| Có thể xảy ra qua dữ liệu lỗi | Chỉ xuất hiện khi payload, migration hoặc storage không nhất quán | Tạo negative/integrity test riêng nếu thuộc phạm vi |

### 6.2. Ưu tiên đường đi theo rủi ro

Khi số DU path lớn, ưu tiên các đường đi liên quan đến:

- Dữ liệu tài chính, số dư, giá, thuế và chiết khấu.
- Phân quyền, trạng thái tài khoản và dữ liệu nhạy cảm.
- Giá trị được truyền qua nhiều hàm, module hoặc dịch vụ.
- Biến có nhiều definition, nhiều nhánh ghi đè hoặc nhiều use.
- Điều kiện biên, nhánh lỗi, retry và xử lý bất đồng bộ.
- Lịch sử lỗi hoặc khu vực mã thường xuyên thay đổi.

Đường đi có nhiều điểm gán lại hoặc phụ thuộc alias thường đáng chú ý vì dễ dùng nhầm giá trị. Hãy cân bằng mức coverage với khả năng duy trì test và mức ảnh hưởng của lỗi.

## 7. Lỗi luồng dữ liệu thường gặp

Phân tích def-use giúp tìm các mẫu bất thường trong vòng đời giá trị:

| Mẫu bất thường | Mô tả | Rủi ro / hướng kiểm tra |
|---|---|---|
| Use before definition | Giá trị được đọc trước khi có definition hợp lệ | Dùng giá trị chưa khởi tạo hoặc dữ liệu không xác định |
| Definition not used | Giá trị được gán nhưng không bao giờ được dùng | Tính toán thừa, bỏ sót bước xử lý hoặc nhánh chết |
| Redefinition before use | Giá trị bị ghi đè trước khi use dự kiến đọc nó | Dùng nhầm giá trị mới hoặc mất dữ liệu cũ |
| Wrong reaching definition | Use nhận giá trị từ definition khác với quy tắc mong đợi | Sai nhánh, sai cấu hình hoặc rò rỉ dữ liệu giữa request |
| Stale value | Use đọc giá trị cũ sau khi nguồn dữ liệu đã thay đổi | Cache hoặc state không được cập nhật |
| Inconsistent alias update | Cùng một dữ liệu được truy cập qua nhiều tham chiếu nhưng cập nhật không đồng nhất | Sai kết quả khi object, collection hoặc shared state bị thay đổi |
| Missing propagation | Giá trị mới không được truyền tới module hoặc dịch vụ tiếp theo | Hệ thống sau dùng dữ liệu cũ hoặc thiếu trường |

Không phải mọi definition không được dùng đều là bug; có thể là mã phòng vệ, nhánh theo cấu hình hoặc biến phục vụ logging. Cần đối chiếu với yêu cầu và phạm vi mã trước khi kết luận.

### 7.1. Biến toàn cục, alias và trường đối tượng

Với biến cục bộ đơn giản, việc theo dõi definition/use thường trực tiếp. Với object, collection, con trỏ, biến toàn cục hoặc trường được chia sẻ, một lệnh gọi hàm có thể thay đổi dữ liệu mà không thấy phép gán ngay tại vị trí use.

Ví dụ:

```text
order = loadOrder(orderId)
applyPromotion(order)
payable = order.total - order.discount
```

`applyPromotion(order)` có thể cập nhật `order.discount`. Khi phân tích, cần coi lời gọi hàm là điểm có khả năng tạo definition hoặc kill đối với trường đó nếu hợp đồng hàm cho phép. Nếu bỏ qua side effect, test có thể gán nhầm `discount` vẫn giữ giá trị cũ.

Trong kiểm thử liên dịch vụ, theo dõi dữ liệu qua request, message, database và response. Dùng ID tương quan để xác định giá trị nào được tạo ở hệ thống nguồn và được dùng tại hệ thống đích.

## 8. Thiết kế test case dựa trên DU pair

Một test data-flow nên mô tả cả đường đi và kết quả nghiệp vụ. Có thể dùng cấu trúc sau:

| Thành phần | Nội dung |
|---|---|
| Test ID | Mã duy nhất |
| Requirement / rule ID | Quy tắc nghiệp vụ cần xác minh |
| Variable / field | Biến hoặc trường dữ liệu được theo dõi |
| Definition ID | Điểm tạo hoặc gán giá trị |
| Use ID | Điểm đọc hoặc sử dụng giá trị |
| DU path | Đường đi def-clear từ definition đến use |
| Preconditions | Trạng thái, actor, dữ liệu và cấu hình ban đầu |
| Input | Giá trị cụ thể để kích hoạt đường đi |
| Expected result | Đầu ra hoặc trạng thái nghiệp vụ phải đúng |
| Evidence | Response, hóa đơn, dữ liệu lưu, event hoặc trace phù hợp |

### 8.1. Chọn assertion ở nơi có ý nghĩa nghiệp vụ

Ưu tiên kiểm tra kết quả công khai như số tiền phải trả, trạng thái đơn, nội dung hóa đơn hoặc payload bàn giao. Không nhất thiết phải đọc trực tiếp biến nội bộ trong mọi test. Có thể dùng instrumentation hoặc coverage report để xác nhận đường đi, trong khi assertion xác minh hành vi quan sát được.

Nếu một biến có nhiều use, hãy xác định use nào có thể làm thay đổi kết quả nghiệp vụ. Một test có thể cần kiểm tra nhiều điểm quan sát: giá trị sau tính toán, dữ liệu được lưu và giá trị truyền sang hệ thống tiếp theo.

### 8.2. Test âm và dữ liệu bất thường

Data-flow testing không chỉ kiểm tra đường đi hợp lệ. Cần xem xét:

- Đầu vào thiếu khiến biến không được định nghĩa theo dự kiến.
- Giá trị null hoặc rỗng đi vào phép tính.
- Một nhánh bỏ qua việc gán giá trị bắt buộc.
- Hàm phụ ghi đè dữ liệu trước khi use.
- Request thứ hai vô tình dùng lại state của request trước.
- Dữ liệu từ dịch vụ ngoài không được xác thực trước khi sử dụng.

Expected result có thể là từ chối, dùng giá trị mặc định theo hợp đồng, giữ nguyên dữ liệu hoặc đưa vào trạng thái lỗi. Không tự giả định hệ thống phải mặc định `0`, `false` hay chuỗi rỗng nếu yêu cầu không quy định.

## 9. Kết hợp def-use với các kỹ thuật thiết kế test khác

Def-use pair cho biết quan hệ giữa nơi tạo và nơi dùng dữ liệu. Các kỹ thuật hộp đen giúp chọn giá trị đầu vào và expected result có ý nghĩa.

| Kỹ thuật | Cách kết hợp với def-use |
|---|---|
| Phân lớp tương đương | Chọn đại diện cho các lớp giá trị đi vào definition và được dùng ở các nhánh khác nhau |
| Giá trị biên | Chọn giá trị ngay trước, tại và sau ngưỡng để kích hoạt các p-use và kiểm tra dữ liệu truyền tới c-use |
| Bảng quyết định | Xác định tổ hợp điều kiện kích hoạt definition khác nhau và use tương ứng |
| Chuyển trạng thái | Tạo chuỗi sự kiện để definition ở trạng thái trước truyền tới use ở trạng thái sau |
| Pairwise/t-way | Giảm số tổ hợp tham số nhưng vẫn giữ các constraint và DU path quan trọng |
| Kiểm thử theo rủi ro | Ưu tiên biến có ảnh hưởng tài chính, bảo mật, nhiều lần ghi đè hoặc nhiều điểm sử dụng |

Ví dụ, nếu `discountRate` phụ thuộc `customerType` và `total`, có thể dùng bảng quyết định để chọn các tổ hợp hợp lệ, giá trị biên để kiểm tra `total`, rồi dùng data-flow coverage để xác nhận các definition của `discountRate` đã tới phép tính `discount`.

## 10. Quy trình lựa chọn đường đi và dữ liệu kiểm tra

1. **Xác định quy tắc và phạm vi:** chọn chức năng hoặc luồng dữ liệu có rủi ro; liên kết yêu cầu và tiêu chí chấp nhận.
2. **Liệt kê biến/trường quan trọng:** bao gồm đầu vào, biến dẫn xuất, trường object, dữ liệu trả về và dữ liệu qua tích hợp.
3. **Tìm definition và use:** phân loại c-use, p-use, các lần gán lại và side effect.
4. **Lập CFG/data-flow view:** xác định nút, cạnh, nhánh và nơi biến được tạo hoặc dùng.
5. **Tạo DU pair:** nối từng definition với các use có thể nhận giá trị qua def-clear path.
6. **Kiểm tra tính khả thi:** giải các điều kiện trên đường đi, trạng thái, constraint dữ liệu và phụ thuộc môi trường.
7. **Chọn tiêu chí coverage:** all-defs, all-uses, c-use/p-use hoặc all-DU-paths/bounded DU-paths theo rủi ro.
8. **Chọn dữ liệu đầu vào:** dùng phân lớp tương đương, giá trị biên, bảng quyết định hoặc chuỗi trạng thái để kích hoạt đường đi.
9. **Viết expected result và evidence:** kiểm tra kết quả nghiệp vụ, dữ liệu được lưu và side effect liên quan.
10. **Chạy, đọc coverage và bổ sung:** xác minh DU pair/path thực sự được đi qua; ghi rõ các đường không khả thi hoặc ngoài phạm vi.
11. **Truy vết và duy trì:** liên kết requirement, biến, definition, use, test ID và kết quả chạy; cập nhật khi mã hoặc quy tắc thay đổi.

## 11. Ví dụ bảng truy vết cho luồng tính ưu đãi

| Requirement | Biến | Definition | Use | Test ID | Bằng chứng |
|---|---|---|---|---|---|
| REQ-DIS-01: Khách không đủ điều kiện không được giảm | `rate` | Dòng 2: `rate = 0` | Dòng 6: tính discount | DF-01, DF-02 | Tổng tiền và hóa đơn |
| REQ-DIS-02: Thành viên đạt ngưỡng được giảm | `rate` | Dòng 5: `rate = memberRate` | Dòng 6: tính discount | DF-03 | Số tiền giảm trên hóa đơn |
| REQ-DIS-03: Tổng tiền đầu vào được dùng nhất quán | `total` | Dòng 1: `total = sum(items)` | Dòng 4, 6, 7 | DF-01, DF-02, DF-03 | Tổng dòng hàng, discount và payable |
| REQ-DIS-04: Số tiền phải trả được trả về | `payable` | Dòng 7: `payable = total - discount` | Dòng 8: return | DF-01, DF-02, DF-03 | API response |

Các dòng mã chỉ là tham chiếu trong ví dụ. Trong dự án thực tế, nên dùng ID ổn định cho model element hoặc source location có phiên bản/commit, tránh dùng số dòng làm định danh lâu dài vì mã có thể dịch chuyển.

## 12. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ đếm biến được đọc và ghi | Không biết definition nào thực sự tới use nào | Lập DU pair và def-clear path |
| Bỏ qua p-use | Không kiểm tra dữ liệu có điều khiển đúng nhánh không | Ghi nhận predicate use trên các cạnh quyết định |
| Không xét gán lại | Gán nhầm use cho definition cũ | Kiểm tra mọi redefinition/kill ở giữa đường đi |
| Chọn đường đi không khả thi | Test setup mâu thuẫn hoặc không thể chạy | Giải điều kiện và constraint trước khi tạo test |
| Chỉ đạt all-defs rồi kết luận đủ | Một definition có thể chưa được kiểm tra tại các use khác | Dùng all-uses hoặc DU-path coverage theo rủi ro |
| Dùng path coverage đầy đủ cho vòng lặp không giới hạn | Số test tăng không kiểm soát | Chọn bounded path và báo cáo giới hạn |
| Chỉ kiểm tra biến nội bộ | Không chứng minh hành vi nghiệp vụ đúng | Kết hợp coverage với assertion đầu ra và dữ liệu quan sát được |
| Bỏ qua alias hoặc side effect | Không phát hiện giá trị bị thay đổi qua hàm phụ | Phân tích hợp đồng hàm, object và dữ liệu dùng chung |
| Tạo dữ liệu bằng cách phá bất biến | Test không đại diện cho luồng hợp lệ | Dùng luồng nghiệp vụ hoặc integrity fixture riêng |

## 13. Checklist rà soát

Trước khi hoàn tất một tập test dựa trên luồng dữ liệu, hãy kiểm tra:

- Các biến và trường quan trọng đã được liệt kê đủ chưa?
- Definition, c-use và p-use đã được phân loại đúng chưa?
- Các lần gán lại, kill, side effect và alias đã được xem xét chưa?
- Mỗi DU pair có def-clear path khả thi không?
- Đã phân biệt all-defs, all-uses và all-DU-paths chưa?
- Vòng lặp hoặc đường đi quá lớn có giới hạn rõ ràng không?
- Dữ liệu đầu vào có kích hoạt đúng definition và use cần kiểm tra không?
- Expected result có kiểm tra hành vi nghiệp vụ và kết quả dữ liệu không?
- Đường đi không khả thi có lý do và bằng chứng không?
- Test có truy vết tới requirement, biến, def/use và kết quả thực thi không?

## 14. Kết luận

Def-use pair liên kết một lần định nghĩa với một lần sử dụng có thể nhận giá trị đó trên đường đi không bị định nghĩa lại. Phân tích c-use, p-use và def-clear path giúp xác định nơi dữ liệu được tạo, nơi nó điều khiển nhánh và nơi nó tham gia tính toán. Các tiêu chí all-defs, all-uses và all-DU-paths cung cấp những mức bao phủ khác nhau để chọn test phù hợp.

Khi thiết kế test, hãy bắt đầu từ biến và quy tắc nghiệp vụ quan trọng, lập các cặp def-use, xác minh đường đi khả thi rồi chọn dữ liệu bằng các kỹ thuật hộp đen. Mỗi test cần kiểm tra expected result ở mức nghiệp vụ và có bằng chứng cho thấy đường đi dữ liệu đã được thực thi. Cách làm này giúp phát hiện lỗi dùng nhầm giá trị, ghi đè ngoài ý muốn, thiếu truyền dữ liệu và sai lệch qua nhiều bước xử lý.
