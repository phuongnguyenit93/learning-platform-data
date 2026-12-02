# Bền vững từng phần, toàn phần và hợp nhất các nhánh phiên bản

Một cấu trúc dữ liệu persistent giữ được các phiên bản cũ sau khi cập nhật. Tuy nhiên, không phải cấu trúc nào cũng cho phép cập nhật mọi phiên bản hoặc kết hợp hai nhánh lịch sử. Ba mức quan trọng là **partial persistence**, **full persistence** và **confluent persistence**. Chúng khác nhau ở quyền cập nhật phiên bản và cách các phiên bản liên hệ với nhau.

- **Partial persistence:** đọc được mọi phiên bản đã tạo, nhưng chỉ phiên bản mới nhất được phép cập nhật.
- **Full persistence:** có thể đọc và cập nhật bất kỳ phiên bản nào; cập nhật một phiên bản cũ tạo ra một nhánh mới.
- **Confluent persistence:** ngoài khả năng tạo nhánh, cấu trúc còn hỗ trợ kết hợp hai phiên bản thành một phiên bản mới.

Những mức này hữu ích cho lịch sử cấu hình, undo/redo, nhánh thử nghiệm, snapshot nhất quán và hệ thống cần so sánh hoặc hợp nhất trạng thái. Để triển khai đúng, cần quản lý gốc phiên bản, chia sẻ cấu trúc, quy tắc xung đột và bất biến của cấu trúc dữ liệu sau mỗi lần cập nhật hoặc hợp nhất.

Bài học thuộc module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Module xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị, đồng thời rèn cách đọc bất biến và đánh giá độ phức tạp thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp. Các mức persistence là cách áp dụng những nguyên tắc đó để quản lý nhiều trạng thái và lịch sử cập nhật.

## 1. Mô hình phiên bản

Một phiên bản là một trạng thái hoàn chỉnh của cấu trúc dữ liệu tại một thời điểm logic. Với cây persistent, phiên bản thường được đại diện bằng một con trỏ gốc. Với danh sách liên kết, đó là con trỏ đầu. Với mảng persistent, đó là gốc của trie hoặc cây phân nhánh.

Thao tác cập nhật nhận một phiên bản đầu vào và trả về một phiên bản mới. Nếu dùng structural sharing, các nút không đổi được dùng chung; các nút bị ảnh hưởng được tạo mới. Những nút đã chia sẻ không được sửa tại chỗ, nếu không các phiên bản khác cũng bị thay đổi.

Ví dụ, bắt đầu từ tập khóa V0:

~~~text
V0 = {10, 20, 30}
~~~

Ta có thể tạo hai trạng thái khác nhau:

~~~text
V1 = insert(V0, 40)   // {10, 20, 30, 40}
V2 = delete(V0, 20)   // {10, 30}
~~~

V1 và V2 cùng xuất phát từ V0. Cả hai thao tác không làm thay đổi V0. Nếu cấu trúc hỗ trợ full persistence, ta có thể tiếp tục cập nhật V1 hoặc V2 bất kỳ lúc nào.

### 1.1. Đồ thị phiên bản

Nếu mỗi cập nhật tạo đúng một phiên bản con từ một phiên bản cha, lịch sử có dạng cây:

~~~text
             V0
            /  \
          V1    V2
          |      \
          V3      V4
~~~

Mỗi nút là một phiên bản; cạnh từ cha tới con biểu diễn thao tác cập nhật. Trong mô hình này, một phiên bản chỉ có một cha. Khi cho phép hợp nhất hai phiên bản, lịch sử có thể trở thành đồ thị có hướng không chu trình (DAG), vì một phiên bản mới có thể có hai phiên bản cha.

### 1.2. Persistent không đồng nghĩa với lưu trữ bền vững

Persistent trong cấu trúc dữ liệu nói về việc giữ nhiều trạng thái logic có thể truy vấn trong vòng đời chương trình hoặc kho dữ liệu. Nó không tự bảo đảm dữ liệu còn nguyên sau khi tiến trình dừng hoặc máy mất điện. Muốn có độ bền trên đĩa, hệ thống vẫn cần snapshot, log, giao dịch hoặc cơ chế lưu trữ phù hợp.

