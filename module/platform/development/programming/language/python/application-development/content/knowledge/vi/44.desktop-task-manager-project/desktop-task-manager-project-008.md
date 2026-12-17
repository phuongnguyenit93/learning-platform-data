# Kiểm thử lỗi lưu dữ liệu, thao tác trùng và thông điệp đến sau khi hủy hoặc đóng cửa sổ

> **Trọng tâm bài học:** đặc tả các hậu điều kiện của lỗi lưu, thao tác trùng và kết quả đến sau khi hủy chờ hoặc đóng cửa sổ. **Nguyên tắc cốt lõi:** tách dữ liệu đã chốt, hiểu biết của bộ điều phối và quyền trình bày kết quả; một vé hết hiệu lực không có nghĩa thao tác ghi đã được hoàn tác.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Chuyển yêu cầu “không mất dữ liệu, không lưu trùng” thành các điều kiện quan sát được.
- Phân biệt lỗi chắc chắn chưa ghi với kết quả ghi chưa xác định.
- Thiết kế ca kiểm thử thao tác trùng ở cả tầng điều phối và tầng kho dữ liệu.
- Phân biệt hủy chờ kết quả, xác nhận hủy trước khi ghi và đóng cửa sổ.
- Dùng định danh yêu cầu, lần thử và phiên cửa sổ để nhận diện thông điệp cũ.
- Viết fixture, chuỗi sự kiện và kết quả mong đợi đủ rõ để người khác hiện thực kiểm thử sau này.

Cần hiểu cấu trúc dữ liệu Python, ngoại lệ, ranh giới giao dịch và mô hình controller/presenter tách khỏi widget. Không cần có sẵn ứng dụng desktop để làm bài.

Một ứng dụng quản lý công việc desktop không chỉ cần lưu đúng khi mọi thứ thuận lợi. Nó còn phải giữ bản nháp khi lưu thất bại, không tạo hai công việc vì một lần nhấp kép, và không đưa kết quả cũ vào cửa sổ đã đóng hoặc một phiên chỉnh sửa mới. Ba nhóm tình huống này liên quan với nhau: sau khi người dùng ngừng chờ, thao tác lưu vẫn có thể hoàn tất; nếu thử lại mà không biết kết quả cũ, ứng dụng có thể tạo dữ liệu trùng.

Bài học thuộc dự án quản lý công việc desktop trong module **PYTHON_APPLICATION_DEVELOPMENT**. Trọng tâm là thiết kế kiểm thử tại ranh giới giữa điều phối lưu, kho dữ liệu và trạng thái trình bày của ứng dụng Python. Các nguyên tắc có thể dùng lại ở công cụ dòng lệnh hoặc dịch vụ web, nhưng bài này không triển khai máy chủ, giao diện hay ứng dụng thực tế.

**Phạm vi thực hành:** chỉ dùng dữ liệu hư cấu trong bộ nhớ, bảng chuyển trạng thái và chuỗi sự kiện giả lập. Không mở cơ sở dữ liệu hoặc tệp thật, không tạo luồng, không tự động hóa thao tác giao diện và không thực thi bộ kiểm thử. Mọi đoạn mã bên dưới là đặc tả dữ liệu để đọc, phân tích và đối chiếu bằng tay. Chúng không phải bằng chứng rằng một ứng dụng đã được kiểm thử thành công.

## 1. Chốt hợp đồng trước khi nghĩ đến công cụ

### 1.1. Ba sự thật độc lập

Khi xem một ca kiểm thử, phải ghi riêng:

1. **Kho dữ liệu đã thay đổi gì?** Ví dụ đã có công việc `task-17` hay chưa.
2. **Bộ điều phối biết gì?** Ví dụ yêu cầu `op-41` đang chờ, đã áp dụng hay chưa rõ kết quả.
3. **Phiên cửa sổ hiện tại được phép hiển thị gì?** Ví dụ còn sống, còn quan tâm tới kết quả hay đã đóng.

Không được suy ra trạng thái kho dữ liệu từ một nhãn “Đang lưu”, và cũng không được suy ra rằng chưa ghi chỉ vì cửa sổ không nhận được thông báo thành công.

Trong fixture của bài, `store` là **mô hình dữ liệu đã chốt**, không phải một kho lưu bền thật. Việc thay đổi `store` bằng tay trong chuỗi sự kiện chỉ mô tả một kết quả giả định của tầng lưu. Nó không chứng minh tính bền vững khi mất điện, tính đúng của SQLite hay tính nguyên tử của hệ thống tệp.

### 1.2. Hợp đồng sản phẩm dùng trong bài

Ứng dụng hư cấu quản lý công việc có các quy tắc sau:

| Tình huống | Quy tắc đã chọn |
|---|---|
| Lưu hợp lệ | Gửi một ảnh chụp bất biến của bản nháp; chỉ báo thành công sau kết quả đã áp dụng |
| Đang lưu | Không cho sửa nội dung và không nhận thêm lần gửi từ cùng trình chỉnh sửa |
| Lỗi xác nhận chưa áp dụng | Giữ bản nháp, không đổi dữ liệu đã chốt, cho phép thử lại |
| Chưa xác định đã ghi hay chưa | Giữ bản nháp và định danh thao tác; chặn tạo thao tác thay thế cho cùng công việc đến khi đối soát |
| Hủy khi đang chờ | Ngừng trình bày kết quả cho lượt chờ cũ; không cam kết hoàn tác việc lưu |
| Đóng cửa sổ được chấp nhận | Phiên trình bày kết thúc; không cho kết quả muộn gọi vào phiên đó |
| Yêu cầu đóng bị từ chối | Cửa sổ vẫn sống; kết quả phù hợp vẫn được tiếp nhận |
| Tạo hai công việc cùng tiêu đề | Được phép nếu là hai ý định riêng, có định danh thao tác và định danh công việc khác nhau |

Để tránh mơ hồ, “hủy” trong các ca chính là **hủy chờ ở tầng trình bày**. Nếu sản phẩm muốn nút Hủy bảo đảm “không có gì được ghi”, phải có một hợp đồng khác, gồm xác nhận từ tầng lưu rằng thao tác chưa áp dụng. Việc người dùng nhấn nút không tự cung cấp xác nhận đó.

Trong chính sách của bài, hủy chờ vẫn giữ bản nháp để đối soát. Nếu người dùng đồng ý đóng và bỏ bản nháp, bản nháp không được cam kết khôi phục. Không được dùng cùng một kỳ vọng “giữ bản nháp trong cửa sổ” cho cả cửa sổ còn sống lẫn phiên đã kết thúc.

## 2. Định danh đúng để kiểm thử đúng

Một biến `is_saving` là không đủ để phân biệt nhiều lượt lưu theo thời gian. Dùng các định danh với vai trò tách biệt:

| Trường | Ý nghĩa | Vòng đời |
|---|---|---|
| `task_id` | Công việc miền nghiệp vụ | Không đổi khi cập nhật cùng công việc |
| `op_id` | Một ý định ghi với một payload cụ thể | Giữ nguyên khi phát lại cùng ý định để đối soát/thử lại |
| `attempt_id` | Một lần gửi của ý định đó | Mới ở mỗi lần gửi lại |
| `window_id` | Một phiên cửa sổ logic | Mới khi mở phiên cửa sổ khác |
| `generation` | Lượt quan tâm kết quả trong phiên | Tăng khi hủy lượt chờ hoặc thay ngữ cảnh |
| `draft_revision` | Phiên bản bản nháp đã chụp | Dùng đối chiếu với dữ liệu mà lần gửi thực sự nhận |

