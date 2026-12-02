# Đặc tả một bài toán quản lý danh sách từ yêu cầu còn mơ hồ

> **Chương:** Thực hành nền tảng  
> **Học phần:** COMPUTER_SCIENCE_FUNDAMENTALS  
> **Bối cảnh:** Luyện cách chuyển lời mô tả đời thường thành yêu cầu có thể thiết kế thuật toán, lựa chọn cấu trúc dữ liệu, lập trình và kiểm thử. Bài thực hành kết nối tư duy tính toán, biểu diễn thông tin, logic, độ phức tạp và lưu trữ dữ liệu.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phát hiện phần mơ hồ, thiếu hoặc mâu thuẫn trong một yêu cầu phần mềm.
2. Đặt câu hỏi để làm rõ đối tượng dữ liệu, hành vi, điều kiện biên và phạm vi.
3. Viết đặc tả đầu vào, đầu ra, quy tắc nghiệp vụ, trường hợp lỗi và tiêu chí chấp nhận.
4. Mô hình hóa dữ liệu và bất biến để các thao tác thêm, xem, sửa, xóa không tạo trạng thái sai.
5. Liên hệ đặc tả với thuật toán, cấu trúc dữ liệu, chi phí tính toán và cách lưu trữ.

**Sản phẩm cần hoàn thành:** một bản đặc tả ngắn nhưng đủ rõ để hai lập trình viên độc lập có thể xây dựng hệ thống cho kết quả tương đương trên cùng bộ kiểm thử.

## 1. Từ một câu nói đến một bài toán

Giả sử người dùng đưa ra yêu cầu:

> “Tôi muốn có một danh sách việc cần làm. Phải thêm, sửa, xóa, tìm được việc, xem việc nào đã xong. Dùng nhanh và đừng mất dữ liệu.”

Đây là **mô tả nhu cầu**, chưa phải đặc tả có thể lập trình trực tiếp. Cùng một câu nói, nhiều người có thể hiểu khác nhau:

- “Danh sách” là việc cá nhân hay việc dùng chung cho nhóm? Có nhiều danh sách hay chỉ một?
- “Sửa” cho đổi tên, trạng thái, thứ tự, hay mọi thuộc tính?
- “Tìm” theo từ chính xác, một phần tiêu đề, không phân biệt hoa thường hay dấu tiếng Việt?
- “Đã xong” là trạng thái hai giá trị hay có thêm “đang làm”, “tạm hoãn”?
- “Nhanh” nghĩa là bao nhiêu thời gian, với bao nhiêu mục và trên thiết bị nào?
- “Không mất dữ liệu” là còn dữ liệu sau khi mở lại ứng dụng, sau khi máy mất điện, hay được đồng bộ trên nhiều thiết bị?

**Bước tư duy quan trọng:** tách những điều người dùng thực sự nói khỏi các giả định mà người xây dựng hệ thống tự thêm vào.

| Câu nói | Phần chưa rõ | Hậu quả nếu tự đoán |
|---|---|---|
| “Thêm việc” | Trường bắt buộc, giới hạn độ dài, việc trùng tên | Dữ liệu rỗng hoặc bị từ chối tùy người lập trình |
| “Sửa việc” | Xác định việc bằng tên hay mã; sửa những trường nào | Sửa nhầm khi có hai việc cùng tên |
| “Xóa việc” | Xóa hẳn hay lưu trong thùng rác | Khác biệt về khả năng khôi phục |
| “Tìm việc” | Chuẩn hóa chữ, phạm vi tìm kiếm | Trả về kết quả khác nhau với cùng truy vấn |
| “Đừng mất dữ liệu” | Điều kiện khôi phục cần bảo đảm | Một bản chạy trong RAM có thể không đáp ứng mong đợi |
| “Dùng nhanh” | Khối lượng dữ liệu và ngưỡng phản hồi | Không có tiêu chí để nghiệm thu |

## 2. Khai thác yêu cầu bằng câu hỏi có mục đích

Khi trao đổi với người đặt hàng, ưu tiên câu hỏi ảnh hưởng đến **mô hình dữ liệu, hành vi và cách kiểm thử**.