## 2. Partial persistence

Trong **partial persistence**, mọi phiên bản đã tạo đều có thể được đọc, nhưng chỉ phiên bản mới nhất được cập nhật. Các cập nhật tạo thành một chuỗi tuyến tính:

~~~text
V0 -> V1 -> V2 -> V3 -> V4
~~~

Giả sử V0 là cấu hình ban đầu. Ta tạo V1 bằng cách thay giới hạn yêu cầu, V2 bằng cách đổi thời gian chờ, rồi V3 bằng cách thêm một cờ tính năng. Hệ thống có thể đọc lại V0, V1 hoặc V2 để so sánh lịch sử, nhưng thao tác ghi tiếp theo chỉ được thực hiện trên V3.

### 2.1. Đặc điểm

- Có thể truy vấn mọi phiên bản cũ.
- Mọi cập nhật đều bắt đầu từ phiên bản mới nhất.
- Lịch sử có một nhánh cập nhật chính, dễ theo dõi.
- Không cần giải quyết trường hợp hai nhánh độc lập cùng sửa một khóa.

Partial persistence phù hợp khi ứng dụng cần lịch sử để xem lại hoặc kiểm toán, nhưng không cần quay về một phiên bản cũ để tạo một nhánh cập nhật mới.

### 2.2. Cách triển khai đơn giản

Một cách triển khai là lưu danh sách các gốc phiên bản:

~~~text
versions = [root0]

update_latest(operation):
    old_root = versions[last]
    new_root = persistent_update(old_root, operation)
    append versions, new_root
    return new_root

read(version_id, query):
    root = versions[version_id]
    return persistent_query(root, query)
~~~

Hàm cập nhật luôn lấy gốc cuối danh sách. Hàm đọc có thể lấy bất kỳ gốc nào còn được giữ. Nếu cấu trúc bên dưới không chia sẻ dữ liệu, cách làm này vẫn đúng nhưng có thể tốn O(n) bộ nhớ cho mỗi snapshot. Persistent tree hoặc persistent list giúp chỉ tạo phần nút bị ảnh hưởng.

### 2.3. Ví dụ lịch sử cấu hình

| Phiên bản | Thay đổi | Có thể đọc? | Có thể cập nhật? |
|---|---|---|---|
| V0 | Cấu hình ban đầu | Có | Không |
| V1 | Tăng giới hạn tải | Có | Không |
| V2 | Điều chỉnh thời gian chờ | Có | Không |
| V3 | Bật tính năng mới | Có | Có |

Các phiên bản cũ vẫn có giá trị để so sánh hoặc khôi phục trạng thái bằng cách tạo lại một bản mới từ nội dung tương ứng. Trong mô hình partial persistence thuần túy, không sửa trực tiếp V1 để tạo nhánh riêng.

## 3. Full persistence

Trong **full persistence**, mọi phiên bản đều có thể được đọc và dùng làm đầu vào cho cập nhật. Khi cập nhật một phiên bản cũ, hệ thống tạo một phiên bản con mới mà không làm thay đổi phiên bản nguồn hoặc các nhánh khác.

~~~text
             V0
            /  \
          V1    V2
          |     / \
          V3   V4 V5
~~~

V1 và V2 được tạo từ V0. V3 tiếp tục từ V1; V4 và V5 là hai nhánh khác nhau được tạo từ V2. Tất cả phiên bản vẫn có thể được đọc nếu gốc của chúng còn được giữ.

### 3.1. Ví dụ hai nhánh cập nhật

Giả sử một tập hợp ban đầu:

~~~text
V0 = {red, green, blue}
~~~

Nhóm A tạo nhánh để thêm yellow:

~~~text
VA = insert(V0, yellow)
   = {red, green, blue, yellow}
~~~

Nhóm B tạo nhánh khác từ V0 để xóa green:

~~~text
VB = delete(V0, green)
   = {red, blue}
~~~

VA và VB cùng tồn tại và không ảnh hưởng lẫn nhau. Ta vẫn có thể truy vấn V0 để biết trạng thái ban đầu, VA để xem thử nghiệm của nhóm A và VB để xem thử nghiệm của nhóm B.

