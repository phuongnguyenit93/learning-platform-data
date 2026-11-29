# Ảnh hưởng của dữ liệu thay đổi trong lúc lọc, đếm và phân trang

Khi dữ liệu được thêm, xóa hoặc cập nhật đồng thời với lúc ứng dụng lọc, đếm và phân trang, các lần đọc có thể quan sát những trạng thái khác nhau của cùng một tập dữ liệu. Một truy vấn trả về đúng kết quả tại thời điểm nó chạy không có nghĩa những truy vấn tiếp theo sẽ tiếp tục nhìn thấy cùng tập kết quả. Vì vậy, tổng số bản ghi, nội dung trang hiện tại và nội dung trang kế tiếp có thể không khớp hoàn toàn nếu dữ liệu thay đổi giữa các thao tác.

Spring Data KeyValue cung cấp API truy vấn, sắp xếp, đếm và phân trang thông qua `KeyValueTemplate`, repository, `QueryEngine` và adapter. Các abstraction này không tự tạo một snapshot xuyên suốt nhiều request. Mức độ nhất quán trong một thao tác phụ thuộc adapter và backend; muốn có một góc nhìn nhất quán qua nhiều lần đọc, ứng dụng cần dùng snapshot/transaction mà backend hỗ trợ hoặc thiết kế một mốc dữ liệu cố định.

## 1. Vì sao dữ liệu thay đổi làm kết quả phân trang lệch nhau?

Giả sử danh sách khách hàng đang hoạt động được sắp xếp theo `createdAt` tăng dần, sau đó theo `id`. Ứng dụng lấy trang có 10 phần tử:

```java
Sort sort = Sort.by(
        Sort.Order.asc("createdAt"),
        Sort.Order.asc("id")
);

KeyValueQuery<String> query = new KeyValueQuery<>(
        "status == 'ACTIVE'")
        .orderBy(sort)
        .skip(0)
        .limit(10);

Iterable<Customer> firstPage = keyValues.find(query, Customer.class);
```

Sau khi hiển thị trang đầu, ứng dụng lấy trang tiếp theo với `offset = 10`. Nếu trong khoảng thời gian đó một khách hàng mới được thêm vào vị trí đầu danh sách, các vị trí của những khách hàng cũ bị dịch xuống. Trang tiếp theo có thể chứa một khách hàng đã xuất hiện ở trang đầu. Nếu một khách hàng ở trước offset bị xóa, một khách hàng có thể bị đẩy lên và bị bỏ qua.

Vấn đề không nằm ở phép tính `offset` sai. Offset luôn được tính trên tập kết quả mà truy vấn nhìn thấy tại thời điểm thực thi. Khi tập kết quả thay đổi, cùng một offset có thể trỏ tới những entity khác nhau.

## 2. Phân biệt một truy vấn với nhiều lần đọc

Có ba phạm vi cần phân biệt:

| Phạm vi | Điều có thể bảo đảm | Điều không nên mặc định |
| --- | --- | --- |
| Một thao tác đọc | Adapter thực hiện thao tác theo semantics của chính nó. | Mọi adapter đều đọc từ một snapshot nguyên tử. |
| Nhiều thao tác trong cùng request, ví dụ `count()` rồi `find()` | Cả hai thao tác dùng cùng cấu hình adapter và kiểu entity. | Hai kết quả phản ánh đúng cùng một thời điểm dữ liệu. |
| Nhiều request lấy các trang khác nhau | Mỗi request có thể dùng cùng filter và sort. | Các trang cùng thuộc một snapshot cố định nếu backend không cung cấp cơ chế đó. |

Ví dụ một service thực hiện hai lời gọi riêng:

```java
long total = keyValues.count(Customer.class);

Iterable<Customer> page = keyValues.findInRange(
        20,
        10,
        Sort.by(Sort.Order.asc("createdAt"), Sort.Order.asc("id")),
        Customer.class
);
```

Giữa `count()` và `findInRange()`, một request khác có thể thêm hoặc xóa khách hàng. Khi đó `total` và `page` có thể mô tả hai trạng thái khác nhau. Nếu backend không thực hiện cả hai thao tác trong cùng một transaction snapshot, không có cơ sở để xem chúng là một kết quả thống kê nguyên tử.