| Nhóm | Câu hỏi cần hỏi | Lý do |
|---|---|---|
| Người dùng | Một người dùng hay nhiều người cùng sửa? | Quyết định quyền truy cập và xử lý đồng thời |
| Đối tượng | Mỗi việc cần những thông tin nào? | Xác định cấu trúc bản ghi |
| Định danh | Hai việc cùng tên có hợp lệ không? | Quyết định dùng mã định danh riêng |
| Trạng thái | Có thể chuyển từ “đã xong” về “chưa xong” không? | Định nghĩa chuyển trạng thái |
| Tìm kiếm | Tìm theo một phần tiêu đề? Có phân biệt hoa thường, dấu không? | Định nghĩa phép so khớp |
| Thứ tự | Danh sách hiển thị theo thứ tự nào? | Kết quả phải có tính xác định |
| Lưu trữ | Cần giữ dữ liệu qua những tình huống nào? | Chọn cách lưu và kiểm thử |
| Giới hạn | Dự kiến tối đa bao nhiêu việc, trên thiết bị nào? | Đánh giá hiệu năng và cấu trúc dữ liệu |

Nếu chưa gặp được người đặt hàng, ghi lại câu hỏi chưa trả lời và **đánh dấu các quyết định tạm thời là giả định**, không viết chúng như sự thật đã được xác nhận.

### Bộ giả định minh họa cho phiên bản 1

Để thực hiện một bài mẫu có thể kiểm thử, ta tạm giả định đã thống nhất:

- **A1:** Một người dùng trên một máy, quản lý một danh sách việc cá nhân; không có tài khoản hoặc chia sẻ nhóm.
- **A2:** Mỗi việc có tiêu đề; có hai trạng thái “chưa hoàn thành” và “hoàn thành”. Hai việc được phép trùng tiêu đề.
- **A3:** Người dùng thêm, xem, đổi tiêu đề, đặt trạng thái, xóa và tìm theo một phần tiêu đề.
- **A4:** Dữ liệu được giữ sau khi đóng và mở lại ứng dụng bình thường. Khả năng phục hồi sau mất điện hoặc hỏng thiết bị cần xác nhận riêng.
- **A5:** Hiển thị theo thứ tự tạo từ cũ đến mới. Bản đầu có giao diện đơn giản trên máy cục bộ.

Đây là **một cách chốt phạm vi minh họa**, không phải cách hiểu duy nhất của yêu cầu gốc. Trong dự án thật, mọi giả định ảnh hưởng đến nghiệm thu phải được người có thẩm quyền xác nhận.

## 3. Đóng khung bài toán và phạm vi

**Đầu vào:** thao tác của người dùng và dữ liệu hiện có của danh sách.  
**Đầu ra:** danh sách hoặc mục được cập nhật, kết quả tìm kiếm, hay thông báo lỗi xác định.  
**Trạng thái:** tập các việc, mã tiếp theo sẽ cấp, và dữ liệu lưu trên thiết bị.  
**Ràng buộc:** mỗi thao tác phải duy trì tính hợp lệ của tất cả mục.

**Trong phạm vi phiên bản 1:** một danh sách, thêm/xem/đổi tên/đánh dấu hoàn thành/xóa/tìm, lưu và mở lại dữ liệu.

**Ngoài phạm vi phiên bản 1:** người dùng nhiều thiết bị, đồng bộ qua mạng, chia sẻ nhóm, phân quyền, mức ưu tiên, hạn chót, nhắc việc, thùng rác, khôi phục sau sự cố phần cứng. Những mục này có thể trở thành yêu cầu mới sau khi được xác nhận.

Cách đóng khung giúp áp dụng **phân rã bài toán**: từ yêu cầu “quản lý danh sách”, tách thành những thao tác nhỏ có hợp đồng và phép kiểm thử rõ ràng.

## 4. Đặc tả dữ liệu

### 4.1. Mỗi việc là một bản ghi

