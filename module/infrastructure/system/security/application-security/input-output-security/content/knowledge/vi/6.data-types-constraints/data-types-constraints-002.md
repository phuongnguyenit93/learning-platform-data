# Giới hạn min, max và cardinality

## Mục tiêu

Một trường dữ liệu có thể đúng kiểu nhưng vẫn không hợp lệ nếu giá trị nằm ngoài giới hạn cho phép hoặc chứa quá ít/quá nhiều phần tử. Input validation cần xác định rõ giá trị tối thiểu (`min`), tối đa (`max`) và cardinality — số lượng phần tử hoặc quan hệ được phép tồn tại. Những ràng buộc này bảo vệ quy tắc nghiệp vụ, cấu trúc dữ liệu và tài nguyên của ứng dụng trước đầu vào không tin cậy.

Sau bài học này, bạn có thể:

- Xác định cận dưới và cận trên cho giá trị theo đúng đơn vị và quy tắc bao gồm/không bao gồm.
- Đặt giới hạn số phần tử cho mảng, danh sách, tập thuộc tính và dữ liệu lồng nhau.
- Phân biệt cardinality của collection với bội số quan hệ giữa các thực thể.
- Chọn cách kết hợp validation ở API với constraint trong database.
- Tránh lỗi vượt giới hạn do dữ liệu giả mạo, request hàng loạt hoặc các thao tác đồng thời.

## 1. Min, max và cardinality là gì?

Ba khái niệm có liên quan nhưng kiểm soát các khía cạnh khác nhau:

- **Min:** giá trị hoặc số lượng nhỏ nhất được chấp nhận.
- **Max:** giá trị hoặc số lượng lớn nhất được chấp nhận.
- **Cardinality:** số phần tử trong một tập hợp/collection hoặc số thực thể có thể tham gia một quan hệ dữ liệu.

Ví dụ, một đơn hàng có thể yêu cầu số lượng sản phẩm của mỗi dòng từ 1 đến 20. Một request tạo đơn hàng có thể chứa từ 1 đến 50 dòng. Một khách hàng có thể có nhiều đơn hàng, nhưng mỗi đơn hàng chỉ thuộc về một khách hàng. Đây là ba loại ràng buộc khác nhau: phạm vi số lượng, cardinality của mảng và cardinality của quan hệ.

| Đối tượng | Ràng buộc ví dụ | Ý nghĩa |
| --- | --- | --- |
| Giá trị số `quantity` | Min 1, max 20 | Mỗi dòng hàng có số lượng hợp lệ |
| Mảng `items` | Min 1, max 50 phần tử | Một request phải có ít nhất một dòng và không vượt 50 dòng |
| Quan hệ khách hàng–đơn hàng | Một khách hàng có 0 đến nhiều đơn hàng | Quan hệ một-nhiều |
| Quan hệ đơn hàng–khách hàng | Mỗi đơn hàng thuộc đúng một khách hàng | Quan hệ nhiều-một với phía đơn hàng bắt buộc |

Đừng nhầm cardinality với kích thước byte. Một mảng 10 phần tử có thể chứa 10 chuỗi rất lớn; giới hạn số phần tử không thay thế giới hạn kích thước từng phần tử hoặc tổng payload. Tương tự, giới hạn số dòng trong một request không thay thế giới hạn số request, tốc độ gửi hoặc tổng tài nguyên tiêu thụ theo người dùng.

## 2. Xác định min và max cho giá trị

### 2.1. Chọn cận phù hợp với nghiệp vụ

Với mỗi trường, hãy xác định:

1. Giá trị nhỏ nhất và lớn nhất có ý nghĩa nghiệp vụ.
2. Hai cận có được phép bằng chính giá trị min/max hay không.
3. Đơn vị đo và kiểu dữ liệu được dùng để so sánh.
4. Có điều kiện nào liên quan đến trường khác hoặc trạng thái hiện tại của hệ thống không.

Ví dụ:

| Trường | Quy tắc minh họa | Điều cần xác định |
| --- | --- | --- |
| `quantity` | Từ 1 đến 20 | Là số nguyên; không nhận 0 hoặc phần thập phân |
| `discountPercent` | Từ 0 đến 30 | Hai đầu mút có được phép hay không |
| `pageSize` | Từ 1 đến 100 | Giá trị mặc định và mức trần ở máy chủ |
| `bookingDate` | Từ ngày hiện tại đến 180 ngày sau | Múi giờ và thời điểm tính ngày hiện tại |
| `uploadSize` | Không quá 10 MiB | Đo kích thước thực tế bằng byte ở phía máy chủ |

Các giá trị trong bảng chỉ là ví dụ. Không chọn giới hạn chỉ vì một thành phần giao diện đang hiển thị như vậy. Cần đối chiếu quy tắc sản phẩm, khả năng xử lý, database, hệ thống tích hợp và mục tiêu bảo mật.

### 2.2. Quy định cận bao gồm hay không bao gồm

`minimum` và `maximum` trong nhiều schema có nghĩa là cận bao gồm: giá trị bằng min hoặc max vẫn hợp lệ. Nếu nghiệp vụ yêu cầu lớn hơn 0, dùng điều kiện `value > 0`, không diễn đạt thành `value >= 0`. Với khoảng thời gian, cần nêu rõ hai đầu mút có bao gồm hay không.

Ví dụ, một dịch vụ cho phép đặt lịch trong 30 ngày tới có thể quy định:

```text
bookingTime >= now
bookingTime < now + 30 days
```

Ở đây thời điểm hiện tại được chấp nhận, nhưng thời điểm đúng bằng mốc 30 ngày sau không được chấp nhận. Cách diễn đạt này tránh sự khác nhau giữa các thành phần khi kiểm tra ranh giới.

### 2.3. Kiểm tra sau khi parse và chuẩn hóa

Hãy parse đầu vào theo kiểu đã công bố trước khi so sánh min/max. Không so sánh chuỗi số theo thứ tự từ điển, không ép kiểu một phần và không để giá trị tràn số biến thành một số khác trước khi kiểm tra. Nếu dữ liệu cần chuẩn hóa theo quy tắc nghiệp vụ, hãy thực hiện bước đó có chủ đích rồi kiểm tra trên giá trị chuẩn.

Với ngày giờ, xác định định dạng và múi giờ trước khi so sánh. Với kích thước tệp, dùng số byte thực tế do máy chủ đo được thay vì tin trường `fileSize` mà client gửi. Với tiền tệ, dùng kiểu decimal hoặc biểu diễn fixed-point có độ chính xác phù hợp.

## 3. Cardinality của collection và cấu trúc request

### 3.1. Giới hạn số phần tử

Cardinality của collection là số phần tử đang có trong mảng, danh sách hoặc tập hợp. Các hợp đồng thường dùng các dạng:

| Khoảng cardinality | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `0..1` | Không có hoặc có đúng một phần tử | Ảnh đại diện tùy chọn |
| `1..1` | Bắt buộc có đúng một phần tử | Địa chỉ giao hàng chính |
| `0..N` | Có thể không có, tối đa N phần tử | Danh sách nhãn tùy chọn |
| `1..N` | Ít nhất một, tối đa N phần tử | Danh sách mặt hàng của đơn hàng |

Với API JSON, schema có thể biểu diễn giới hạn mảng bằng `minItems` và `maxItems`, số thuộc tính của object bằng `minProperties` và `maxProperties`. Đây là ví dụ một request tạo đơn hàng:

```json
{
  "type": "object",
  "required": ["items"],
  "properties": {
    "items": {
      "type": "array",
      "minItems": 1,
      "maxItems": 50,
      "items": {
        "type": "object",
        "required": ["productId", "quantity"],
        "properties": {
          "productId": { "type": "string", "minLength": 1, "maxLength": 64 },
          "quantity": { "type": "integer", "minimum": 1, "maximum": 20 }
        }
      }
    }
  }
}
```