Tương tự, `Page<T>` có thể cần lấy nội dung trang và thực hiện thêm thao tác đếm để tạo `totalElements`/`totalPages`. Tùy cách xây dựng page và implementation repository, thao tác đếm có thể được thực thi riêng. Nếu dữ liệu đổi giữa hai thao tác, metadata tổng số có thể không tương ứng chính xác với nội dung trang vừa lấy.

## 3. Các thay đổi dữ liệu và ảnh hưởng của chúng

### Thêm entity trước vị trí hiện tại

Giả sử trang đầu chứa các entity `A` đến `J`, trang kế tiếp dùng `offset = 10`. Một entity `X` được thêm vào đầu thứ tự trước khi trang thứ hai được đọc:

| Thời điểm | Thứ tự đầu danh sách | Kết quả với offset 10 |
| --- | --- | --- |
| Đọc trang đầu | A, B, C, D, E, F, G, H, I, J, K, L… | Trang đầu: A–J |
| Sau khi thêm X | X, A, B, C, D, E, F, G, H, I, J, K… | Trang hai: J, K, L… |

`J` xuất hiện lặp lại vì nó đã dịch từ vị trí thứ 10 sang vị trí thứ 11.

### Xóa entity trước vị trí hiện tại

Nếu `A` bị xóa sau khi trang đầu đã được hiển thị, các entity phía sau dịch lên một vị trí. Trang thứ hai với `offset = 10` có thể bắt đầu từ `L`, khiến `K` không xuất hiện ở trang nào trong phiên duyệt đó.

### Entity đi vào hoặc rời khỏi điều kiện lọc

Với filter `status == 'ACTIVE'`, cập nhật `status` từ `INACTIVE` sang `ACTIVE` làm entity đi vào tập kết quả. Cập nhật theo chiều ngược lại làm entity rời tập kết quả. Nếu thay đổi xảy ra trước khi trang tiếp theo được lấy, các vị trí có thể dịch chuyển và gây lặp hoặc bỏ sót tương tự thao tác thêm/xóa.

### Thay đổi thuộc tính sắp xếp

Nếu `createdAt`, `priority` hoặc một thuộc tính sort khác bị cập nhật, entity có thể di chuyển từ trang này sang trang khác. Một entity đã hiển thị có thể xuất hiện lại ở trang sau; một entity chưa được hiển thị có thể dịch lên trước offset và bị bỏ qua.

### Thay đổi dữ liệu trong khi đếm

Nếu có ghi/xóa đồng thời, số lượng mà `count()` trả về có thể phản ánh trạng thái quan sát được trong quá trình đếm. Với backend không cung cấp snapshot, không nên coi con số đó là tổng chính xác tại một mốc nghiệp vụ được khóa.

## 4. Sorting ổn định giúp gì và không giải quyết điều gì?

Sắp xếp rõ ràng là yêu cầu cơ bản của phân trang. Ví dụ:

```java
Sort sort = Sort.by(
        Sort.Order.asc("createdAt"),
        Sort.Order.asc("id")
);
```

`createdAt` xác định thứ tự nghiệp vụ; `id` làm tie-breaker để hai entity có cùng thời điểm vẫn có thứ tự xác định. Điều này tránh phụ thuộc vào thứ tự duyệt Map hoặc thứ tự ngẫu nhiên do adapter/backend trả về.

Tuy nhiên, sort ổn định chỉ xác định thứ tự của tập dữ liệu tại mỗi lần truy vấn. Nó không ngăn một entity mới được chèn vào, một entity cũ bị xóa hoặc một thuộc tính sort bị cập nhật. Do đó, sort ổn định giảm bất định do thứ tự nhưng không tạo snapshot và không ngăn offset bị dịch chuyển.

Đối với dữ liệu thay đổi liên tục, cần kết hợp sort với một chiến lược duyệt phù hợp, chẳng hạn cursor/keyset hoặc snapshot theo mốc thời gian.