| Trường | Kiểu logic | Quy tắc |
|---|---|---|
| `id` | Số nguyên dương | Tạo tự động, duy nhất, không thay đổi và không tái sử dụng sau khi xóa |
| `title` | Chuỗi Unicode | Bỏ khoảng trắng ở hai đầu, chuẩn hóa NFC, dài từ 1 đến 100 điểm mã Unicode sau chuẩn hóa |
| `completed` | Boolean | `false` khi tạo mới; `true` nghĩa là hoàn thành |
| `createdAt` | Thời điểm UTC | Gán khi tạo; không thay đổi khi sửa tiêu đề hoặc trạng thái |

Một bản ghi minh họa:

```json
{
  "id": 7,
  "title": "Ôn tập cấu trúc dữ liệu",
  "completed": false,
  "createdAt": "2026-11-29T09:00:00Z"
}
```

**Vì sao cần `id`?** Nếu có hai việc cùng tên “Mua sữa”, thao tác “xóa việc Mua sữa” không chỉ ra chính xác mục nào. Mã định danh giải quyết vấn đề này.

**Vì sao ghi rõ Unicode?** “100 ký tự” có thể được tính theo byte, điểm mã Unicode hoặc ký tự người dùng nhìn thấy. Ở bài mẫu này ta dùng **điểm mã Unicode sau NFC**; chẳng hạn một emoji ghép có thể chiếm nhiều điểm mã. Giao diện hướng người dùng có thể cần quy tắc đếm khác trong tương lai.

### 4.2. Trạng thái toàn bộ danh sách

Biểu diễn logic:

```text
State = {
    nextId: số nguyên dương,
    items: tập các Task, mỗi Task được tra cứu bằng id
}
```

**Bất biến** là điều luôn phải đúng trước và sau mỗi thao tác thành công:

1. Mọi `id` là số nguyên dương và không trùng nhau.
2. `nextId` lớn hơn mọi `id` từng được cấp; xóa một việc không làm giảm `nextId`.
3. Mọi `title` tuân thủ quy tắc chuẩn hóa và độ dài.
4. `completed` chỉ nhận `true` hoặc `false`.
5. `createdAt` không bị thay đổi sau khi tạo.
6. Thao tác thất bại không được làm thay đổi trạng thái đã lưu.

Hai trạng thái của một việc được mô hình hóa như sau:

```mermaid
stateDiagram-v2
    [*] --> ChuaHoanThanh: Tạo việc mới
    ChuaHoanThanh --> HoanThanh: Đặt completed = true
    HoanThanh --> ChuaHoanThanh: Đặt completed = false
    ChuaHoanThanh --> [*]: Xóa
    HoanThanh --> [*]: Xóa
```

Thao tác đặt lại cùng trạng thái được coi là **hợp lệ và không làm thay đổi giá trị**. Quy tắc này tránh việc “đánh dấu hoàn thành” hai lần lại vô tình đưa việc về trạng thái chưa hoàn thành.

## 5. Đặc tả hành vi bằng hợp đồng thao tác

Với mọi thao tác có ghi dữ liệu, hệ thống chỉ báo thành công sau khi đã lưu được trạng thái mới. Nếu không thể lưu, trả `STORAGE_ERROR` và giữ nguyên trạng thái trước thao tác.

| Mã | Thao tác | Đầu vào, điều kiện | Đầu ra và tác động khi thành công |
|---|---|---|---|
| R1 | `add(title)` | `title` là chuỗi hợp lệ sau chuẩn hóa | Tạo việc với `id = nextId`, `completed = false`, tăng `nextId`; trả bản ghi mới |
| R2 | `list()` | Không cần đầu vào | Trả mọi việc, `id` tăng dần; danh sách trống trả `[]` |
| R3 | `rename(id, title)` | `id` tồn tại, tiêu đề mới hợp lệ | Chỉ đổi `title`; trả bản ghi cập nhật |
| R4 | `setCompleted(id, value)` | `id` tồn tại, `value` là Boolean | Gán `completed = value`; trả bản ghi cập nhật |
| R5 | `remove(id)` | `id` tồn tại | Xóa đúng một việc; trả xác nhận đã xóa |
| R6 | `search(query)` | `query` là chuỗi | Trả các việc có tiêu đề chứa truy vấn, theo `id` tăng dần |
| R7 | `reopen()` | Có dữ liệu lưu hợp lệ từ lần chạy trước | Khôi phục các việc và `nextId`; không cấp lại mã đã dùng |