Schema giúp mô tả hợp đồng và phát hiện request sai cấu trúc. Máy chủ vẫn phải thực thi validation; không dựa vào việc client có dùng cùng schema hay không.

### 3.2. Phân biệt thiếu, null và collection rỗng

Ba trạng thái này có thể mang ý nghĩa khác nhau:

- **Thiếu trường:** client không gửi thuộc tính. Với thao tác cập nhật, điều này có thể có nghĩa là giữ nguyên giá trị hiện tại.
- **`null`:** client gửi rõ ràng giá trị null. API có thể hiểu đây là yêu cầu xóa một giá trị tùy chọn.
- **Collection rỗng `[]`:** trường có mặt nhưng không chứa phần tử. Với thao tác thay thế danh sách, điều này có thể có nghĩa là xóa tất cả phần tử.

Đừng tự động chuyển cả ba trường hợp thành giá trị mặc định. Hãy định nghĩa rõ semantics cho `POST`, `PUT` và `PATCH`, đồng thời áp dụng min cardinality tương ứng. Ví dụ, `items` bắt buộc có ít nhất một phần tử khi tạo đơn hàng, nhưng một trường `tags` tùy chọn có thể chấp nhận mảng rỗng.

### 3.3. Phần tử trùng lặp và cardinality duy nhất

Nếu collection biểu diễn một tập hợp, cần xác định phần tử trùng lặp có được phép hay không. `maxItems: 10` chỉ giới hạn số vị trí trong mảng; nó không tự bảo đảm 10 phần tử khác nhau. Với schema hỗ trợ, `uniqueItems: true` có thể kiểm tra tính duy nhất theo cách so sánh của schema. Ở tầng ứng dụng, hãy xác định khóa so sánh ổn định, chẳng hạn `productId` đã chuẩn hóa.

Ví dụ, request có 5 dòng nhưng cùng một `productId` xuất hiện 5 lần có thể được coi là 5 dòng riêng hoặc một mặt hàng có tổng quantity. Quyết định này ảnh hưởng đến giới hạn, tính tiền, tồn kho và chống lạm dụng. Nếu phải duy nhất, kiểm tra trùng lặp sau khi chuẩn hóa ID và trước khi thực hiện thao tác nghiệp vụ.

## 4. Cardinality trong mô hình quan hệ dữ liệu

Cardinality cũng mô tả số thực thể có thể liên kết với nhau. Các kiểu phổ biến:

| Quan hệ | Bội số ví dụ | Cách diễn giải |
| --- | --- | --- |
| Một-một (1:1) | Tài khoản `1` — hồ sơ `0..1` | Một tài khoản có tối đa một hồ sơ mở rộng |
| Một-nhiều (1:N) | Khách hàng `1` — đơn hàng `0..N` | Một khách hàng có thể có nhiều đơn hàng; mỗi đơn hàng thuộc một khách hàng |
| Nhiều-nhiều (N:M) | Người dùng `0..N` — nhóm `0..N` | Một người dùng có thể ở nhiều nhóm; một nhóm có nhiều người dùng |

Phải xác định cardinality ở cả hai phía. Ví dụ “một khách hàng có nhiều đơn hàng” không có nghĩa một đơn hàng được phép thuộc nhiều khách hàng. Mỗi phía có thể có ràng buộc bắt buộc hoặc tùy chọn khác nhau.

Trong mô hình quan hệ:

- `NOT NULL` yêu cầu cột phải có giá trị.
- `FOREIGN KEY` bảo đảm giá trị tham chiếu tới bản ghi cha tồn tại theo quy tắc khóa ngoại.
- `UNIQUE` bảo đảm khóa hoặc giá trị được chọn không bị trùng.
- Bảng nối với khóa chính ghép hoặc constraint `UNIQUE` trên cặp khóa giúp tránh tạo hai liên kết giống nhau trong quan hệ N:M.