## 5. Offset pagination và hiện tượng lặp/bỏ sót

Offset pagination chọn đoạn dữ liệu bằng cách bỏ qua một số lượng phần tử trong tập kết quả hiện tại:

\[
\text{offset} = \text{pageIndex} \times \text{pageSize}
\]

Nó dễ dùng với `KeyValueQuery.skip(offset).limit(rows)` hoặc `findInRange(offset, rows, type)`. Nhưng offset phụ thuộc vào vị trí, mà vị trí thay đổi khi tập dữ liệu bị thêm/xóa hoặc khi thứ tự thay đổi.

Ví dụ với page size bằng 3:

| Lần đọc | Dữ liệu tại thời điểm đọc | Offset | Kết quả |
| --- | --- | ---: | --- |
| Trang 0 | A, B, C, D, E, F | 0 | A, B, C |
| Có entity X được thêm đầu danh sách | X, A, B, C, D, E, F | — | — |
| Trang 1 | X, A, B, C, D, E, F | 3 | C, D, E |

Entity `C` bị lặp. Nếu `A` bị xóa thay vì thêm `X`, trang 1 với offset 3 sẽ là `E, F` và `D` có thể bị bỏ qua.

Với tập dữ liệu ít thay đổi, điều này có thể chấp nhận được. Với luồng dữ liệu biến động nhanh, offset pagination có thể không phù hợp cho quy trình cần duyệt hết mỗi entity đúng một lần.

## 6. Keyset/cursor pagination giảm ảnh hưởng của dịch chuyển vị trí

Keyset pagination xác định trang tiếp theo dựa trên giá trị của entity cuối cùng đã đọc, thay vì số lượng phần tử cần bỏ qua. Nếu sort theo `id` tăng dần và ID có thứ tự phù hợp với luồng duyệt, cursor có thể lưu ID cuối trang trước:

```text
Trang đầu:  id > ""           ORDER BY id ASC LIMIT 20
Trang sau:  id > "customer-20" ORDER BY id ASC LIMIT 20
```

Với sort nhiều thuộc tính, cursor phải lưu toàn bộ tuple sort. Ví dụ sort theo `createdAt ASC, id ASC`, điều kiện tiếp tục về mặt logic là:

```text
createdAt > lastCreatedAt
OR (createdAt = lastCreatedAt AND id > lastId)
```

Điều kiện tuple này tránh phụ thuộc offset và thường ổn định hơn khi có entity mới được thêm trước cursor. Tuy nhiên, keyset không tạo snapshot:

- Entity được thêm sau cursor có thể xuất hiện ở trang sau.
- Entity được thêm trước cursor sẽ không xuất hiện trong phần duyệt còn lại.
- Entity bị xóa trước khi đọc sẽ không còn trong kết quả.
- Entity thay đổi thuộc tính filter hoặc sort có thể đi vào/ra luồng duyệt.

Keyset phù hợp khi cần tiếp tục từ vị trí đã đọc và chấp nhận dữ liệu mới ở phía sau cursor theo quy tắc đã chọn. Nó không thay thế transaction snapshot nếu nghiệp vụ yêu cầu toàn bộ các trang phải phản ánh đúng cùng một trạng thái dữ liệu.

Không phải mọi `KeyValueAdapter` đều cung cấp cursor native. Với Map adapter, ứng dụng có thể xây dựng điều kiện tiếp tục nếu query engine hỗ trợ các phép so sánh cần thiết, nhưng phải đánh giá chi phí và semantics thực tế. Đừng giả định `Pageable` tự chuyển thành keyset pagination.

## 7. Dùng watermark hoặc mốc thời gian để cố định phạm vi

Một cách giảm biến động là cố định một mốc thời gian khi bắt đầu tác vụ. Ví dụ, khi bắt đầu xuất báo cáo, lấy `asOf = now()` và chỉ chọn entity có `createdAt <= asOf`:

```java
Instant asOf = clock.instant();

// Mọi trang của báo cáo đều dùng cùng mốc asOf.
// Criteria logic: status == ACTIVE AND createdAt <= asOf
```