### Quy tắc xử lý lỗi

- `INVALID_TITLE`: tiêu đề không phải chuỗi, rỗng sau khi bỏ khoảng trắng, hoặc dài trên 100 điểm mã Unicode sau NFC.
- `INVALID_ID`: mã truyền vào không phải số nguyên dương; trong Python, giá trị Boolean cũng không được xem là mã hợp lệ dù `bool` là một kiểu con của `int`.
- `NOT_FOUND`: mã hợp lệ nhưng không có việc tương ứng.
- `INVALID_STATUS`: giá trị trạng thái không phải Boolean.
- `INVALID_QUERY`: truy vấn tìm kiếm không phải chuỗi.
- `STORAGE_ERROR`: không thể đọc/ghi dữ liệu theo hợp đồng lưu trữ; tuyệt đối không báo thao tác thành công khi việc ghi thất bại.
- `INTERNAL_ERROR`: trạng thái dự kiến vi phạm bất biến; đây là lỗi triển khai cần được ghi nhận và sửa, không phải lỗi người dùng.

**Thứ tự kiểm tra:** kiểm tra kiểu và giá trị đầu vào trước; sau đó kiểm tra sự tồn tại của `id`; cuối cùng mới thực hiện thay đổi và lưu. Với lỗi, trả mã lỗi rõ ràng thay vì tự sửa dữ liệu ngoài những quy tắc chuẩn hóa đã nêu.

### Quy tắc tìm kiếm chính xác

1. Bỏ khoảng trắng hai đầu truy vấn; chuẩn hóa cả truy vấn và tiêu đề về NFC.
2. So khớp chuỗi con sau khi chuyển về dạng không phân biệt chữ hoa/chữ thường bằng Unicode `casefold`.
3. **Vẫn phân biệt dấu tiếng Việt:** `"ca"` không tự động khớp `"cá"`.
4. Truy vấn rỗng sau khi bỏ khoảng trắng được hiểu là “không lọc”, trả toàn bộ danh sách.
5. Các kết quả giữ thứ tự `id` tăng dần.

Chẳng hạn, truy vấn `"ÔN"` tìm thấy `"Ôn tập cấu trúc dữ liệu"`; truy vấn `"on"` có thể không tìm thấy mục đó vì dấu được giữ nguyên. Đây là một quyết định đặc tả có thể kiểm thử, không phải hành vi mặc định của mọi hệ thống tìm kiếm.

### Ví dụ diễn tiến

Bắt đầu với `items = []` và `nextId = 1`:

1. `add("  Mua sữa  ")` tạo `{id: 1, title: "Mua sữa", completed: false}`.
2. `add("Ôn giải thuật")` tạo việc có `id = 2`.
3. `setCompleted(1, true)` đánh dấu việc 1 hoàn thành.
4. `search("MUA")` trả về việc 1; việc 2 không khớp.
5. `remove(2)` xóa việc 2, nhưng `nextId` vẫn là 3.
6. Đóng rồi mở lại ứng dụng: việc 1 còn đó và lần thêm tiếp theo nhận `id = 3`.

Nếu hệ thống cấp lại `id = 2` sau bước 6, nó đã vi phạm quyết định “không tái sử dụng mã”, ngay cả khi danh sách hiện tại không có mã 2.

## 6. Phác thảo thuật toán và lưu trữ

Đặc tả không buộc phải chọn một ngôn ngữ lập trình, nhưng nên chỉ ra cách hiện thực khả thi. Với phiên bản 1, có thể dùng ánh xạ `id → Task` trong bộ nhớ và lưu toàn bộ trạng thái vào tệp JSON trên máy.

Một bản lưu tối giản:

```json
{
  "schemaVersion": 1,
  "nextId": 3,
  "items": [
    {
      "id": 1,
      "title": "Mua sữa",
      "completed": true,
      "createdAt": "2026-11-29T09:00:00Z"
    }
  ]
}
```