Ví dụ, hồ sơ mở rộng có thể dùng `account_id NOT NULL UNIQUE` làm khóa ngoại tới tài khoản để mỗi hồ sơ gắn với đúng một tài khoản và mỗi tài khoản có tối đa một hồ sơ. Khóa ngoại bảo đảm tài khoản được tham chiếu tồn tại; `UNIQUE` giới hạn tối đa một hồ sơ cho mỗi tài khoản.

Một constraint trên một dòng thường không thể tự bảo đảm “mỗi khách hàng phải có ít nhất một đơn hàng” hoặc “mỗi nhóm có tối thiểu ba thành viên”, vì điều kiện đó phụ thuộc vào số dòng khác. Các yêu cầu cardinality tối thiểu hoặc tối đa trên nhiều bản ghi cần thiết kế giao dịch, trigger/constraint nâng cao phù hợp với hệ quản trị, hoặc một mô hình dữ liệu khác. Không giả định rằng `FOREIGN KEY` tự giới hạn số bản ghi con.

## 5. Kết hợp validation ở API và constraint trong database

Validation tại API giúp trả lỗi rõ ràng trước khi thực hiện tác vụ. Constraint trong database bảo vệ tính toàn vẹn khi có nhiều đường ghi dữ liệu, chẳng hạn API khác, tác vụ nền, import hoặc thao tác quản trị.

Ví dụ với số lượng một dòng hàng:

```sql
CREATE TABLE order_items (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL,
    CONSTRAINT ck_order_items_quantity
        CHECK (quantity BETWEEN 1 AND 20),
    CONSTRAINT fk_order_items_order
        FOREIGN KEY (order_id) REFERENCES orders(id)
);
```

Constraint `CHECK` bảo vệ khoảng giá trị của từng dòng; `NOT NULL` ngăn giá trị thiếu; khóa ngoại bảo đảm đơn hàng được tham chiếu tồn tại. Cú pháp và khả năng của constraint phụ thuộc hệ quản trị cơ sở dữ liệu.

Đối với collection trong một request, API cần kiểm tra min/max cardinality trước khi ghi. Nếu cần bảo đảm số dòng con của một đơn hàng không vượt giới hạn qua nhiều request, logic phải được thực thi an toàn khi đồng thời có nhiều thao tác thêm dòng. Một truy vấn `COUNT(*)` rồi sau đó `INSERT` riêng rẽ có thể bị race condition: hai request cùng thấy còn chỗ và cả hai cùng thêm vượt mức.

Các hướng xử lý có thể gồm khóa bản ghi cha trong transaction trước khi đếm và thêm, cập nhật bộ đếm bằng một câu lệnh có điều kiện nguyên tử, hoặc dùng cơ chế constraint/trigger phù hợp của database. Phải kiểm tra hành vi theo hệ quản trị và mức cô lập giao dịch thực tế; một lần kiểm tra ở tầng ứng dụng không tự giải quyết được tranh chấp đồng thời.

Với cardinality tối đa của quan hệ N:M, đặt `UNIQUE` trên cặp khóa để ngăn liên kết trùng. Với giới hạn số thành viên mỗi nhóm, cần kiểm tra số thành viên và thực hiện thêm thành viên trong một cơ chế đồng bộ phù hợp. Với cardinality tối thiểu, xác định thời điểm nào đối tượng phải đạt đủ số liên kết và bảo đảm việc tạo/cập nhật các bản ghi liên quan diễn ra nhất quán trong transaction.

## 6. Giới hạn cardinality để bảo vệ tài nguyên

Giới hạn số phần tử là một phần của phòng chống từ chối dịch vụ và lạm dụng API. Một request chứa hàng chục nghìn phần tử có thể kích hoạt nhiều truy vấn, kiểm tra quyền, gọi dịch vụ ngoài hoặc ghi log. Dữ liệu lồng nhau có thể khuếch đại chi phí: 50 đơn hàng con, mỗi đơn hàng có 50 dòng, tạo thành 2.500 phần tử cần xử lý.