### 3.2. Cài đặt bằng path copying

Với cây persistent, cập nhật một khóa thường sao chép các nút trên đường tìm kiếm và chia sẻ cây con không đổi. Vì mỗi phiên bản có gốc riêng, cập nhật có thể bắt đầu từ bất kỳ gốc nào:

~~~text
update(version_root, operation):
    new_root = persistent_apply(version_root, operation)
    version_id = allocate_version_id()
    versions[version_id] = new_root
    return version_id
~~~

Điểm quyết định là persistent_apply không sửa các nút mà version_root đang tham chiếu. Với cây cân bằng, một cập nhật thường tạo O(log n) nút mới, cộng các nút cần thiết cho bước tái cân bằng. Với danh sách liên kết, thêm đầu tạo một nút mới O(1); cập nhật ở vị trí i cần sao chép tiền tố O(i).

### 3.3. Lợi ích và chi phí

Full persistence hỗ trợ nhánh thử nghiệm, undo/redo theo nhiều hướng và các phép tính dựa trên snapshot cũ. Đổi lại, hệ thống cần quản lý nhiều gốc hơn, theo dõi quan hệ cha-con và thu hồi nút khi không còn phiên bản nào sử dụng.

Nếu có b nhánh và mỗi nhánh tạo u cập nhật, tổng số nút mới phụ thuộc tổng số cập nhật trên mọi nhánh và số nút bị sao chép mỗi lần. Không nên ước lượng bộ nhớ chỉ bằng số phiên bản; một phiên bản có thể tạo rất ít nút mới, nhưng nhiều cập nhật ở vị trí sâu hoặc thay đổi lớn có thể tạo lượng dữ liệu đáng kể.

## 4. Confluent persistence

**Confluent persistence** mở rộng mô hình full persistence bằng cách cho phép kết hợp hai phiên bản để tạo một phiên bản mới. Thay vì chỉ có một phiên bản cha, phiên bản hợp nhất có thể có hai nguồn:

~~~text
             V0
            /  \
          V1    V2
            \  /
             V3
~~~

V1 và V2 là hai nhánh phát triển độc lập từ V0. V3 là kết quả hợp nhất. Lịch sử lúc này là một DAG: V3 phụ thuộc vào cả V1 lẫn V2.

Confluent persistence không có nghĩa mọi cấu trúc dữ liệu đều có một phép hợp nhất tự nhiên. Hệ thống phải định nghĩa rõ cách kết hợp nội dung, xử lý khóa bị sửa ở cả hai nhánh, xung đột xóa-cập nhật và các bất biến cần giữ sau hợp nhất.

### 4.1. Ví dụ hợp nhất hai bản đồ

Giả sử bản đồ ban đầu:

~~~text
V0 = {
    host: "api-a",
    timeout: 10,
    retries: 2
}
~~~

Nhánh A đổi host:

~~~text
VA = {
    host: "api-b",
    timeout: 10,
    retries: 2
}
~~~

Nhánh B đổi timeout:

~~~text
VB = {
    host: "api-a",
    timeout: 20,
    retries: 2
}
~~~

Vì hai nhánh sửa các khóa khác nhau, có thể hợp nhất thành:

~~~text
V3 = {
    host: "api-b",
    timeout: 20,
    retries: 2
}
~~~

Các giá trị host và timeout đều được giữ từ nhánh đã thay đổi tương ứng. Giá trị retries không đổi nên có thể chia sẻ hoặc lấy từ bất kỳ phiên bản nào.

### 4.2. Phát hiện xung đột bằng phiên bản gốc chung

Khi hai nhánh có cùng phiên bản gốc V0, có thể dùng so sánh ba chiều (three-way merge):

- Nếu hai nhánh có cùng giá trị, giữ giá trị đó.
- Nếu chỉ nhánh trái thay đổi so với gốc, lấy giá trị của nhánh trái.
- Nếu chỉ nhánh phải thay đổi so với gốc, lấy giá trị của nhánh phải.
- Nếu cả hai cùng thay đổi theo hai cách khác nhau, phát hiện xung đột và gọi quy tắc giải quyết.

Giả mã cho từng khóa:

~~~text
merge_value(base, left, right):
    if left == right:
        return left

    if left == base:
        return right

    if right == base:
        return left

    return CONFLICT
~~~

Trong triển khai thật, cần có một giá trị đánh dấu ABSENT để phân biệt khóa không tồn tại với khóa có giá trị null. Nhờ đó, xóa cũng được xem là một thay đổi. Ví dụ, nếu nhánh trái xóa khóa K còn nhánh phải cập nhật K, đây là xung đột xóa-cập nhật cần quy tắc nghiệp vụ quyết định.

### 4.3. Các chính sách giải quyết xung đột

| Chính sách | Cách xử lý | Khi phù hợp |
|---|---|---|
| Ưu tiên nhánh trái | Lấy giá trị từ phiên bản được chọn làm ưu tiên | Có thứ tự ưu tiên rõ ràng |
| Ưu tiên nhánh phải | Lấy giá trị từ phiên bản còn lại | Một nhánh có thẩm quyền cao hơn |
| Last-write-wins | Chọn thay đổi có dấu thời gian mới hơn | Dữ liệu có timestamp đáng tin cậy và chấp nhận mất cập nhật |
| Từ chối hợp nhất | Trả danh sách xung đột để người dùng xử lý | Cấu hình hoặc dữ liệu quan trọng |
| Hàm hợp nhất nghiệp vụ | Kết hợp theo quy tắc riêng của miền | Giá trị có thể cộng, gộp hoặc hợp nhất có ý nghĩa |

Không nên mặc định last-write-wins luôn an toàn. Đồng hồ giữa các máy có thể lệch, và thay đổi mới hơn về thời gian chưa chắc có ý nghĩa ưu tiên cao hơn. Với dữ liệu quan trọng, từ chối hợp nhất khi xung đột thường an toàn hơn việc âm thầm ghi đè.

## 5. Hợp nhất các cấu trúc khác nhau

Quy tắc merge phụ thuộc vào ngữ nghĩa của cấu trúc dữ liệu.

### 5.1. Persistent set

Với tập hợp, các phép hợp, giao và hiệu có thể tạo kết quả mới:

~~~text
union(A, B)
intersection(A, B)
difference(A, B)
~~~

Nếu ứng dụng chỉ cần hợp tất cả phần tử của hai tập, union là quy tắc rõ ràng. Nhưng nếu mỗi nhánh biểu diễn các thao tác thêm và xóa kể từ một phiên bản gốc, cần xác định xung đột khi một nhánh thêm phần tử còn nhánh kia xóa cùng phần tử.

### 5.2. Persistent map

Với map, cần hợp nhất theo từng khóa và so sánh giá trị của base, left, right. Nếu hai nhánh thay đổi các khóa khác nhau, có thể kết hợp độc lập. Nếu cùng thay một khóa, phải giải quyết xung đột theo chính sách.

Persistent hash trie hoặc balanced tree có thể chia sẻ các nhánh không đổi. Khi merge, nếu hai nút gốc con trỏ tới cùng một nút, có thể bỏ qua vùng đó vì nội dung giống nhau. Nếu hai nhánh có vùng khác nhau, chỉ duyệt và kết hợp phần bị thay đổi. Đây là lợi thế của structural sharing khi có định danh nút ổn định.

### 5.3. Persistent search tree

Với cây tìm kiếm, kết quả merge phải giữ bất biến thứ tự: mọi khóa trong cây con trái nhỏ hơn khóa ở nút và mọi khóa trong cây con phải lớn hơn. Nếu dùng AVL hoặc cây đỏ-đen, còn phải duy trì cân bằng và các metadata như chiều cao hoặc màu nút.

Một cách đơn giản là duyệt các khóa của hai cây rồi dựng lại cây kết quả; cách này có thể tốn O(n + m) thời gian và bộ nhớ cho kết quả. Thuật toán merge chuyên biệt có thể khai thác các cây con dùng chung và thứ tự khóa để giảm công việc khi hai phiên bản chỉ khác nhau ở một số vùng.

### 5.4. Danh sách liên kết bất biến