**Quy trình ghi an toàn ở mức ứng dụng:** tạo bản sao trạng thái mới, kiểm tra bất biến, ghi JSON vào tệp tạm, thay thế tệp dữ liệu bằng thao tác đổi tên phù hợp với hệ điều hành, rồi mới công bố thành công và cập nhật trạng thái đang dùng. Khi đọc, phải kiểm tra `schemaVersion`, kiểu dữ liệu và tính duy nhất của các mã. Nếu tệp hỏng, báo lỗi và giữ tệp để chẩn đoán; không tự khởi tạo danh sách rỗng rồi ghi đè.

Cách dùng tệp tạm giúp giảm nguy cơ tệp bị ghi dở trong một số tình huống, nhưng **không tự tạo bảo đảm chống mất dữ liệu khi mất điện hoặc hỏng ổ đĩa**. Yêu cầu về mức bảo đảm đó phải được làm rõ và có thể dẫn đến cơ sở dữ liệu, giao dịch, sao lưu và chiến lược phục hồi.

Mã giả cho thao tác thêm:

```text
function add(rawTitle):
    if rawTitle is not a string:
        return INVALID_TITLE

    title = NFC(trim(rawTitle))
    if length_in_code_points(title) < 1 or length_in_code_points(title) > 100:
        return INVALID_TITLE

    candidate = copy_of(state)
    task = {
        id: candidate.nextId,
        title: title,
        completed: false,
        createdAt: current_UTC_time()
    }
    candidate.items[task.id] = task
    candidate.nextId += 1

    if not validate_invariants(candidate):
        return INTERNAL_ERROR
    if not persist(candidate):
        return STORAGE_ERROR

    state = candidate
    return task
```

Mã giả cho tìm kiếm:

```text
function search(rawQuery):
    if rawQuery is not a string:
        return INVALID_QUERY

    key = casefold(NFC(trim(rawQuery)))
    result = []

    for task in all_tasks:
        titleKey = casefold(NFC(task.title))
        if key is a substring of titleKey:
            append task to result

    sort result by id ascending
    return result
```

**Lưu ý:** so khớp chuỗi con theo biểu diễn Unicode đã chuẩn hóa là quy tắc của bài mẫu; một ứng dụng tìm kiếm đa ngôn ngữ thực tế có thể cần chính sách so khớp phức tạp hơn.

### Lựa chọn cấu trúc dữ liệu và độ phức tạp

Gọi `n` là số việc và bỏ qua chi phí xử lý chiều dài chuỗi khi so sánh ở mức tổng quát.

| Công việc | Cấu trúc/thuật toán minh họa | Chi phí dự kiến |
|---|---|---|
| Tra cứu theo `id` | Hash map / dictionary | Trung bình `O(1)` trong bộ nhớ |
| Thêm, sửa, xóa trong hash map | Thao tác theo khóa | Trung bình `O(1)` trong bộ nhớ, chưa tính ghi tệp |
| Liệt kê theo `id` tăng dần | Sắp xếp `n` mục | `O(n log n)` |
| Tìm chuỗi con trong mọi tiêu đề | Duyệt `n` mục, sắp xếp `k` kết quả | `O(n + k log k)` ở mức bản ghi, cộng chi phí so khớp chuỗi |
| Ghi lại toàn bộ JSON | Tuần tự hóa mọi mục | `O(n)` theo số mục nếu độ dài bản ghi bị chặn |
| Dung lượng bộ nhớ | Lưu `n` bản ghi | `O(n)` |

Vì mẫu lưu lại **toàn bộ tệp JSON sau mỗi thao tác ghi**, tổng chi phí của một lần thêm/sửa/xóa không còn là `O(1)` dù thao tác trên hash map trung bình là `O(1)`. Đây là lý do phải phân biệt **độ phức tạp của cấu trúc dữ liệu** với **chi phí của toàn hệ thống**. Khi số mục và tần suất ghi lớn, có thể cân nhắc SQLite và chỉ mục cho trường truy vấn phù hợp.

Trong thiết kế cục bộ này, chưa có lời gọi mạng. Nếu sau này nhiều người cùng truy cập qua máy chủ, đặc tả phải bổ sung xác thực, phân quyền, xử lý xung đột và điều kiện giao dịch khi cập nhật đồng thời.