Hãy đặt ngân sách ở nhiều cấp:

- **Request:** giới hạn tổng số byte, số phần tử cấp cao nhất và số thuộc tính.
- **Collection:** giới hạn min/max cho từng mảng và số phần tử duy nhất nếu cần.
- **Phần tử:** giới hạn kích thước trường, số thuộc tính và kiểu dữ liệu của từng mục.
- **Cấu trúc lồng nhau:** giới hạn độ sâu, tổng số nút và tổng số phần tử trên toàn cây dữ liệu.
- **Tác vụ:** giới hạn số thao tác DB, số lời gọi dịch vụ ngoài, thời gian xử lý và số tệp được xử lý trong một request.
- **Người dùng/tenant:** áp dụng quota, rate limit và giới hạn tổng số bản ghi có thể tạo trong khoảng thời gian phù hợp.

Không dựa vào một `maxItems` duy nhất để bảo vệ mọi tài nguyên. Giới hạn phải được kiểm tra trước khi thực hiện vòng lặp tốn kém, tải tệp, giải nén, gọi dịch vụ ngoài hoặc ghi hàng loạt. Với phân trang, máy chủ cần áp dụng mức trần cho `pageSize` kể cả khi client yêu cầu một giá trị lớn hơn.

## 7. Kiểm tra quyền và tính hợp lệ của từng phần tử

Một collection có số lượng hợp lệ vẫn có thể chứa ID không thuộc về người gọi. Ví dụ, request cập nhật 10 tài liệu có thể có đúng 10 phần tử nhưng một số ID thuộc tenant khác. Cardinality không thay thế authorization.

Với mỗi phần tử:

1. Parse và xác thực định dạng ID.
2. Tải bản ghi bằng truy vấn có tham số.
3. Kiểm tra quyền truy cập và phạm vi tenant đối với chính bản ghi đó.
4. Kiểm tra trạng thái hiện tại và điều kiện nghiệp vụ.
5. Chỉ sau đó mới thực hiện thao tác.

Không chỉ kiểm tra số ID client gửi rồi giả định tất cả ID tồn tại hoặc được phép. Nếu API yêu cầu 5 tài nguyên, cần xác minh có đúng 5 tài nguyên khác nhau, hợp lệ và người gọi có quyền thao tác. Khi phát hiện ID không hợp lệ, chọn chính sách phản hồi nhất quán, tránh tiết lộ sự tồn tại của tài nguyên thuộc người dùng khác.

## 8. Ví dụ: API thêm thành viên vào nhóm

Giả sử mỗi nhóm có tối đa 100 thành viên, request có thể thêm từ 1 đến 20 thành viên mỗi lần và không được thêm trùng. Máy chủ cần:

```text
memberIds = parseRequestMemberIds(request)

if memberIds.count < 1 or memberIds.count > 20:
    reject("member_count_out_of_range")

normalizedIds = normalizeIds(memberIds)
if containsDuplicates(normalizedIds):
    reject("duplicate_member_ids")

members = loadMembers(normalizedIds)
if members.count != normalizedIds.count:
    rejectWithGenericInvalidSelection()

authorize(currentUser, group, members)

begin transaction
  lock group row so all membership changes for this group are serialized
  currentCount = countActiveMembers(group.id)
  existingIds = findActiveMemberships(group.id, normalizedIds)
  newMembers = members excluding existingIds
  if currentCount + newMembers.count > 100:
      rollback and reject("group_capacity_exceeded")
  insert newMembers using bound parameters
commit
```

Đây là pseudocode thể hiện thứ tự kiểm tra. Cơ chế khóa và transaction cụ thể cần phù hợp với database, đặc biệt khi nhiều request có thể thêm thành viên đồng thời. Mọi đường thêm hoặc xóa thành viên phải tuân theo cùng quy tắc khóa để phép đếm và cập nhật nhất quán. Nếu có thành viên đã tồn tại, nghiệp vụ cần quyết định đó là lỗi, thao tác idempotent hay được bỏ qua; trong ví dụ này, chỉ thành viên mới được tính vào sức chứa và được thêm vào nhóm.