Hai danh sách có thể chia sẻ cùng phần đuôi, nhưng điều đó không tự tạo ra một phép merge theo thứ tự. Nếu cần nối A trước B, phải tạo lại các nút của A để nút cuối mới trỏ tới B. Nếu hai nhánh thêm phần tử khác nhau từ cùng một danh sách gốc, ứng dụng cần quyết định thứ tự các phần tử mới trong kết quả; cấu trúc danh sách không thể tự suy ra ý định đó.

## 6. Bất biến và an toàn của phiên bản sau hợp nhất

Hợp nhất chỉ đúng khi kết quả thỏa các bất biến của cấu trúc:

- **Danh sách:** liên kết phải tạo thành chuỗi hữu hạn, không vô tình tạo chu trình; nút dùng chung không bị sửa.
- **Cây tìm kiếm:** thứ tự khóa giữa nút cha và các cây con phải được giữ.
- **Cây cân bằng:** chiều cao, màu, hệ số cân bằng hoặc metadata phải được cập nhật đúng.
- **Heap:** quan hệ thứ tự giữa cha và con phải tiếp tục đúng.
- **Map:** mỗi khóa có tối đa một giá trị theo chính sách xung đột đã chọn; thao tác xóa phải phân biệt với giá trị null.
- **Cấu trúc tổng hợp:** các bộ đếm, tổng đoạn hoặc metadata dẫn xuất phải được tính lại cho các nút mới.

Không được sửa một nút đang được các phiên bản cha hoặc nhánh khác tham chiếu. Kết quả hợp nhất phải dùng nút mới cho phần thay đổi và chỉ chia sẻ những phần chắc chắn không đổi.

## 7. Độ phức tạp và chi phí quản lý

Không có một độ phức tạp chung cho mọi thuật toán merge. Chi phí phụ thuộc vào cấu trúc, kích thước hai phiên bản, số vùng khác nhau và cách phát hiện vùng chia sẻ.

| Hoạt động | Chi phí điển hình | Yếu tố ảnh hưởng |
|---|---:|---|
| Đọc một phiên bản | Theo cấu trúc nền | Ví dụ cây cân bằng O(log n) cho tìm kiếm |
| Cập nhật persistent tree cân bằng | O(log n) nút mới thường gặp | Đường tìm kiếm và tái cân bằng |
| Thêm đầu persistent list | O(1) | Tạo một nút |
| Sao chép snapshot toàn bộ | O(n) | Kích thước cấu trúc |
| Merge hai map tổng quát | O(n + m) trường hợp đơn giản | Số khóa trong hai map và chính sách xung đột |
| Merge có structural sharing | Có thể gần tỷ lệ với phần khác biệt | Khả năng nhận diện nút hoặc nhánh giống nhau |

Gọi n và m là số phần tử của hai phiên bản. Một merge tổng quát có thể cần xem xét O(n + m) khóa. Nếu hai phiên bản chia sẻ phần lớn cấu trúc và nút được định danh ổn định, thuật toán có thể bỏ qua các vùng giống hệt nhau. Tuy nhiên, hiệu quả đó phụ thuộc cách biểu diễn và không phải bảo đảm tự động của mọi persistent structure.

Ngoài chi phí tính toán, cần tính chi phí lưu metadata phiên bản, quan hệ cha-con, nhật ký thao tác, danh sách xung đột và các nút mới được tạo trong lúc hợp nhất.

## 8. Quản lý định danh và lịch sử phiên bản

Một hệ thống có nhiều nhánh cần quản lý phiên bản như các thực thể riêng:

- Mã phiên bản duy nhất.
- Một hoặc hai mã phiên bản cha.
- Thao tác hoặc thông điệp mô tả thay đổi.
- Gốc cấu trúc dữ liệu tương ứng.
- Thời điểm tạo và trạng thái hợp nhất nếu ứng dụng cần.

Ví dụ metadata:

~~~text
version_id: V3
parents: [V1, V2]
operation: merge
root: root_pointer_3
~~~

Không nên dùng địa chỉ bộ nhớ của gốc làm mã phiên bản. Địa chỉ có thể được tái sử dụng sau khi bộ nhớ được thu hồi, và hai phiên bản có thể cùng trỏ tới một gốc nếu thao tác không tạo thay đổi thực sự. Mã phiên bản cần ổn định độc lập với địa chỉ nút.