Watermark giúp loại các entity được tạo sau khi tác vụ bắt đầu khỏi tập báo cáo. Nhưng chỉ lọc theo `createdAt` chưa đủ nếu các entity cũ vẫn có thể bị xóa hoặc cập nhật trạng thái. Muốn kết quả tái lập, cần thêm các điều kiện phù hợp:

- Các thuộc tính lọc và sort không đổi trong thời gian chạy báo cáo, hoặc dữ liệu có version lịch sử.
- Entity không bị xóa vật lý trước khi tác vụ đọc tới, hoặc backend giữ tombstone/version.
- Mọi trang dùng cùng watermark và cùng điều kiện filter.
- Quy tắc xử lý bản ghi đến muộn được xác định rõ.

Watermark là cách cố định phạm vi nghiệp vụ theo thời gian; nó không tự tạo snapshot vật lý của dữ liệu.

## 8. Khi nào cần snapshot thật sự?

Nếu yêu cầu là “mọi trang và tổng số phải phản ánh cùng một trạng thái dữ liệu”, cần một cơ chế snapshot được backend bảo đảm. Tùy công nghệ, có thể dùng:

- Transaction với isolation level cung cấp consistent snapshot cho các lần đọc liên quan.
- Snapshot/read timestamp của database nếu backend hỗ trợ.
- Materialized snapshot: chụp danh sách ID hoặc dữ liệu cần xuất vào một vùng lưu trữ riêng rồi phân trang trên snapshot đó.
- Versioned data hoặc event log để tái dựng trạng thái tại một thời điểm xác định.

Spring Data KeyValue là abstraction truy cập dữ liệu; không nên giả định `KeyValueTemplate` tự mở transaction snapshot trên mọi adapter. Nếu backend hoặc adapter không hỗ trợ transaction/snapshot, ứng dụng cần chọn phương án materialize hoặc chấp nhận consistency yếu hơn.

Với Map adapter trong một JVM, có thể tạm ngừng ghi và sao chép tập ID/value sang một collection riêng để tạo snapshot cho tác vụ ngắn. Việc này tiêu thụ bộ nhớ theo kích thước snapshot và chỉ nhất quán nếu quá trình sao chép được bảo vệ trước các thao tác ghi đồng thời bằng một cơ chế đồng bộ phù hợp. Cách khóa cục bộ không bảo vệ được các tiến trình khác vì mỗi tiến trình có Map riêng.

## 9. Xử lý `count` và nội dung trang như hai thông tin có thời điểm khác nhau

Khi trả dữ liệu cho API, hãy cân nhắc ý nghĩa của `totalElements`. Nếu backend không cung cấp snapshot, tổng số có thể thay đổi ngay sau khi trả response. Một client có thể nhận `totalElements = 100`, nhưng khi yêu cầu trang kế tiếp thì chỉ còn 99 entity.

Các lựa chọn thiết kế:

| Nhu cầu sản phẩm | Cách biểu diễn phù hợp |
| --- | --- |
| Danh sách vận hành thông thường, dữ liệu có thể đổi | Trả page content và total hiện tại; chấp nhận total có thể thay đổi ở request sau. |
| Chỉ cần biết còn dữ liệu để tải tiếp | Dùng `Slice`/hasNext hoặc cursor nếu repository/adapter hỗ trợ, tránh phụ thuộc total chính xác. |
| Báo cáo cần con số chính xác tại một thời điểm | Dùng transaction snapshot, read timestamp hoặc materialized snapshot của backend. |
| Export cần xử lý hết tập dữ liệu không lặp | Tạo snapshot ID/version hoặc dùng keyset trên dữ liệu có quy tắc cập nhật phù hợp. |
| Dashboard chấp nhận số liệu gần đúng | Ghi rõ thời điểm thống kê và tần suất làm mới. |

Không nên dùng `totalElements` để điều khiển một quy trình tài chính hoặc đối soát chính xác nếu backend không bảo đảm snapshot cho cả count và dữ liệu. Với các nghiệp vụ đó, cần thiết kế transaction hoặc snapshot ở tầng lưu trữ.