Ví dụ này có ba giới hạn riêng: request có tối đa 20 ID, danh sách ID không trùng, và tổng số thành viên đang hoạt động của nhóm không vượt 100. Kiểm tra một trong ba giới hạn không thể thay cho hai giới hạn còn lại.

## 9. Phản hồi lỗi và kiểm thử giá trị biên

Thông báo validation nên nêu trường và loại ràng buộc bị vi phạm, chẳng hạn `items_too_few`, `items_too_many`, `duplicate_item` hoặc `group_capacity_exceeded`. Không trả stack trace, câu truy vấn, dữ liệu của tenant khác hoặc chi tiết nội bộ trong thông báo.

Với mỗi ràng buộc, hãy kiểm thử:

| Ràng buộc | Trường hợp cần thử | Kết quả mong đợi |
| --- | --- | --- |
| Min | Giá trị ngay dưới min, bằng min | Từ chối dưới min; chấp nhận đúng min nếu cận bao gồm |
| Max | Giá trị bằng max, ngay trên max | Chấp nhận đúng max nếu cận bao gồm; từ chối trên max |
| Collection | Thiếu trường, null, `[]`, 1 phần tử, max phần tử, max + 1 | Đúng semantics đã định nghĩa và đúng khoảng cardinality |
| Trùng lặp | ID giống nhau sau chuẩn hóa, phần tử trùng | Xử lý theo chính sách uniqueness |
| Nested data | Mảng con quá lớn, độ sâu quá cao, tổng số nút vượt mức | Từ chối trước khi xử lý tốn tài nguyên |
| Quan hệ | Không có bản ghi cha, nhiều bản ghi con hơn mức tối đa | Constraint và logic giao dịch giữ đúng cardinality |
| Đồng thời | Nhiều request cùng thêm phần tử vào gần ngưỡng max | Không vượt giới hạn sau khi các transaction hoàn tất |
| Quyền | ID hợp lệ về cú pháp nhưng thuộc tenant khác | Không cho phép thao tác trái quyền |

Kiểm thử cả API và các đường ghi khác như import, tác vụ nền hoặc công cụ quản trị. Xác nhận constraint database thực sự từ chối dữ liệu vi phạm. Với giới hạn phụ thuộc số bản ghi, cần có kiểm thử đồng thời để phát hiện race condition.

## 10. Danh sách rà soát khi triển khai

- Min/max đã được xác định theo nghiệp vụ, đơn vị đo và cận bao gồm/không bao gồm chưa?
- Mỗi collection đã có min/max cardinality và giới hạn tổng payload phù hợp chưa?
- Đã quy định rõ cách xử lý trường bị thiếu, `null` và collection rỗng chưa?
- Nếu collection cần duy nhất, đã kiểm tra phần tử trùng sau chuẩn hóa chưa?
- Quan hệ dữ liệu đã xác định bội số ở cả hai phía chưa?
- Database có `NOT NULL`, `CHECK`, `UNIQUE` và `FOREIGN KEY` phù hợp chưa?
- Giới hạn trên nhiều bản ghi có được thực thi an toàn trước thao tác đồng thời không?
- Mọi phần tử đều được kiểm tra quyền và phạm vi tenant chưa?
- Đã giới hạn độ sâu, tổng số phần tử và chi phí xử lý của dữ liệu lồng nhau chưa?
- Bộ kiểm thử có giá trị biên, trường hợp trùng, dữ liệu rỗng, request lớn và thao tác đồng thời chưa?

Ràng buộc min, max và cardinality tạo thành hợp đồng rõ ràng cho dữ liệu mà ứng dụng tiếp nhận và lưu trữ. Khi hợp đồng được thực thi ở API, kiểm tra quyền và database, ứng dụng giảm được lỗi nghiệp vụ, dữ liệu không nhất quán và nguy cơ bị lạm dụng tài nguyên.