### 8.1. Giữ và thu hồi phiên bản

Một nút chỉ có thể được thu hồi khi không còn gốc phiên bản hoặc nút cha nào tham chiếu tới nó. Có thể dùng garbage collection, reference counting hoặc arena theo vòng đời. Khi xóa một phiên bản khỏi lịch sử, cần kiểm tra các phiên bản con và các nhánh khác có còn phụ thuộc vào nút đó hay không.

### 8.2. Lưu dấu nguồn gốc

Khi tạo V3 bằng cách hợp nhất V1 và V2, nên lưu cả hai phiên bản cha. Thông tin nguồn gốc giúp giải thích kết quả, kiểm tra xung đột và truy ngược thay đổi. Nếu chỉ lưu gốc V3 mà bỏ quan hệ cha, hệ thống có thể mất khả năng kiểm toán vì sao một giá trị được chọn.

## 9. Ứng dụng thực tế

### 9.1. Lịch sử cấu hình

Partial persistence phù hợp khi cần xem lại cấu hình theo thời gian và chỉ có một luồng cập nhật chính. Full persistence hữu ích khi muốn thử nhiều phương án từ cùng một cấu hình. Confluent persistence có ích khi cần kết hợp các thay đổi độc lập từ nhiều nhóm.

### 9.2. Undo và redo

Một chuỗi thao tác thông thường tạo các phiên bản mới. Undo chuyển con trỏ hiện tại về phiên bản cha; redo chuyển sang một phiên bản con đã chọn. Nếu người dùng chỉnh sửa sau khi quay lại một phiên bản cũ, full persistence tạo nhánh mới. Khi cần hợp nhất hai nhánh, ứng dụng cần cơ chế merge và giải quyết xung đột.

### 9.3. Trình soạn thảo cộng tác

Hai người dùng có thể tạo thay đổi từ cùng một snapshot. Hệ thống nhận hai nhánh và hợp nhất khi cả hai gửi thay đổi. Với văn bản, phép hợp nhất cần hiểu vị trí chèn, xóa, thứ tự thao tác và xung đột; persistent data structure giúp giữ các snapshot nhưng không tự giải quyết ngữ nghĩa cộng tác. CRDT hoặc thuật toán đồng bộ văn bản có thể cần thiết khi nhiều người chỉnh sửa đồng thời.

### 9.4. Phân tích dữ liệu theo phiên bản

Một hệ thống có thể lưu gốc của từng phiên bản dữ liệu và so sánh kết quả truy vấn trước/sau cập nhật. Persistent segment tree hỗ trợ truy vấn lịch sử trên các đoạn; persistent map hỗ trợ xem giá trị khóa ở từng phiên bản. Chia sẻ cấu trúc giúp tránh sao chép toàn bộ dữ liệu cho các thay đổi nhỏ.

## 10. So sánh ba mức persistence

| Tiêu chí | Partial persistence | Full persistence | Confluent persistence |
|---|---|---|---|
| Đọc phiên bản cũ | Có | Có | Có |
| Cập nhật phiên bản cũ | Không, chỉ cập nhật bản mới nhất | Có | Có |
| Tạo nhánh | Không | Có | Có |
| Hợp nhất hai phiên bản | Không phải khả năng cốt lõi | Không phải khả năng cốt lõi | Có |
| Đồ thị lịch sử | Chuỗi | Cây phiên bản | DAG có thể có nhiều cha |
| Xử lý xung đột nhánh | Không cần | Chưa cần nếu không merge | Phải có chính sách |
| Độ phức tạp thiết kế | Thường đơn giản nhất | Cần quản lý nhánh | Phức tạp nhất do merge |

Confluent persistence bao hàm khả năng làm việc với nhiều nhánh và thêm thao tác hợp nhất. Tuy nhiên, từ góc nhìn ứng dụng, một cấu trúc full persistent không tự động trở thành confluent persistent: cần có thuật toán merge được định nghĩa và bảo toàn bất biến.

## 11. Quy trình thiết kế một hệ thống nhiều phiên bản