## 7. Chuyển đặc tả thành kiểm thử chấp nhận

Một yêu cầu tốt cần kiểm chứng được từ hành vi quan sát. Bảng dưới đây được thiết kế từ R1–R7:

| Mã kiểm thử | Dữ liệu/ thao tác | Kết quả cần có |
|---|---|---|
| T01 | Thêm `"  Mua sữa  "` vào danh sách rỗng | Tạo mục `id = 1`, tiêu đề `"Mua sữa"`, trạng thái `false` |
| T02 | Thêm `"   "` | `INVALID_TITLE`; số mục và `nextId` không đổi |
| T03 | Thêm tiêu đề 101 điểm mã sau NFC | `INVALID_TITLE`; không thêm |
| T04 | Thêm hai mục cùng tiêu đề | Cả hai tồn tại với `id` khác nhau |
| T05 | Đổi tên việc 1 thành tiêu đề hợp lệ | Chỉ trường `title` của việc 1 thay đổi |
| T06 | Đổi tên việc không tồn tại | `NOT_FOUND`; dữ liệu không đổi |
| T07 | `setCompleted(1, true)` hai lần | Mục 1 vẫn hoàn thành; không bị đảo trạng thái |
| T08 | `setCompleted(1, "true")` | `INVALID_STATUS` vì đầu vào là chuỗi |
| T09 | Tìm `"MUA"` khi có `"Mua sữa"` | Có kết quả; không phân biệt hoa thường |
| T10 | Tìm `"ca"` khi chỉ có `"cá"` | Không có kết quả vì vẫn phân biệt dấu |
| T11 | Tìm `"   "` | Trả toàn bộ danh sách theo `id` tăng dần |
| T12 | Xóa `id = 2`, mở lại, thêm mục mới | Mục đã xóa không trở lại; mã mới lớn hơn mọi mã đã cấp |
| T13 | Giả lập lỗi ghi tệp khi đổi tên | `STORAGE_ERROR`; sau mở lại vẫn là tiêu đề cũ |
| T14 | Mở tệp lưu có hai mục trùng `id` | Báo lỗi dữ liệu; không tự bỏ qua mục hoặc ghi đè tệp |
| T15 | `list()` với danh sách rỗng | Trả `[]`, không báo lỗi |

Ví dụ tiêu chí chấp nhận theo dạng **Given–When–Then**:

> **Given** danh sách có hai mục cùng tiêu đề “Mua sữa” với mã 4 và 9.  
> **When** người dùng gọi `remove(4)`.  
> **Then** chỉ mục mã 4 bị xóa, mục mã 9 còn nguyên, và sau khi mở lại chương trình kết quả vẫn như vậy.

Trong kiểm thử thật, trạng thái ban đầu phải được thiết lập rõ cho từng trường hợp; không ngầm phụ thuộc kết quả của kiểm thử trước đó.

### Ma trận truy vết đơn giản

| Yêu cầu | Kiểm thử minh họa |
|---|---|
| R1 – Thêm | T01, T02, T03, T04 |
| R2 – Liệt kê | T11, T15 |
| R3 – Đổi tên | T05, T06, T13 |
| R4 – Đặt trạng thái | T07, T08 |
| R5 – Xóa | T12 và kịch bản Given–When–Then |
| R6 – Tìm kiếm | T09, T10, T11 |
| R7 – Khôi phục | T12, T13, T14 |

Ma trận giúp nhận ra **yêu cầu chưa có kiểm thử** hoặc **kiểm thử không gắn với yêu cầu nào**. Trong dự án lớn, đây cũng là một cách kiểm soát thay đổi khi đặc tả được sửa.

## 8. Bài thực hành tự làm

**Đề bài:** Bạn nhận được phản hồi mới: “Tôi muốn sắp xếp danh sách cho dễ nhìn, và đôi khi cần lấy lại việc đã xóa.” Không triển khai code ngay. Hãy sửa bản đặc tả theo quy trình:

1. Viết ít nhất **sáu câu hỏi làm rõ**. Ví dụ: sắp xếp theo tiêu đề hay thời gian; tăng hay giảm; áp dụng tạm thời hay lưu lại; khôi phục trong bao lâu; khôi phục có giữ nguyên mã không; xóa vĩnh viễn bằng cách nào?
2. Đặt tên các quyết định đã xác nhận và các giả định chưa xác nhận; nêu tác động đến cấu trúc dữ liệu.
3. Viết thêm hợp đồng cho `sort(mode)` và `restore(id)`, gồm đầu vào, đầu ra, lỗi và bất biến.
4. Bổ sung tối thiểu **tám trường hợp kiểm thử** cho việc sắp xếp, xóa mềm và khôi phục.
5. Phân tích sự khác nhau giữa lưu việc đã xóa trong cùng bảng với cờ `deleted` và chuyển sang vùng `trash` riêng; nhận xét tác động đến `list()`, `search()`, độ phức tạp và khả năng phục hồi.

**Gợi ý kiểm tra hướng đi:** nếu có thùng rác, cần quyết định xem mục đã xóa có xuất hiện trong kết quả tìm kiếm thông thường hay không. Nếu sắp xếp theo tên, cần quy tắc so sánh chuỗi tiếng Việt và cách xử lý các tiêu đề trùng nhau. Mỗi lựa chọn đều phải được ghi thành quy tắc quan sát được, rồi bổ sung kiểm thử tương ứng.

### Tiêu chí tự đánh giá

| Tiêu chí | Đạt khi |
|---|---|
| Làm rõ yêu cầu | Mọi thuật ngữ đa nghĩa quan trọng có câu hỏi hoặc quyết định tường minh |
| Mô hình dữ liệu | Mỗi trường có kiểu, ý nghĩa và ràng buộc rõ |
| Hành vi | Mỗi thao tác có đầu vào, kết quả, lỗi và tác động lên trạng thái |
| Tính nhất quán | Bất biến đúng qua thêm/sửa/xóa/khôi phục và khi lỗi lưu trữ |
| Kiểm thử | Có ca bình thường, điều kiện biên, dữ liệu sai và khôi phục sau mở lại |
| Tính khả thi | Chọn cấu trúc dữ liệu và lưu trữ phù hợp quy mô, nêu rõ chi phí hoặc giới hạn |

## 9. Những lỗi đặc tả thường gặp

- **Nhầm mong muốn với quy tắc:** “Dễ dùng” chưa cho biết thao tác nào, số bước nào, hoặc cần đo điều gì.
- **Không xác định danh tính bản ghi:** dùng tiêu đề làm khóa trong khi chấp nhận hai việc cùng tên.
- **Chỉ mô tả đường đi thành công:** bỏ qua tiêu đề rỗng, mã không tồn tại, lỗi ghi tệp và dữ liệu lưu hỏng.
- **Không thống nhất thứ tự hiển thị:** cùng tập dữ liệu nhưng mỗi lần chạy ra thứ tự khác.
- **Không phân biệt trạng thái trong RAM và trên đĩa:** trả thành công trước khi ghi, rồi mất dữ liệu khi khởi động lại.
- **Chọn cấu trúc dữ liệu mà không xét thao tác chủ đạo:** tối ưu tra cứu theo mã nhưng bỏ qua chi phí tìm chuỗi, sắp xếp, ghi tệp.
- **Chốt giả định như yêu cầu chính thức:** làm ra sản phẩm “đúng code” nhưng sai nhu cầu thực.

## Kết luận thực hành

Từ một yêu cầu mơ hồ, ta đã tạo ra **bản đặc tả có phạm vi, mô hình dữ liệu, bất biến, hợp đồng thao tác, quy tắc lỗi, chiến lược lưu trữ và kiểm thử chấp nhận**. Tư duy tính toán nằm ngay trong quá trình này: phân rã vấn đề, trừu tượng hóa dữ liệu, dùng logic để ràng buộc trạng thái, chọn thuật toán theo loại thao tác và đánh giá chi phí thực thi.

Một bản đặc tả đạt yêu cầu khi người khác có thể đọc nó để **xây dựng và kiểm thử** mà không phải tự quyết định lại những vấn đề cốt lõi.