`op_id` không phải tiêu đề công việc. Hai công việc “Soạn báo cáo” vẫn có thể là hai bản ghi hợp lệ. Ngược lại, cùng `op_id` với payload khác phải bị coi là xung đột hợp đồng, không được âm thầm sửa ý nghĩa thao tác cũ.

Một vé kết quả trong bài có dạng:

```python
TICKET_A = {
    "window_id": "win-1",
    "generation": 7,
    "op_id": "op-41",
    "attempt_id": "attempt-1",
    "draft_revision": 3,
}
```

Điều kiện chấp nhận kết quả ở tầng trình bày là phép **và**, không phải phép **hoặc**:

```text
cửa_sổ_còn_sống
VÀ còn một vé đang chờ
VÀ window_id khớp
VÀ generation khớp
VÀ op_id khớp
VÀ attempt_id khớp
VÀ draft_revision khớp với ảnh chụp đã gửi
```

Điều kiện này là thiết kế của ví dụ, không phải API có sẵn của Python hay Qt. Mọi thay đổi widget và thông báo gắn với phiên phải nằm **sau** bước kiểm tra. Nếu ghi nhãn thành công trước rồi mới phát hiện vé cũ, bước kiểm tra không còn bảo vệ được người dùng.

Trong một triển khai Qt, tài liệu `QObject::disconnect()` lưu ý sự kiện đã được xếp hàng vẫn có thể được chuyển đến sau khi ngắt kết nối. Vì vậy, ngắt kết nối không thay thế được việc kiểm tra hiệu lực của lượt nhận. Nhận xét này không có nghĩa Qt cho phép gọi tùy ý vào đối tượng đã bị hủy. [Tài liệu Qt về `QObject::disconnect()`](https://doc.qt.io/qt-6/qobject.html#disconnect)

## 3. Xây fixture bộ nhớ có ranh giới rõ ràng

### 3.1. Dữ liệu gốc

Mỗi ca bắt đầu từ bản sao độc lập của dữ liệu gốc, trừ khi ca nói rõ trạng thái đầu khác. Không dùng kết quả ca trước làm đầu vào ngầm cho ca sau.

```python
BASELINE = {
    "store": {
        "tasks": {
            "task-01": {"title": "Đọc tài liệu", "done": False},
        },
        "applied_ops": {},
        "mutation_count": 0,
    },
    "view": {
        "window_id": "win-1",
        "generation": 7,
        "alive": True,
        "phase": "editing",
        "draft": {
            "task_id": "task-17",
            "title": "Soạn báo cáo",
            "done": False,
        },
        "draft_revision": 3,
        "dirty": True,
        "pending_ticket": None,
    },
    "operations": {},
    "observations": {
        "save_requests": [],
        "view_effects": [],
        "ignored_messages": [],
    },
}

PAYLOAD_A = {
    "task_id": "task-17",
    "title": "Soạn báo cáo",
    "done": False,
}
```

Đây chỉ là các literal dữ liệu. Không có bộ xử lý sự kiện hay hàm ghi dữ liệu được triển khai ở đây. Khi lập bảng diễn tiến, hãy dùng một bản sao sâu về mặt ý nghĩa: đổi `view.draft.title` không được làm đổi `PAYLOAD_A` đã gắn với yêu cầu lưu hoặc làm đổi fixture của ca khác.

### 3.2. Các quan sát cần thu thập

- `save_requests`: danh sách yêu cầu rời khỏi tầng điều phối. Kiểm tra cả số lượng, vé và payload.
- `mutation_count`: số lần tác động nghiệp vụ được áp dụng thành công trong mô hình kho, không phải số câu SQL hoặc số lần gọi hàm.
- `applied_ops`: ánh xạ từ `op_id` tới payload và biên nhận đã chốt. Trong hợp đồng bài, dữ liệu công việc và biên nhận phải được chốt cùng nhau.
- `operations`: sổ trạng thái thao tác độc lập với cửa sổ, có thể giữ `pending`, `unknown`, `applied` hoặc `not_applied`.
- `view_effects`: lệnh trình bày dự kiến, chẳng hạn thay nhãn, hiển thị thông báo hoặc đánh dấu bản nháp đã lưu. Đây là dữ liệu ghi nhận, không phải lời gọi widget.
- `ignored_messages`: dấu vết thông điệp không còn hiệu lực, chỉ cần định danh và lý do. Không cần chép nội dung bản nháp vào dấu vết.

Không gộp `save_requests` và `mutation_count`: có hai yêu cầu đến kho vẫn có thể chỉ có một tác động nghiệp vụ nếu phát lại được xử lý đúng. Ngược lại, bộ điều phối chỉ gửi một yêu cầu không chứng minh tầng lưu luôn tránh được ghi trùng.

### 3.3. Bảng sự kiện giả lập

| Sự kiện ký hiệu | Ý nghĩa trong đặc tả |
|---|---|
| `Submit(A)` | Người dùng yêu cầu lưu ảnh chụp A |
| `FailBeforeApply(A, reason)` | Kho xác nhận A chưa tác động; mọi thay đổi tạm đã được bỏ |
| `Apply(A, receipt)` | Mô hình kho chốt dữ liệu và biên nhận của A cùng lúc |
| `DeliverSuccess(ticket, receipt)` | Kết quả thành công được đưa tới bộ nhận trình bày |
| `DeliverFailure(ticket, reason)` | Kết quả chưa áp dụng được đưa tới bộ nhận trình bày |
| `MarkUnknown(A)` | Chưa có bằng chứng kết luận A đã ghi hay chưa |
| `CancelWait` | Kết thúc lượt quan tâm hiện tại, vô hiệu vé trình bày cũ |
| `CloseAccepted` | Kết thúc phiên cửa sổ, sau quyết định đóng đã được chấp nhận |
| `CloseRejected` | Người dùng hoặc chính sách từ chối đóng; phiên vẫn sống |
| `Reconcile(A, status)` | Kết quả đối soát có thẩm quyền được xử lý độc lập với thông báo cũ |

`Apply` và `DeliverSuccess` được tách riêng có chủ đích: dữ liệu có thể đã chốt trước khi thông báo đến. Với một ca thất bại chắc chắn chưa áp dụng, không được đặt `Apply(A)` trước rồi lại kỳ vọng cửa sổ chỉ cần nhận lỗi là dữ liệu tự biến mất.

## 4. Xác định các bất biến cần bảo vệ

Một **bất biến** là điều phải đúng ở mọi bước liên quan, không chỉ cuối ca.

### Bất biến dữ liệu

- **D1:** Lỗi đã xác nhận chưa áp dụng không để lại thay đổi một phần và không có biên nhận thành công cho thao tác đó.
- **D2:** Phát lại cùng `op_id` và cùng payload không tăng số tác động nghiệp vụ đã chốt.
- **D3:** Cùng `op_id` nhưng payload khác không được ghi đè ý định đã chốt.
- **D4:** Kết quả không rõ không được diễn giải thành “chắc chắn chưa lưu”.

### Bất biến điều phối

- **C1:** Khi vé A đang chờ, nhấp Lưu thêm không phát sinh yêu cầu mới từ cùng trình chỉnh sửa.
- **C2:** Sau thất bại chắc chắn chưa áp dụng, vé cũ hết hiệu lực; lần thử lại có `attempt_id` mới.
- **C3:** Trạng thái thao tác chưa rõ sống độc lập với cửa sổ; đóng cửa sổ không xóa bằng chứng cần cho đối soát.
- **C4:** Trong chính sách bài, cùng công việc đang có thao tác chưa rõ thì không tạo ý định ghi thay thế trước khi đối soát.

### Bất biến trình bày

- **V1:** Chỉ kết quả có vé hiện hành mới thay đổi phiên trình bày.
- **V2:** Hủy chờ hoặc đóng được chấp nhận làm vé cũ mất hiệu lực ngay trong bước chuyển trạng thái đó.
- **V3:** Thông điệp cũ không được xóa vé, tắt chỉ báo bận hoặc thay nhãn của một lần thử mới.
- **V4:** Sau lỗi chắc chắn chưa áp dụng, bản nháp và cờ chưa lưu vẫn còn nếu cửa sổ còn sống.
- **V5:** Sau `CloseAccepted`, không phát sinh lệnh trình bày mới nhắm tới phiên đã đóng.

“Bỏ qua thông điệp cũ” ở đây nghĩa là bỏ qua **tác động trình bày cũ**. Nó không có nghĩa xóa dữ liệu đã lưu, không ghi nhận biên nhận ở tầng điều phối, hoặc bỏ mọi công việc dọn dẹp của thao tác.

Sơ đồ sau tách đường chốt dữ liệu khỏi đường tiếp nhận kết quả. Các nút là bước trong hợp đồng giả định, không phải thành phần đang chạy:

```mermaid
flowchart TD
    A["Submit ảnh chụp bản nháp"] --> B["Ghi nhận thao tác và vé chờ"]
    B --> C["Kết quả lưu giả định"]
    C -->|Đã chốt| D["Kho có dữ liệu và biên nhận"]
    C -->|Chưa áp dụng| E["Kho giữ nguyên"]
    D --> F["Bộ điều phối nhận kết quả hợp lệ của thao tác"]
    E --> F
    B --> G["Hủy chờ hoặc chấp nhận đóng"]
    G --> H["Vô hiệu vé trình bày cũ"]
    F --> I{"Phiên còn sống và toàn bộ vé khớp?"}
    H --> I
    I -->|Có| J["Cập nhật trình bày đúng một lần"]
    I -->|Không| K["Ghi lý do bỏ qua trình bày cũ"]
```

Nhánh hủy hoặc đóng chỉ xuất hiện trong ca có sự kiện tương ứng. Nó không đi ngược tới kho để xóa dữ liệu đã chốt; hồ sơ thao tác vẫn có thể nhận biên nhận qua đường độc lập.

## 5. Nhóm ca lỗi lưu: kiểm tra hậu điều kiện, không chỉ ngoại lệ

### 5.1. Phân lớp lỗi theo điều đã biết

| Loại kết quả giả lập | Điều được phép kết luận | Hành vi mong đợi |
|---|---|---|
| Payload không hợp lệ | Chưa gửi yêu cầu lưu | Báo trường sai; giữ bản nháp; không tăng số yêu cầu |
| Kho từ chối trước khi áp dụng | Không có thay đổi đã chốt từ yêu cầu | Hiển thị lỗi phù hợp; có thể thử lại |
| Lỗi trong vùng giao dịch và đã xác nhận bỏ thay đổi | Không để lại một phần thay đổi | Khôi phục trạng thái có thể thao tác; giữ bản nháp |
| Đã chốt nhưng mất thông báo | Có thể đã lưu, phía chờ chưa biết | Chuyển trạng thái chưa rõ; đối soát theo `op_id` |
| Lỗi đọc lại danh sách sau khi đã chốt | Bản ghi đã lưu, khâu tải lại thất bại | Không báo “lưu thất bại” như thể chưa ghi; xử lý tải lại riêng |

Ví dụ `PermissionError`, `OSError` hay `sqlite3.OperationalError` chỉ cho biết loại ngoại lệ ở một ranh giới cụ thể. Riêng tên ngoại lệ không đủ để kết luận trạng thái cuối cùng của toàn bộ thao tác nếu chưa biết nó xảy ra trước hay sau điểm chốt.

Với SQLite thật, Python có cơ chế context manager cho giao dịch; nó không tự đóng kết nối và không có tác dụng giao dịch khi `autocommit=True`. Đặc tả adapter phải nêu cách kiểm soát giao dịch thay vì giả định mọi khối `with` đều bảo đảm cùng một hành vi. Bài này chỉ biểu diễn kết quả giao dịch bằng fixture. [Tài liệu Python về context manager của kết nối SQLite](https://docs.python.org/3/library/sqlite3.html#how-to-use-the-connection-context-manager)

### 5.2. Ca F1: thất bại chắc chắn trước khi áp dụng

**Given:** fixture gốc, tiêu đề hợp lệ, chưa có `task-17` và `op-41`.

**When:** `Submit(A)` → `FailBeforeApply(A, "storage_unavailable")` → `DeliverFailure(TICKET_A, "storage_unavailable")`.

**Then:**

- Có đúng một yêu cầu chứa `PAYLOAD_A`; `mutation_count = 0`.
- `tasks` vẫn chỉ có `task-01`; `applied_ops` chưa có `op-41`.
- Bản nháp vẫn là “Soạn báo cáo”, `dirty=True`, `pending_ticket=None`.
- Cửa sổ còn sống chuyển sang trạng thái lỗi có thể thử lại, không còn chỉ báo bận.
- Có một thông báo lỗi phù hợp; không có thông báo thành công và không đánh dấu bản nháp đã lưu.

Một kiểm tra chỉ nói “đã nhận ngoại lệ” bỏ sót khả năng ứng dụng đã xóa bản nháp hoặc đã thêm nhầm bản ghi trước khi báo lỗi.

### 5.3. Ca F2: cập nhật nhiều phần thất bại

Đổi fixture đầu: `task-01` có tiêu đề “Đọc tài liệu”, và thao tác muốn đổi tiêu đề đồng thời đánh dấu hoàn thành. Mô hình giả lập lỗi trước khi chốt toàn bộ thay đổi.

Kết quả đúng là cả tiêu đề và `done` vẫn giữ giá trị cũ; không tồn tại trạng thái nửa cũ nửa mới. Đồng thời, không có biên nhận thành công cho `op_id` đó. Việc mô hình cho kết quả như vậy chỉ kiểm tra hợp đồng mà tầng ứng dụng kỳ vọng; không thay thế bằng chứng rằng adapter lưu thực sự thực hiện đúng giao dịch.

### 5.4. Ca F3: chưa biết kết quả và thử lại có kiểm soát

Chuỗi tình huống độc lập:

```text
Submit(A)
Apply(A, receipt-41)
MarkUnknown(A)                 # chưa chuyển thông báo thành công đến cửa sổ
người dùng yêu cầu lưu lại
Reconcile(A, applied/receipt-41)
```

Tại bước yêu cầu lưu lại, không tạo `op_id` mới cho cùng ý định. Trong chính sách bài, ứng dụng yêu cầu đối soát trước; người dùng thấy “Chưa xác định kết quả lưu”, không thấy khẳng định “Chưa lưu”. Khi đối soát xác nhận đã áp dụng, số bản ghi chỉ tăng một và `mutation_count = 1`.

Để bài kiểm tra không tự lừa mình, ghi rõ có `Apply` trong mô hình kho nhưng không có `DeliverSuccess`. Nếu cả hai đều vắng mặt thì đó là một ca chưa áp dụng khác, không phải ca “đã ghi nhưng mất phản hồi”.

## 6. Nhóm ca thao tác trùng: hai hàng rào khác nhau

### 6.1. Hàng rào điều phối

Ca D1 dùng chuỗi `Submit(A)` → `Submit(A)` trước khi có kết quả. Kỳ vọng có một yêu cầu lưu, một vé chờ và không có tác động thành công sớm. Khi nhận thành công hợp lệ, chỉ có một thông báo thành công.

Chặn ở controller/presenter phải có hiệu lực ngay khi nhận lần gửi đầu, không đợi một lần vẽ lại nút. Trong đặc tả, kiểm tra sự kiện thứ hai ngay sau sự kiện thứ nhất; không chèn khoảng chờ. Hai đường vào như nút Lưu và phím tắt cũng phải cùng đi qua quy tắc điều phối này.

Không suy ra rằng “nút đã bị vô hiệu hóa” thì chắc chắn không có yêu cầu thứ hai. Đó là quan sát giao diện; điều cần kiểm tra ở đây là số yêu cầu thực sự rời ranh giới điều phối.

### 6.2. Hàng rào kho dữ liệu: tính lũy đẳng

**Tính lũy đẳng** trong hợp đồng này nghĩa là phát lại cùng ý định đã nhận diện không tạo tác động nghiệp vụ mới. Không đồng nghĩa “hàm chỉ được gọi một lần”.

Ca D2 ở ranh giới kho được mô tả độc lập, không đi qua hàng rào điều phối:

| Bước | Đầu vào | Trạng thái mô hình kho mong đợi |
|---|---|---|
| 1 | Áp dụng `op-41`, `PAYLOAD_A` | Thêm `task-17`, lưu biên nhận `receipt-41`, số tác động = 1 |
| 2 | Phát lại `op-41`, cùng payload | Trả cùng kết quả nghiệp vụ đã ghi nhận; số tác động vẫn = 1 |
| 3 | Phát lại thêm lần nữa | Không thêm bản ghi, không sinh biên nhận nghiệp vụ khác |

Dữ liệu công việc và dấu nhận diện thao tác phải được chốt như một đơn vị. Nếu hai phần có thể chốt riêng, có thể xuất hiện “đã có bản ghi nhưng chưa có dấu thao tác”, khiến lần phát lại không còn được nhận diện đúng.

Đây là hợp đồng cần kiểm chứng ở adapter về sau, không phải tính chất tự có của một `dict` Python hoặc chỉ của việc đặt tên trường là `op_id`. Fixture tuần tự cũng không chứng minh tính đúng khi có nhiều tác nhân đồng thời.

### 6.3. Hai ca không được bỏ sót

**D3, cùng khóa khác nội dung:** sau khi đã có `op-41` cho `PAYLOAD_A`, gửi lại `op-41` nhưng đổi tiêu đề. Kỳ vọng xung đột định danh thao tác, kho không đổi, biên nhận cũ không bị ghi đè. Muốn thay đổi nội dung phải là ý định mới theo quy tắc sản phẩm.

**D4, cùng tiêu đề nhưng là hai ý định riêng:** `op-41/task-17` và `op-42/task-18` đều có tiêu đề “Soạn báo cáo”. Theo hợp đồng bài, cả hai hợp lệ. Tổng số công việc từ 1 thành 3. Ca này ngăn một giải pháp sai: chống trùng bằng cách coi tiêu đề là khóa duy nhất dù sản phẩm không yêu cầu như vậy.

## 7. Nhóm ca thông điệp muộn: kiểm soát thứ tự bằng dữ liệu

### 7.1. Hủy chờ rồi nhận thành công

Chuỗi C1:

```text
Submit(A)                       # vé win-1/generation=7/attempt-1
CancelWait                      # generation tăng thành 8, bỏ vé trình bày cũ
Apply(A, receipt-41)            # mô hình kho có thể vẫn chốt
DeliverSuccess(TICKET_A, receipt-41)
```

Ngay sau `CancelWait`, bản nháp còn nguyên nhưng không được tự động gửi một thao tác mới cho cùng công việc khi kết quả A chưa rõ. Bộ điều phối còn giữ hồ sơ A để đối soát.

Khi thông điệp muộn đến:

- Không có lệnh trình bày thành công nhắm vào lượt 7.
- Không xóa bản nháp hoặc chuyển nó sang trạng thái đã lưu chỉ vì thông điệp cũ.
- `ignored_messages` có lý do vé không còn hiệu lực.
- Kho vẫn có `task-17`, vì chuỗi đã có `Apply(A)`.
- Bộ điều phối có thể tiếp nhận biên nhận hợp lệ của A ngoài vòng đời cửa sổ; nếu cần hiển thị kết quả đối soát, phải dùng luồng thông báo được thiết kế cho ngữ cảnh hiện tại, không gọi lại callback cũ.

Ca đối xứng C2 thay phần cuối bằng thất bại đã xác nhận chưa áp dụng và không có `Apply`. Kỳ vọng không bật hộp thoại lỗi của lượt đã hủy; kho vẫn như ban đầu. Không dùng chung kỳ vọng kho của C1 cho C2.

### 7.2. Đóng cửa sổ rồi nhận thành công hoặc lỗi

Chuỗi C3 là `Submit(A)` → `CloseAccepted` → kết quả muộn.

Chụp chiều dài danh sách `view_effects` ngay sau đóng. Sau khi chuyển thông điệp tới bộ nhận, danh sách không được có thêm hiệu ứng cho phiên `win-1`. Bản ghi theo dõi thao tác có thể còn tồn tại; điều đó không đồng nghĩa cửa sổ vẫn sống.

Dùng hai fixture kết quả riêng:

- Thành công: có `Apply(A)`; kho chứa bản ghi, không có thông báo vào phiên đã đóng.
- Thất bại chưa áp dụng: không có `Apply(A)`; kho không đổi, không có hộp thoại lỗi của phiên đã đóng.

Thêm một ca `CloseAccepted` lặp lại và một thông điệp lặp lại. Đóng lặp không sinh tác động đóng mới; thông điệp lặp không khôi phục phiên, không lặp thông báo và không tạo tác động ghi mới.

### 7.3. Đóng bị từ chối không phải đã đóng

Chuỗi C4 là `Submit(A)` → `CloseRejected` → `Apply(A)` → `DeliverSuccess(TICKET_A, receipt-41)`.

Nếu chưa có thay đổi ngữ cảnh nào khác, cửa sổ vẫn sống, vé vẫn hợp lệ và kết quả phải được hiển thị đúng một lần. Nếu kiểm thử vô hiệu vé ngay khi mới phát sinh ý định đóng, nó sẽ hợp thức hóa lỗi làm mất kết quả dù người dùng quyết định ở lại.

### 7.4. Mở lại cửa sổ không nhận kết quả của phiên cũ

Đầu tiên đóng `win-1`, sau đó mô tả một phiên mới `win-2` với một bản nháp khác. Chuyển kết quả mang `window_id="win-1"` vào bộ định tuyến kết quả.

Kỳ vọng phiên `win-2` không đổi, dù nó đang hiển thị cùng `task_id`. Kiểm tra chỉ có `task_id` hoặc chỉ có `op_id` không đủ bảo vệ vòng đời trình bày. Việc dữ liệu đã chốt có thể xuất hiện khi phiên mới tải lại danh sách là một đường đọc hợp lệ khác, không phải lý do cho callback cũ tự cập nhật phiên mới.

### 7.5. Lần thử cũ không được kết thúc lần thử mới

Dùng ca R1 sau khi đã xác nhận A chưa áp dụng:

```text
Submit(op-41, attempt-1)
FailBeforeApply(op-41)
DeliverFailure(attempt-1)          # xử lý hợp lệ; cho thử lại
Submit(op-41, attempt-2)          # cùng payload, vé mới
DeliverFailure(attempt-1)          # bản lặp đến muộn
Apply(op-41, receipt-41)
DeliverSuccess(attempt-2, receipt-41)
```

Ở bước thông điệp cũ lặp lại, vé hiện tại vẫn là `attempt-2`, chỉ báo bận của lần 2 không bị tắt và không có lỗi mới. Khi thành công lần 2 đến, kho có một tác động, bản nháp mới được đánh dấu đã lưu.

Nếu payload đã thay đổi sau lỗi, đó là ý định mới và phải dùng `op_id` mới. Đừng dùng quy tắc “giữ nguyên `op_id` khi thử lại” để cho phép cùng khóa mang nhiều nội dung.

## 8. Sản phẩm mẫu: đặc tả ca đóng rồi nhận kết quả muộn

### 8.1. Mẫu mô tả dữ liệu tĩnh

Ca C3 có thể được ghi thành một bản ghi như sau. Tên sự kiện là ký hiệu hợp đồng đã định nghĩa, không phải API ứng dụng thật:

```python
CASE_CLOSE_THEN_LATE_SUCCESS = {
    "id": "C3-success",
    "given": "bản sao độc lập của BASELINE",
    "events": (
        ("Submit", "op-41", "attempt-1", "PAYLOAD_A"),
        ("CloseAccepted", "win-1"),
        ("Apply", "op-41", "receipt-41"),
        ("DeliverSuccess", "TICKET_A", "receipt-41"),
    ),
    "expected": {
        "save_request_count": 1,
        "task_count": 2,
        "mutation_count": 1,
        "closed_session": "win-1",
        "new_effects_for_win_1_after_close": 0,
        "active_presentation_ticket": None,
        "operation_status": "applied",
    },
}
```

Ở đây, `operation_status="applied"` giả định bộ điều phối độc lập đã nhận biên nhận hợp lệ trong kịch bản, còn tầng trình bày bỏ qua vé hết hiệu lực. Nếu thiết kế khác chỉ ghi nhận trạng thái qua `Reconcile`, hãy thêm sự kiện đó và kỳ vọng `unknown` trước đối soát. Không được vừa bỏ qua hoàn toàn kết quả ở mọi tầng vừa kỳ vọng trạng thái tự chuyển thành `applied`.

**Đầu vào cụ thể:** dùng độc lập `BASELINE`, `PAYLOAD_A` và `TICKET_A` ở mục 2–3. Kho có một công việc `task-01`, bản nháp tạo mới `task-17` ở revision 3, chưa có thao tác `op-41`. Mục tiêu là kiểm chứng hợp đồng cho một ứng dụng quản lý công việc hư cấu do người học sở hữu, không thao tác ứng dụng thật.

**Sản phẩm đầu ra hoàn chỉnh:** bản ghi dữ liệu tĩnh phía trên đi cùng bảng diễn tiến dưới đây. `operations` chỉ biết đã áp dụng sau khi nhận biên nhận ở bước cuối; sự kiện `Apply` riêng lẻ chỉ đổi mô hình kho.

| Sau sự kiện | Số yêu cầu | Số công việc / số tác động | Hồ sơ `op-41` | Phiên `win-1` và hiệu ứng |
|---|---:|---|---|---|
| Trạng thái đầu | 0 | 1 / 0 | Chưa có | Còn sống, bản nháp chưa lưu, chưa có vé |
| `Submit(A)` | 1 | 1 / 0 | `pending` | Có `TICKET_A`, chuyển sang chờ; chưa có thành công |
| `CloseAccepted` | 1 | 1 / 0 | `pending` | Đã đóng, bỏ vé; chụp mốc số hiệu ứng của phiên |
| `Apply(A, receipt-41)` | 1 | 2 / 1 | Vẫn `pending` vì chưa nhận kết quả | Không thêm hiệu ứng cho phiên đã đóng |
| `DeliverSuccess(TICKET_A, receipt-41)` | 1 | 2 / 1 | `applied`, gắn `receipt-41` | Ghi lý do vé hết hiệu lực; số hiệu ứng sau mốc đóng tăng 0 |

Ba quyết định thiết kế giúp sản phẩm này kiểm tra lại được:

1. **Chụp mốc ngay khi đóng:** so sánh phần tăng của hiệu ứng sau đóng, không yêu cầu cả danh sách bằng rỗng vì trước đó có thể đã có hiệu ứng chờ lưu hợp lệ.
2. **Tách chốt dữ liệu và nhận biên nhận:** kho có hai công việc ở bước `Apply`, nhưng bộ điều phối chỉ kết luận `applied` khi đã tiếp nhận bằng chứng; không suy diễn trạng thái giữa các tầng.
3. **Vô hiệu vé, không xóa hồ sơ thao tác:** kết quả không được trình bày cho `win-1`, nhưng biên nhận vẫn giúp kết thúc việc theo dõi `op-41` và tránh tạo ý định thay thế không cần thiết.

**Nhánh ngoại lệ độc lập:** thay `Apply` bằng `FailBeforeApply(A, "storage_unavailable")` và thay kết quả cuối bằng `DeliverFailure(TICKET_A, "storage_unavailable")`. Kho còn một công việc, `mutation_count=0`, không có biên nhận thành công; bộ điều phối ghi `not_applied`, còn số hiệu ứng cho `win-1` sau đóng vẫn tăng 0. Không khẳng định bản nháp của phiên đã đóng được khôi phục. Đây là một fixture khác, không cộng dồn với nhánh thành công.

### 8.2. Từ hậu điều kiện sang phép kiểm tra

Khi hiện thực hóa bộ kiểm thử ở một công việc khác, từng hậu điều kiện phải có bằng chứng tương ứng:

| Hậu điều kiện | Bằng chứng nên đối chiếu |
|---|---|
| Không gửi trùng | Độ dài `save_requests` và toàn bộ vé/payload đã ghi nhận |
| Không áp dụng trùng | Bản đồ công việc, biên nhận theo thao tác và `mutation_count` |
| Không mất bản nháp | Toàn bộ trường bản nháp, revision và cờ `dirty` |
| Không cập nhật phiên cũ | Chênh lệch hiệu ứng trình bày theo phiên trước/sau thông điệp muộn |
| Không phá lần thử mới | Vé hiện tại và trạng thái bận ngay sau thông điệp cũ |
| Đối soát đúng | Trạng thái thao tác và số tác động trước/sau sự kiện đối soát |

`unittest.mock` hỗ trợ `side_effect` để mô tả kết quả hoặc ngoại lệ và `assert_called_once_with()` để kiểm tra đúng một lời gọi với đúng đối số. Chúng phù hợp để thể hiện một phần các bằng chứng này; một mock ghi nhận lời gọi không thay thế kiểm tra trạng thái dữ liệu. [Tài liệu Python về `unittest.mock`](https://docs.python.org/3/library/unittest.mock.html)

`unittest.TestCase` cung cấp các phép kiểm tra như so sánh bằng và kiểm tra ngoại lệ. Nên gắn tên ca với hành vi, chẳng hạn “lỗi cũ không xóa vé của lần thử mới”, thay vì chỉ đặt tên “kiểm tra callback”. [Tài liệu Python về `unittest`](https://docs.python.org/3/library/unittest.html)

### 8.3. Không dùng thời gian thực làm trọng tài

Trong bài này, “muộn” là **đến sau một sự kiện làm thay đổi hiệu lực**, không phải sau một số mili giây cụ thể. Chuỗi `CancelWait` rồi `DeliverSuccess` biểu đạt điều cần kiểm tra mà không cần `sleep`, đồng hồ thật hay một luồng thực thi khác.

Không cần mô phỏng mọi lịch thực thi có thể có. Trước hết chọn các thứ tự mang ý nghĩa khác nhau:

1. Kết quả tới khi vé còn hợp lệ.
2. Hủy trước kết quả và kết quả trước hủy.
3. Đóng được chấp nhận trước kết quả và đóng bị từ chối trước kết quả.
4. Thông điệp của lần thử cũ tới khi lần thử mới đang chờ.
5. Thông điệp bị lặp sau khi kết quả đầu tiên đã kết thúc vé.

Sau mỗi sự kiện, đối chiếu bất biến liên quan. Nếu chỉ xem trạng thái cuối, có thể bỏ sót việc một lỗi cũ đã tạm tắt trạng thái bận trước khi một thành công mới sửa lại nó.

## 9. Ma trận bao phủ tối thiểu

Mỗi hàng là một ca độc lập. “Hiệu ứng cũ” là hiệu ứng nhắm vào vé hoặc phiên không còn hiệu lực.

| Mã | Điểm phân biệt | Quan sát bắt buộc |
|---|---|---|
| H1 | Lưu hợp lệ bình thường | Một yêu cầu, một tác động, một thông báo thành công |
| F0 | Tiêu đề chỉ có khoảng trắng | Không gửi yêu cầu, kho không đổi, giữ dữ liệu để sửa |
| F1 | Từ chối trước áp dụng | Không bản ghi mới, giữ bản nháp, bỏ trạng thái bận |
| F2 | Lỗi trước khi chốt cập nhật nhiều phần | Không có dữ liệu một phần hoặc biên nhận thành công |
| F3 | Đã chốt nhưng chưa nhận kết quả | Không tạo ý định thay thế; đối soát thấy một tác động |
| F4 | Đã chốt nhưng tải lại thất bại | Không đảo kết luận “đã lưu” thành “chắc chắn chưa lưu” |
| D1 | Hai Submit khi đang chờ | Một yêu cầu rời controller/presenter |
| D2 | Phát lại cùng thao tác tại kho | Nhiều lần yêu cầu, một tác động nghiệp vụ |
| D3 | Cùng `op_id`, payload khác | Xung đột, dữ liệu và biên nhận cũ giữ nguyên |
| D4 | Hai ý định cùng tiêu đề | Hai bản ghi mới hợp lệ theo hợp đồng |
| C1 | Hủy chờ rồi thành công | Không hiệu ứng cũ; kho phản ánh việc đã chốt |
| C2 | Hủy chờ rồi thất bại | Không lỗi muộn trên phiên; kho không đổi |
| C3 | Đóng được chấp nhận rồi kết quả | Không hiệu ứng vào phiên đã đóng, cho cả thành công và lỗi |
| C4 | Đóng bị từ chối rồi thành công | Kết quả còn hợp lệ được tiếp nhận |
| C5 | Mở phiên mới rồi kết quả phiên cũ | Phiên mới không đổi |
| R1 | Thông điệp lần thử cũ khi đang thử lại | Không xóa vé hoặc trạng thái bận của lần mới |
| R2 | Thông điệp hoàn tất bị lặp | Không lặp thông báo hoặc tác động nghiệp vụ |
| R3 | Hủy/đóng lặp lại | Không hồi sinh vé, không lặp tác động kết thúc |

Mã ca là nhãn nội bộ trong bài, không phải kết quả đã chạy. Với lỗi lưu, có thể thêm các nhãn lý do giả định như `permission_denied`, `storage_full` hoặc `constraint_failed`; không tạo lỗi bằng cách đổi quyền thư mục hay làm đầy thiết bị thật.

## Lỗi thường gặp và cách sửa

### “Không có ngoại lệ nghĩa là đạt”

Ứng dụng có thể nuốt lỗi nhưng vẫn mất bản nháp, lưu trùng hoặc báo thành công sai. Cần kiểm tra trạng thái kho, điều phối và trình bày cùng nhau.

**Cách sửa:** thay kỳ vọng “không ném lỗi” bằng bộ hậu điều kiện F1: kho chỉ có `task-01`, số tác động bằng 0, bản nháp và `dirty=True` còn nguyên, một lỗi hợp lệ và không có thành công.

### “Hủy thì kho phải giống ban đầu”

Chỉ đúng nếu tầng lưu xác nhận hủy trước khi áp dụng. Với hủy chờ, kết quả hợp lệ có thể là kho đã đổi nhưng không còn tác động trình bày vào lượt cũ.

**Cách sửa:** tách hai fixture C1 và C2. Có `Apply` thì kỳ vọng hai công việc và một tác động; chưa áp dụng thì một công việc và không tác động. Cả hai đều không được trình bày thông điệp của lượt đã hủy.

### “Đã disconnect nên không cần ca thông điệp muộn”

Vòng đời kết nối và vòng đời ý định không đồng nhất. Đặc tả phải tự nêu khi nào một kết quả không còn hiệu lực, thay vì dựa hoàn toàn vào cách thư viện chuyển sự kiện.

**Cách sửa:** giữ ca dữ liệu `CloseAccepted` trước `DeliverSuccess`, đối chiếu toàn bộ vé và ghi chênh lệch hiệu ứng bằng 0 sau đóng; không dùng việc ngắt kết nối làm bằng chứng duy nhất.

### “Kho có một hàng là đủ chứng minh không lưu trùng”

Nếu hai lần lưu cùng cập nhật một hàng, số hàng không đổi nhưng tác động phụ hoặc số lần thay đổi nghiệp vụ vẫn có thể bị lặp. Bởi vậy phải kiểm tra biên nhận và số tác động theo hợp đồng, không chỉ đếm hàng.

**Cách sửa:** với ca D2 độc lập, ghi nhận nhiều lần phát lại `op-41` cùng payload, cùng `receipt-41` và `mutation_count=1`; đối chiếu cả nội dung công việc thay vì chỉ đếm số hàng.

### “Mọi thứ đều mock nên đã chứng minh ứng dụng đúng”

Mô hình bộ nhớ chứng minh được độ rõ của đặc tả và giúp kiểm tra logic điều phối khi hiện thực đúng mô hình đó. Nó không chứng minh adapter thật có giao dịch đúng, widget đã được dọn đúng vòng đời hay gói phát hành có đầy đủ phụ thuộc. Đó là những lớp kiểm chứng riêng ngoài phạm vi thực hành này.

**Cách sửa:** ghi kết quả ở đây là “đã đối chiếu đặc tả bằng fixture tĩnh”; liệt kê giao dịch adapter và vòng đời widget là bằng chứng còn thiếu, không ghi “ứng dụng đã đạt kiểm thử tích hợp”.

### “Lặp callback thì chỉ cần thoát ở cuối hàm”

Nếu trước lúc thoát đã xóa `pending_ticket` hoặc tắt chỉ báo bận, thông điệp cũ đã làm hỏng lần thử mới. Điều kiện hiệu lực phải được xét trước tác động trình bày hoặc thay đổi vé hiện hành.

**Cách sửa:** ở ca R1, thêm hàng quan sát ngay sau lỗi cũ: vé vẫn là `attempt-2`, chỉ báo bận còn bật, không thêm lỗi mới. Không chờ đến trạng thái cuối mới kết luận.

## Bài thực hành

Chỉ lập bảng và đối chiếu fixture; không thực thi mã. Mỗi bài bắt đầu từ một bản sao độc lập của `BASELINE`, trừ các thay đổi được nêu rõ; không nối trạng thái giữa các bài. Các bài đi từ luồng cơ bản tới lỗi, vòng đời và thiết kế phân biệt định danh.

### Đề bài

**Bài 1: luồng lưu cơ bản.** Với `PAYLOAD_A` và `TICKET_A`, lập bảng sau `Submit(A)` → `Apply(A, receipt-41)` → `DeliverSuccess(TICKET_A, receipt-41)` khi cửa sổ luôn sống và không hủy chờ. Đầu ra gồm số yêu cầu, số công việc, số tác động, vé chờ, cờ `dirty` và số thông báo thành công ở mỗi bước. Chỉ rõ bước sớm nhất được đánh dấu bản nháp đã lưu.

**Bài 2: thử lại sau lỗi chắc chắn chưa áp dụng.** Từ fixture gốc, gửi `op-41/attempt-1`, nhận lỗi hợp lệ chưa áp dụng, rồi thử lại cùng payload bằng `attempt-2`. Một bản lặp lỗi của lần 1 đến trước thành công của lần 2. Lập bảng theo từng bước với các cột: vé hiện tại, trạng thái bản nháp, số yêu cầu, số tác động và hiệu ứng trình bày mới.

**Bài 3: đóng sau khi kho đã chốt.** Thứ tự là `Submit(A)` → `Apply(A)` → `CloseAccepted` → `DeliverSuccess(TICKET_A)`. Dùng biên nhận `receipt-41` và quy tắc bộ điều phối độc lập nhận kết quả như sản phẩm mẫu. Nêu kết quả mong đợi cho kho, hồ sơ thao tác và phiên cửa sổ. Giải thích tại sao không được kỳ vọng số công việc trở về 1.

**Bài 4: chống trùng quá mức.** Hai ý định riêng `op-41/task-17` và `op-42/task-18` lần lượt được áp dụng, đều tên “Soạn báo cáo”, với các biên nhận `receipt-41` và `receipt-42`. Thiết kế một ca bác bỏ giải pháp dùng tiêu đề làm khóa chống trùng, rồi một ca độc lập kiểm tra phát lại đúng `op-41` cùng payload không tạo tác động mới. Mỗi ca phải nêu trạng thái đầu, chuỗi sự kiện, số công việc và số tác động cuối.

**Bài 5: thông điệp đúng công việc nhưng sai phiên.** Phiên `win-1` đóng, `win-2` mở cùng `task_id="task-17"`. Phiên mới có bản nháp “Soạn bản tóm tắt”, revision 1, generation 1, `dirty=True`, `pending_ticket=None` và chưa có thông báo. Một kết quả mang đủ `op_id` và `task_id` đúng nhưng `window_id="win-1"` đến. Nêu ít nhất ba điều không được thay đổi trong phiên `win-2` và định danh cần dùng để phân biệt hai phiên.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1.** Bảng đầu ra dưới đây tách việc kho đã chốt khỏi việc cửa sổ nhận bằng chứng, nên không đánh dấu đã lưu ngay ở `Apply`.

| Sau sự kiện | Số yêu cầu | Số công việc | Số tác động | Vé chờ | `dirty` | Số thông báo thành công |
|---|---:|---:|---:|---|---|---:|
| `Submit(A)` | 1 | 1 | 0 | `TICKET_A` | `True` | 0 |
| `Apply(A, receipt-41)` | 1 | 2 | 1 | `TICKET_A` | `True` | 0 |
| `DeliverSuccess(TICKET_A, receipt-41)` | 1 | 2 | 1 | `None` | `False` | 1 |

**Bài 2.** Sau hai lần gửi, số yêu cầu bằng 2, không phải 1. Ở bước lỗi cũ lặp lại, vé vẫn trỏ đến `attempt-2`, trạng thái bận vẫn còn, không có thông báo lỗi mới. Cuối chuỗi có một tác động nghiệp vụ và một thông báo thành công hợp lệ. Bản nháp chỉ chuyển `dirty=False` khi thành công lần 2 được chấp nhận.

| Sau sự kiện | Vé hiện tại | Bản nháp | Số yêu cầu / số tác động | Hiệu ứng trình bày mới |
|---|---|---|---|---|
| Gửi lần 1 | `attempt-1` | Giữ nguyên, `dirty=True` | 1 / 0 | Chuyển sang bận |
| Xác nhận chưa áp dụng | `attempt-1` | Giữ nguyên, `dirty=True` | 1 / 0 | Chưa có, đợi kết quả được chuyển đến |
| Nhận lỗi lần 1 | `None` | Giữ nguyên, `dirty=True` | 1 / 0 | Một lỗi, bỏ bận |
| Gửi lần 2 | `attempt-2` | Giữ nguyên, `dirty=True` | 2 / 0 | Chuyển sang bận |
| Nhận bản lặp lỗi lần 1 | `attempt-2` | Giữ nguyên, `dirty=True` | 2 / 0 | Không có; vé sai lần thử |
| Kho áp dụng lần 2 | `attempt-2` | Giữ nguyên, `dirty=True` | 2 / 1 | Chưa có thành công |
| Nhận thành công lần 2 | `None` | Cùng nội dung, `dirty=False` | 2 / 1 | Một thành công, bỏ bận |

Giữ `op_id` vì payload không đổi và lần đầu được xác nhận chưa áp dụng; đổi `attempt_id` để bản lặp không kết thúc lượt mới.

**Bài 3.** Kho có hai công việc và một biên nhận cho A. Hồ sơ thao tác biết `applied` sau khi nhận biên nhận hợp lệ; phiên đã đóng không nhận hiệu ứng mới. Đóng không phải giao dịch đảo ngược việc đã chốt, nên số công việc không thể trở về 1 chỉ vì sự kiện đóng.

**Bài 4.** Ca thứ nhất bắt đầu từ `BASELINE`, lần lượt áp dụng `op-41/task-17` rồi `op-42/task-18`: hai ý định riêng tạo tổng cộng ba công việc, tính cả `task-01`, và hai tác động. Ca thứ hai dùng bản sao độc lập của trạng thái đã chốt hai thao tác đó làm đầu vào tường minh; phát lại `op-41` hai lần với cùng `PAYLOAD_A`. Phát lại giữ tổng ba công việc và hai tác động, trả biên nhận `receipt-41` đã có. Cùng tên không đồng nghĩa cùng ý định; cùng khóa và cùng payload mới là phát lại trong hợp đồng này.

**Bài 5.** Nội dung bản nháp “Soạn bản tóm tắt”, revision 1, vé `None`, cờ `dirty=True` và thông báo/trạng thái bận của `win-2` đều phải giữ nguyên. Phải đối chiếu `window_id` cùng các trường vé khác; chỉ `task_id` hay `op_id` không chứng minh đúng phiên. Nếu phiên mới tải lại dữ liệu đã chốt theo một yêu cầu đọc hợp lệ của chính nó, đó là ca khác cần được đặc tả riêng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai yêu cầu lưu không nhất thiết tương ứng với hai tác động nghiệp vụ?
2. `op_id` và `attempt_id` khác nhau thế nào khi thử lại cùng payload?
3. Vì sao phải phân biệt “chưa áp dụng” với “chưa xác định kết quả” khi thông báo lưu bị mất?
4. Nếu `CloseRejected` xảy ra trước một kết quả có vé khớp, có được bỏ kết quả chỉ vì từng có ý định đóng không?
5. Vì sao cần quan sát ngay sau thông điệp cũ thay vì chỉ đọc trạng thái cuối cùng?
6. Fixture tuần tự bằng dữ liệu tĩnh chưa chứng minh được những tính chất nào của adapter và giao diện thật?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Kho có thể nhận nhiều lần phát lại cùng `op_id` và payload, nhưng trả lại biên nhận đã chốt mà không tác động lần nữa. Bởi vậy số yêu cầu và `mutation_count` đo hai việc khác nhau.
2. `op_id` nhận diện ý định với payload bất biến, còn `attempt_id` nhận diện một lần gửi. Giữ khóa ý định và đổi mã lần gửi giúp tránh tác động trùng đồng thời loại được thông điệp của lần thử cũ.
3. “Chưa áp dụng” cho phép thử lại theo hợp đồng, còn “chưa xác định” có thể là đã chốt nhưng mất phản hồi. Tạo ý định thay thế ngay trong trường hợp sau có thể lưu trùng; cần giữ định danh và đối soát.
4. Không. Đóng bị từ chối không kết thúc phiên hoặc tự vô hiệu vé; nếu mọi điều kiện còn khớp thì bỏ kết quả sẽ làm mất thông báo hợp lệ của cửa sổ vẫn sống.
5. Một lỗi cũ có thể tạm xóa vé hoặc tắt bận, rồi kết quả mới làm trạng thái cuối trông đúng. Quan sát trung gian phát hiện vi phạm bất biến mà ảnh chụp cuối không cho thấy.
6. Chưa chứng minh giao dịch thật nguyên tử, dữ liệu bền khi có sự cố, tính đúng với nhiều tác nhân đồng thời hoặc việc dọn widget đúng vòng đời. Fixture chỉ xác định hợp đồng mong đợi; không phải kết quả chạy các lớp kiểm chứng đó.

</details>

## Checklist nghiệm thu

- [ ] Mỗi ca có fixture đầu vào độc lập hoặc nêu rõ trạng thái đã chốt được dùng làm đầu vào.
- [ ] Mỗi chuỗi ghi riêng trạng thái kho, hồ sơ thao tác và phiên trình bày sau từng sự kiện quan trọng.
- [ ] Lỗi chưa áp dụng giữ nguyên mọi trường dữ liệu đã chốt, không có biên nhận thành công và giữ bản nháp khi phiên còn sống.
- [ ] Ca kết quả chưa rõ không tạo `op_id` thay thế trước đối soát và không báo chắc chắn chưa lưu.
- [ ] Ca nhấp trùng ở điều phối có đúng một yêu cầu rời ranh giới, kể cả khi hai `Submit` kề nhau.
- [ ] Ca phát lại tại kho kiểm tra cùng payload, cùng biên nhận, số tác động không tăng; cùng khóa khác payload phải bị từ chối.
- [ ] Ca hai ý định riêng cùng tiêu đề vẫn cho phép hai công việc mới theo hợp đồng.
- [ ] Cả hủy chờ và đóng được chấp nhận đều có nhánh thành công muộn và lỗi muộn với kỳ vọng kho riêng biệt.
- [ ] Sau đóng không thêm hiệu ứng cho phiên cũ; đóng bị từ chối vẫn cho kết quả có vé khớp được trình bày.
- [ ] Thông điệp của phiên cũ hoặc lần thử cũ không đổi vé, bản nháp, chỉ báo bận hay thông báo của ngữ cảnh mới.
- [ ] Thông điệp hoàn tất lặp và sự kiện đóng lặp không tạo thêm tác động nghiệp vụ hoặc thông báo.
- [ ] Toàn bộ sản phẩm là bảng và fixture tổng hợp tĩnh; không chạy ứng dụng, giao diện, luồng, bộ kiểm thử hoặc tạo lỗi thiết bị thật.

## Kết luận

Một thiết kế kiểm thử tốt không cố tạo sự cố bằng cách làm hỏng môi trường thật. Nó xác định ranh giới, cho biết điều gì đã được chốt, điều gì còn chưa biết, và ai còn quyền nhận kết quả. Với lỗi lưu, bảo vệ dữ liệu và bản nháp. Với thao tác trùng, kiểm tra riêng số lần gửi và số tác động nghiệp vụ. Với hủy hoặc đóng cửa sổ, vô hiệu hóa đúng lượt trình bày mà không bịa ra việc hoàn tác lưu. Các fixture tĩnh và thứ tự sự kiện rõ ràng giúp ba nhóm yêu cầu này trở thành những hậu điều kiện có thể kiểm chứng, trước khi viết hoặc chạy bất kỳ kiểm thử tích hợp nào.

## Tài liệu tham khảo

- [Python: `unittest.mock`](https://docs.python.org/3/library/unittest.mock.html): tra cứu `side_effect`, dữ liệu ghi nhận lời gọi và `assert_called_once_with()` để phân biệt quan sát lời gọi với hậu điều kiện dữ liệu khi hiện thực ở công việc khác.
- [Python: `unittest`](https://docs.python.org/3/library/unittest.html): tra cứu phép so sánh trạng thái và kiểm tra ngoại lệ; dùng để liên hệ mỗi hậu điều kiện của đặc tả với bằng chứng tương ứng, không phải yêu cầu chạy kiểm thử trong bài này.
- [Python: context manager của kết nối `sqlite3`](https://docs.python.org/3/library/sqlite3.html#how-to-use-the-connection-context-manager): tra cứu phạm vi commit, rollback, đóng kết nối và chế độ autocommit khi phân định trách nhiệm của adapter lưu.
- [Qt 6: `QObject::disconnect()`](https://doc.qt.io/qt-6/qobject.html#disconnect): tra cứu lưu ý về thông điệp đã xếp hàng sau ngắt kết nối, làm cơ sở phân biệt việc ngắt kết nối với hiệu lực của vé trình bày.