## 10. Map adapter và cập nhật đồng thời

Map adapter mặc định giữ dữ liệu trong bộ nhớ của tiến trình. Cấu trúc Map được sử dụng hỗ trợ truy cập đồng thời ở mức collection, nhưng thread safety của collection không đồng nghĩa với snapshot isolation cho query.

Với cấu trúc dựa trên `ConcurrentHashMap`, iterator có tính *weakly consistent*: iterator không ném `ConcurrentModificationException` chỉ vì map bị thay đổi đồng thời, và có thể quan sát một số thay đổi xảy ra trong lúc duyệt. Nó không hứa rằng toàn bộ vòng duyệt nhìn thấy đúng một trạng thái nguyên tử tại một thời điểm. Các thao tác như `size()` trong khi có cập nhật đồng thời cũng không nên được hiểu là snapshot chính xác cho một mốc nghiệp vụ.

Điều này có ý nghĩa khi query engine lọc hoặc đếm các entry trong lúc thread khác đang ghi/xóa. Kết quả có thể phản ánh trạng thái quan sát được trong quá trình thực thi, tùy implementation. Không suy ra transaction hoặc tính nhất quán snapshot chỉ từ việc Map adapter sử dụng cấu trúc thread-safe.

Ngoài ra, Map store của mỗi JVM là độc lập. Nếu ứng dụng chạy nhiều instance, mỗi instance có thể trả về count và page khác nhau vì dữ liệu không tự chia sẻ giữa các Map trong bộ nhớ. Muốn nhiều instance nhìn thấy cùng trạng thái, cần một backend dùng chung.

## 11. Các chiến lược giảm sai lệch trong ứng dụng

Chọn biện pháp theo mức nhất quán mà nghiệp vụ yêu cầu:

1. **Luôn sort ổn định:** thêm ID hoặc khóa duy nhất làm tie-breaker để thứ tự không phụ thuộc iteration order.
2. **Giữ filter nhất quán:** lưu lại criteria, tenant, trạng thái và watermark trong token phân trang để các request dùng cùng phạm vi.
3. **Giới hạn thời gian duyệt:** với tác vụ đọc lô, xử lý nhanh và checkpoint cursor để giảm khoảng thời gian dữ liệu có thể thay đổi.
4. **Dùng keyset/cursor khi thích hợp:** tránh dịch chuyển do offset lớn và các insert trước vị trí đã đọc.
5. **Dùng snapshot cho nghiệp vụ cần chính xác:** chọn transaction/read timestamp hoặc materialize dữ liệu.
6. **Phân biệt số liệu hiện tại với số liệu snapshot:** trả thời điểm tính count hoặc đánh dấu kết quả là dữ liệu gần thời gian thực.
7. **Không dựa vào check-then-act:** nếu quy trình yêu cầu uniqueness hoặc đếm rồi cập nhật chính xác, dùng thao tác nguyên tử/transaction do backend cung cấp.

## 12. Ví dụ token phân trang có cursor và watermark

Một API có thể trả về token chứa mốc tiếp tục và thời điểm bắt đầu tác vụ:

```json
{
  "status": "ACTIVE",
  "asOf": "2026-11-28T10:00:00Z",
  "lastCreatedAt": "2026-11-28T09:42:00Z",
  "lastId": "customer-204",
  "pageSize": 50
}
```

Request tiếp theo gửi lại token này. Server dùng cùng `status`, `asOf` và sort tuple để tạo điều kiện tiếp tục sau `(lastCreatedAt, lastId)`. Token nên được ký hoặc xác thực nếu client không được phép tự sửa filter, tenant hay mốc dữ liệu. Token chỉ lưu vị trí tiếp tục và phạm vi logic; nó không tự lưu snapshot của entity.

Nếu backend hỗ trợ snapshot ID hoặc transaction token, có thể đưa định danh snapshot vào token để mọi trang đọc cùng snapshot. Nếu backend không có khả năng đó, phải mô tả rõ kết quả là cursor trên dữ liệu đang thay đổi, không phải snapshot.

## 13. Kiểm thử khi dữ liệu thay đổi giữa các lần đọc