1. **Xác định nhu cầu lịch sử:** chỉ cần đọc lại hay cần tạo nhánh từ phiên bản cũ?
2. **Xác định nhu cầu hợp nhất:** các nhánh có thể được kết hợp không, và dữ liệu có quy tắc merge tự nhiên không?
3. **Chọn cấu trúc nền:** danh sách, cây cân bằng, persistent map, segment tree hoặc cấu trúc phù hợp với thao tác chính.
4. **Chọn cách chia sẻ:** path copying, nút có lịch sử thay đổi hoặc snapshot theo khối.
5. **Định nghĩa phiên bản:** mã định danh, quan hệ cha, gốc và metadata cập nhật.
6. **Định nghĩa xung đột:** ưu tiên nhánh, từ chối merge, resolver nghiệp vụ hoặc cơ chế đồng bộ khác.
7. **Bảo vệ bất biến:** không sửa nút dùng chung và kiểm tra lại thứ tự, cân bằng, tổng hợp hoặc metadata sau merge.
8. **Quản lý vòng đời:** xác định thời gian giữ phiên bản, cách thu hồi nút và giới hạn bộ nhớ.
9. **Đo chi phí:** theo dõi số nút mới, kích thước lịch sử, thời gian cập nhật, truy vấn và merge.

## 12. Các lỗi thường gặp

### Nhầm full persistence với confluent persistence

Full persistence cho phép tạo nhiều nhánh từ phiên bản cũ. Nó không tự định nghĩa cách kết hợp hai nhánh. Nếu ứng dụng cần merge, phải thiết kế thêm thuật toán và chính sách xung đột.

### Hợp nhất mà không có phiên bản gốc

So sánh ba chiều cần biết trạng thái base. Nếu chỉ nhìn left và right, hệ thống khó phân biệt một giá trị được giữ nguyên với một giá trị được sửa về đúng giá trị cũ. Có thể dùng log thay đổi hoặc metadata khác, nhưng cần một nguồn thông tin tương đương.

### Dùng last-write-wins cho mọi dữ liệu

Timestamp không phải lúc nào cũng phản ánh thứ tự nghiệp vụ. Việc ghi đè có thể làm mất thay đổi hợp lệ. Chọn resolver theo ý nghĩa của dữ liệu và mức độ chấp nhận mất cập nhật.

### Sửa nút dùng chung trong lúc merge

Một thao tác hợp nhất chỉ sửa trực tiếp nút đang dùng chung có thể làm thay đổi cả hai nhánh đầu vào. Hãy tạo nút mới cho phần kết quả và chia sẻ vùng không đổi.

### Bỏ qua bất biến sau khi hợp nhất

Hai cây tìm kiếm hợp nhất theo danh sách khóa chưa chắc đã là cây cân bằng hợp lệ. Hai heap ghép các nút tùy ý có thể vi phạm quan hệ cha-con. Luôn kiểm tra hoặc xây dựng lại cấu trúc để thỏa bất biến.

### Không kiểm soát số lượng phiên bản

Giữ mọi gốc mãi mãi có thể giữ sống nhiều nút không còn cần thiết. Cần chính sách lưu lịch sử, xóa phiên bản và kiểm soát tham chiếu.

## 13. Ghi nhớ

Partial persistence cho phép đọc mọi phiên bản nhưng chỉ cập nhật phiên bản mới nhất. Full persistence cho phép cập nhật bất kỳ phiên bản nào và tạo nhiều nhánh. Confluent persistence cho phép hợp nhất hai phiên bản để tạo một phiên bản mới, khiến lịch sử có dạng DAG và đòi hỏi quy tắc xử lý xung đột.

Các mức persistence đều dựa trên việc giữ gốc phiên bản và không sửa dữ liệu đang được chia sẻ. Hãy chọn mức phù hợp với nhu cầu đọc lịch sử, tạo nhánh và hợp nhất; định nghĩa rõ ngữ nghĩa merge; bảo vệ bất biến của danh sách, cây, heap hoặc map; đồng thời quản lý bộ nhớ và nguồn gốc phiên bản. Cấu trúc persistent giữ được trạng thái cũ, còn việc kết hợp các trạng thái cần logic riêng phù hợp với dữ liệu của ứng dụng.