Các bài test nên mô phỏng thay đổi ở đúng thời điểm giữa count và page hoặc giữa hai page. Ví dụ với offset pagination:

Ví dụ giả định entity test `Customer` có `@KeySpace("customers")`, thuộc tính `id` được đánh dấu `@Id` và constructor `Customer(String id, String email, String status)`.

```java
// Bước 1: tạo A, B, C, D, E, F theo thứ tự ID.
Iterable<Customer> page0 = keyValues.findInRange(
        0, 3, Sort.by(Sort.Order.asc("id")), Customer.class);

// Bước 2: chèn entity có ID đứng trước các entity cũ.
keyValues.insert(new Customer("00", "new@example.test", "ACTIVE"));

// Bước 3: đọc trang tiếp theo trên tập dữ liệu đã thay đổi.
Iterable<Customer> page1 = keyValues.findInRange(
        3, 3, Sort.by(Sort.Order.asc("id")), Customer.class);
```

Với dữ liệu ban đầu `A, B, C, D, E, F`, trang đầu chứa `A, B, C`. Sau khi thêm `00`, thứ tự là `00, A, B, C, D, E, F`; trang thứ hai với offset 3 bắt đầu bằng `C`, vì vậy `C` bị lặp.

Nên có các test riêng cho:

- Chèn entity trước offset giữa hai trang.
- Xóa entity trước offset giữa hai trang.
- Cập nhật thuộc tính filter khiến entity đi vào/ra tập kết quả.
- Cập nhật thuộc tính sort khiến entity di chuyển giữa các trang.
- Thêm/xóa entity giữa `count()` và `find()`.
- Hai request đồng thời thực hiện query trên cùng Map store.
- Cursor/keyset khi thêm entity trước và sau cursor.
- Snapshot/materialized result khi cần bảo đảm kết quả tái lập.

Test cần xác nhận hành vi mà ứng dụng chấp nhận, không nên khẳng định một kết quả concurrent cụ thể nếu adapter không cung cấp contract snapshot. Với Map adapter, có thể kiểm tra các kịch bản thay đổi tuần tự giữa hai lời gọi để tái hiện dịch chuyển offset một cách xác định.

## 14. Checklist thiết kế lọc, đếm và phân trang trên dữ liệu biến động

- Xác định endpoint cần dữ liệu gần thời gian thực hay snapshot nhất quán.
- Dùng sort ổn định và tie-breaker duy nhất.
- Dùng cùng filter và watermark trong suốt một phiên duyệt.
- Hiểu rằng count và page content có thể được đọc ở các thời điểm khác nhau.
- Không giả định `Page<T>` tự cung cấp snapshot transaction.
- Chọn offset cho tập dữ liệu ít biến động; cân nhắc cursor/keyset cho luồng thay đổi thường xuyên.
- Dùng transaction snapshot hoặc materialize khi nghiệp vụ cần kết quả chính xác tại một thời điểm.
- Với Map adapter, phân biệt thread-safe collection với snapshot isolation.
- Khi chạy nhiều instance, dùng backend chung nếu cần cùng một góc nhìn dữ liệu.
- Viết test mô phỏng insert, delete và update giữa các lần đọc.

Lọc, đếm và phân trang trên dữ liệu thay đổi là các thao tác đọc những trạng thái có thể khác nhau. Sort ổn định giúp xác định thứ tự; cursor giảm lệch do vị trí offset; watermark cố định một phần phạm vi; snapshot backend mới có thể bảo đảm nhiều lần đọc cùng phản ánh một trạng thái. Hãy chọn mức nhất quán dựa trên yêu cầu nghiệp vụ và khả năng thật sự của adapter/backend.

## Tài liệu tham khảo

- [Spring Data KeyValue — Template API, querying, sorting và pagination](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)
- [Spring Data KeyValue — Repository query methods](https://docs.spring.io/spring-data/keyvalue/reference/repositories/query-methods-details.html)
- [Java API — `ConcurrentHashMap` consistency guarantees](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html)
- [Spring Data KeyValue — `KeyValueOperations` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueOperations.html)
