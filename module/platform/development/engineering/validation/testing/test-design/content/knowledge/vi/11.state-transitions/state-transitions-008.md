# Khởi tạo, đặt lại và kết thúc chuỗi trạng thái

Một đối tượng hoặc quy trình thường có vòng đời gồm nhiều giai đoạn: chưa sẵn sàng, đã khởi tạo, đang xử lý, hoàn tất, thất bại hoặc bị hủy. Kiểm thử chuyển trạng thái cần xác minh hệ thống đi qua các giai đoạn đó đúng quy tắc, phản ứng phù hợp với sự kiện và giữ dữ liệu nhất quán.

Ba thời điểm đặc biệt cần được mô hình hóa rõ là **khởi tạo**, **đặt lại** và **kết thúc**. Khởi tạo tạo trạng thái sẵn sàng ban đầu; đặt lại đưa một chu trình đã kết thúc về trạng thái có thể bắt đầu chu trình mới; kết thúc đóng vòng đời của đối tượng hoặc phiên làm việc. Nếu nhóm nhầm lẫn ba thao tác này, hệ thống có thể giữ dữ liệu cũ, cho phép thao tác sau khi đã đóng, bỏ sót tài nguyên cần giải phóng hoặc không thể bắt đầu lại một cách an toàn.

Trong thiết kế kiểm thử, cần phân biệt trạng thái cuối của một lần chạy với trạng thái kết thúc vĩnh viễn của đối tượng. Một công việc có thể `COMPLETED` nhưng phiên xử lý vẫn có thể được đặt lại để chạy lần tiếp theo. Khi phiên đã `TERMINATED`, các sự kiện mới phải bị từ chối hoặc xử lý theo hợp đồng kết thúc; không được tự ý khởi động lại cùng đối tượng.

Sau bài học, người học có thể:

- Xác định trạng thái khởi tạo, trạng thái sẵn sàng, trạng thái đang hoạt động và trạng thái kết thúc.
- Phân biệt hoàn tất một chu trình với kết thúc toàn bộ vòng đời.
- Mô hình hóa sự kiện initialize, reset, restart, cancel và terminate cùng điều kiện áp dụng.
- Thiết kế test cho khởi tạo lặp, đặt lại từ các trạng thái khác nhau và sự kiện đến sau khi kết thúc.
- Kiểm tra dữ liệu, định danh chu trình, lịch sử và tài nguyên sau mỗi chuyển tiếp.
- Chọn tiêu chí bao phủ trạng thái, chuyển tiếp, chuỗi chuyển tiếp và chuyển tiếp không hợp lệ.

## 1. Trạng thái và chuỗi trạng thái

Một **trạng thái** mô tả điều kiện hiện tại của đối tượng tại một thời điểm. **Sự kiện** là điều xảy ra và có thể kích hoạt chuyển trạng thái. **Điều kiện bảo vệ** (guard) xác định khi nào chuyển tiếp được phép. **Hành động** (action) là công việc hệ thống thực hiện khi chuyển tiếp được chấp nhận.

Ví dụ với một phiên xử lý công việc:

- `UNINITIALIZED`: đối tượng chưa được khởi tạo.
- `READY`: đã khởi tạo và có thể bắt đầu một lần chạy.
- `RUNNING`: một lần chạy đang được xử lý.
- `COMPLETED`: lần chạy kết thúc thành công.
- `FAILED`: lần chạy kết thúc do lỗi.
- `CANCELLED`: lần chạy được hủy.
- `TERMINATED`: vòng đời của đối tượng đã kết thúc.

Các trạng thái `COMPLETED`, `FAILED` và `CANCELLED` là trạng thái kết thúc của một lần chạy. Đối tượng vẫn có thể tiếp tục vòng đời nếu quy tắc cho phép đặt lại. `TERMINATED` là trạng thái kết thúc của toàn bộ đối tượng trong mô hình này.

### 1.1. Thành phần của một chuyển tiếp

Một chuyển tiếp nên được mô tả bằng cấu trúc:

```text
Trạng thái hiện tại + Sự kiện + Điều kiện bảo vệ
    -> Trạng thái kế tiếp + Hành động + Kết quả quan sát
```

Ví dụ:

```text
READY + start + cấu hình hợp lệ
    -> RUNNING + tạo runId và bắt đầu xử lý
```

Khi thiết kế test, phải biết rõ:

- Trạng thái ban đầu được thiết lập bằng cách nào.
- Sự kiện nào được gửi và có dữ liệu gì.
- Điều kiện bảo vệ nào đúng hoặc sai.
- Trạng thái cuối cần đạt tới.
- Dữ liệu, tài nguyên và tác động phụ nào thay đổi.
- Hành vi nào xảy ra nếu sự kiện không được phép.

### 1.2. Trạng thái ban đầu và trạng thái sẵn sàng

Trạng thái ban đầu là điểm bắt đầu của mô hình vòng đời. Nó không nhất thiết đồng nghĩa với việc đối tượng đã sẵn sàng nhận công việc.

Trong ví dụ này, `UNINITIALIZED` là trạng thái ban đầu. Sau khi cấu hình và phụ thuộc được kiểm tra thành công, sự kiện `initialize` đưa đối tượng sang `READY`. Khi ở `READY`, hệ thống có thể nhận sự kiện `start`.

Phân biệt hai trạng thái giúp phát hiện lỗi như:

- Cho phép bắt đầu công việc trước khi tải cấu hình.
- Đánh dấu sẵn sàng dù kết nối bắt buộc chưa được thiết lập.
- Khởi tạo thành công một phần nhưng vẫn cho phép sử dụng.
- Khởi tạo lặp làm ghi đè cấu hình hoặc tạo tài nguyên trùng.

### 1.3. Trạng thái cuối của chu trình và trạng thái cuối của đối tượng

Một lần chạy thường kết thúc ở `COMPLETED`, `FAILED` hoặc `CANCELLED`. Đây là điểm kết thúc của chu trình hiện tại, nhưng đối tượng có thể được đặt lại để bắt đầu chu trình khác.

`TERMINATED` đóng toàn bộ vòng đời. Đối tượng không còn nhận công việc mới; các tài nguyên cần giải phóng đã được xử lý theo hợp đồng. Nếu cần chạy lại sau khi đã kết thúc, hệ thống phải tạo một đối tượng hoặc phiên mới.

## 2. Phân biệt initialize, reset, restart và terminate

Các tên thao tác đôi khi được dùng thay thế nhau trong hội thoại, nhưng chúng có ý nghĩa kiểm thử khác nhau. Đặc tả cần nói rõ từng thao tác làm thay đổi trạng thái và dữ liệu nào.

| Thao tác | Mục đích | Trạng thái thường gặp trước | Kết quả điển hình |
|---|---|---|---|
| `initialize` | Tạo cấu hình và tài nguyên ban đầu để đối tượng sẵn sàng | `UNINITIALIZED` | `READY` |
| `start` | Bắt đầu một chu trình xử lý | `READY` | `RUNNING` |
| `reset` | Xóa dữ liệu của chu trình đã kết thúc và chuẩn bị chu trình mới | `COMPLETED`, `FAILED`, `CANCELLED` | `READY` |
| `restart` | Đặt lại rồi bắt đầu lại theo một thao tác hoặc quy trình kết hợp | Thường từ trạng thái kết thúc của chu trình | `RUNNING` sau khi reset thành công |
| `cancel` | Dừng chu trình đang chạy theo chính sách hủy | `RUNNING` | `CANCELLED` |
| `terminate` | Đóng vòng đời đối tượng, giải phóng tài nguyên | `UNINITIALIZED`, `READY` hoặc trạng thái kết thúc của chu trình | `TERMINATED` |

`restart` có thể chỉ là cách gọi rút gọn cho chuỗi `reset` rồi `start`; nếu sản phẩm cung cấp một lệnh restart nguyên tử, cần kiểm tra cả trường hợp reset thành công nhưng start thất bại. Không mặc định restart giống initialize: initialize tạo đối tượng sẵn sàng lần đầu, còn restart tái sử dụng một đối tượng đã trải qua ít nhất một chu trình.

### 2.1. Quy tắc minh họa cho vòng đời

Để có một mô hình nhất quán xuyên suốt bài học, giả sử hệ thống quản lý một phiên xử lý công việc với các quy tắc:

1. Đối tượng mới bắt đầu ở `UNINITIALIZED`.
2. `initialize` chỉ thành công khi cấu hình hợp lệ và các phụ thuộc bắt buộc sẵn sàng; thành công chuyển sang `READY`.
3. Nếu khởi tạo thất bại, đối tượng vẫn ở `UNINITIALIZED`, không giữ tài nguyên hoặc dữ liệu khởi tạo một phần. Có thể thử lại sau khi sửa điều kiện.
4. `start` chỉ được chấp nhận từ `READY`; khi bắt đầu, hệ thống tạo định danh lần chạy (`runId`) mới và chuyển sang `RUNNING`.
5. Lần chạy đang hoạt động kết thúc bằng đúng một trong ba kết quả: `COMPLETED`, `FAILED` hoặc `CANCELLED`.
6. `reset` chỉ được chấp nhận từ `COMPLETED`, `FAILED` hoặc `CANCELLED`; nó xóa dữ liệu tạm của lần chạy hiện tại, giữ cấu hình dùng chung và đưa đối tượng về `READY`.
7. `reset` không được chấp nhận khi đang `RUNNING`, vì thao tác đó có thể làm mất công việc chưa kết thúc. Muốn dừng trước, phải hủy lần chạy rồi mới reset.
8. `terminate` được chấp nhận từ `UNINITIALIZED`, `READY`, `COMPLETED`, `FAILED` hoặc `CANCELLED`. Không được terminate trực tiếp khi `RUNNING`; cần hoàn tất hoặc hủy trước.
9. Sau khi `TERMINATED`, mọi sự kiện vòng đời khác đều bị từ chối và không làm thay đổi dữ liệu.
10. Muốn chạy một vòng đời mới sau `TERMINATED`, hệ thống phải tạo đối tượng mới.

Đây là mô hình minh họa. Trong sản phẩm thực tế, có thể cho phép reset từ `READY`, terminate trực tiếp khi `RUNNING`, hoặc cho phép khởi tạo lại sau terminate. Các hành vi đó cần được xác nhận và mô hình hóa rõ thay vì suy đoán.

## 3. Mô hình trạng thái cho khởi tạo, đặt lại và kết thúc

### 3.1. Bảng định nghĩa trạng thái

| Trạng thái | Ý nghĩa | Dữ liệu/tài nguyên đặc trưng | Sự kiện hợp lệ chính |
|---|---|---|---|
| `UNINITIALIZED` | Chưa khởi tạo | Chưa có cấu hình runtime hoặc tài nguyên phiên | `initialize`, `terminate` |
| `READY` | Đã khởi tạo, chưa có lần chạy đang hoạt động | Cấu hình dùng chung sẵn sàng; không có run đang chạy | `start`, `terminate` |
| `RUNNING` | Một lần chạy đang hoạt động | Có `runId`, tiến độ và dữ liệu tạm | `complete`, `fail`, `cancel` |
| `COMPLETED` | Lần chạy kết thúc thành công | Kết quả cuối và lịch sử lần chạy được ghi nhận | `reset`, `terminate` |
| `FAILED` | Lần chạy kết thúc do lỗi | Thông tin lỗi và lịch sử lần chạy được giữ theo chính sách | `reset`, `terminate` |
| `CANCELLED` | Lần chạy kết thúc do hủy | Lý do hủy và lịch sử lần chạy được giữ theo chính sách | `reset`, `terminate` |
| `TERMINATED` | Vòng đời đối tượng đã đóng | Tài nguyên runtime đã giải phóng; không còn lần chạy hoạt động | Không có sự kiện vòng đời hợp lệ |

### 3.2. Sơ đồ chuyển trạng thái

```mermaid
stateDiagram-v2
    [*] --> UNINITIALIZED
    UNINITIALIZED --> READY: initialize thành công
    UNINITIALIZED --> UNINITIALIZED: initialize thất bại / giữ trạng thái sạch
    READY --> RUNNING: start
    RUNNING --> COMPLETED: complete
    RUNNING --> FAILED: fail
    RUNNING --> CANCELLED: cancel
    COMPLETED --> READY: reset
    FAILED --> READY: reset
    CANCELLED --> READY: reset
    UNINITIALIZED --> TERMINATED: terminate
    READY --> TERMINATED: terminate
    COMPLETED --> TERMINATED: terminate
    FAILED --> TERMINATED: terminate
    CANCELLED --> TERMINATED: terminate
    TERMINATED --> [*]
```

Sơ đồ thể hiện `TERMINATED` là trạng thái cuối của một đối tượng. Các trạng thái kết quả của lần chạy vẫn có đường quay về `READY` qua `reset`. Lỗi khởi tạo được mô tả như một lần thử không làm thay đổi trạng thái `UNINITIALIZED`; nếu sản phẩm cần lưu trạng thái lỗi khởi tạo riêng, hãy bổ sung `INIT_FAILED` và xác định các chuyển tiếp retry/terminate tương ứng.

### 3.3. Sơ đồ một chuỗi có đặt lại và kết thúc

```mermaid
flowchart LR
    A[UNINITIALIZED] -->|initialize| B[READY]
    B -->|start| C[RUNNING]
    C -->|complete / fail / cancel| D[Trạng thái kết thúc lần chạy]
    D -->|reset| B
    D -->|terminate| E[TERMINATED]
    B -->|terminate| E
```

Một chuỗi hợp lệ có thể là:

```text
UNINITIALIZED
  -> READY
  -> RUNNING
  -> COMPLETED
  -> READY       (reset)
  -> RUNNING     (lần chạy mới)
  -> FAILED
  -> READY       (reset)
  -> TERMINATED  (terminate)
```

Chuỗi này giúp kiểm tra không chỉ từng chuyển tiếp riêng lẻ mà cả khả năng tái sử dụng đối tượng qua nhiều lần chạy.

## 4. Xác định hành vi khởi tạo

Khởi tạo thường bao gồm xác thực cấu hình, nạp dữ liệu, tạo tài nguyên, đăng ký sự kiện và kết nối phụ thuộc. Một thao tác initialize có thể thất bại giữa chừng; vì vậy test cần kiểm tra trạng thái và tài nguyên sau cả thành công lẫn thất bại.

### 4.1. Khởi tạo thành công

Khi cấu hình hợp lệ và các phụ thuộc bắt buộc sẵn sàng:

- Trạng thái chuyển từ `UNINITIALIZED` sang `READY`.
- Cấu hình được nạp đúng.
- Tài nguyên bắt buộc được tạo đúng một lần.
- Các thông tin runtime cần thiết có thể được quan sát.
- Đối tượng có thể nhận `start`.

### 4.2. Khởi tạo thất bại

Khi cấu hình sai hoặc phụ thuộc không sẵn sàng:

- Không được đánh dấu đối tượng là `READY`.
- Không để lại tài nguyên hoặc đăng ký sự kiện một phần ngoài chính sách.
- Trả lỗi có thể xác định nguyên nhân theo hợp đồng.
- Cho phép thử lại nếu lỗi có thể khắc phục và chính sách cho phép.
- Không làm hỏng dữ liệu hoặc đối tượng khác.

Test khởi tạo thất bại nên quan sát cả trạng thái, tài nguyên và khả năng retry. Chỉ kiểm tra thông báo lỗi là chưa đủ: đối tượng có thể trả lỗi nhưng vẫn giữ socket, thread hoặc bản ghi tạm.

### 4.3. Khởi tạo lặp

Trong mô hình này, `initialize` chỉ hợp lệ ở `UNINITIALIZED`. Gọi initialize lần nữa ở `READY` là chuyển tiếp không hợp lệ. Hệ thống phải trả lỗi theo hợp đồng và giữ nguyên cấu hình, tài nguyên và trạng thái hiện có.

Nếu sản phẩm muốn initialize có tính idempotent, nghĩa là gọi lại không tạo thêm tài nguyên và trả về trạng thái đã sẵn sàng, cần mô tả đó như một quy tắc riêng. Không nên tự giả định lệnh initialize lặp luôn được phép.

## 5. Xác định hành vi đặt lại

Đặt lại không chỉ là gán trạng thái về `READY`. Nó phải xác định dữ liệu nào được xóa, dữ liệu nào được giữ, định danh lần chạy thay đổi ra sao và sự kiện cũ được xử lý thế nào.

### 5.1. Dữ liệu được xóa và dữ liệu được giữ

Trong mô hình minh họa:

| Nhóm dữ liệu | Hành vi khi reset | Lý do |
|---|---|---|
| Tiến độ lần chạy hiện tại | Xóa | Không mang tiến độ cũ sang lần chạy mới |
| Kết quả lần chạy hiện tại | Gỡ khỏi ngữ cảnh hiện hành; lưu lịch sử theo chính sách | Không hiển thị kết quả cũ như kết quả mới |
| Lỗi của lần chạy trước | Xóa khỏi trạng thái hiện hành; giữ trong lịch sử nếu cần | Không để lỗi cũ ảnh hưởng lần chạy mới |
| Cờ hủy hoặc hoàn tất | Đặt về trạng thái chưa xảy ra | Chuẩn bị chu trình mới |
| Cấu hình dùng chung | Giữ nguyên | Không yêu cầu khởi tạo toàn bộ đối tượng lại |
| Nhật ký kiểm toán | Giữ theo chính sách lưu trữ | Bảo toàn khả năng truy vết |
| `runId` cũ | Không còn là lần chạy hiện hành | Ngăn sự kiện cũ cập nhật lần chạy mới |
| Định danh lần chạy mới | Tạo khi lần chạy tiếp theo bắt đầu | Phân biệt các chu trình |

Nếu reset xóa toàn bộ lịch sử hoặc thay đổi cấu hình, đó là hành vi khác cần được xác định rõ. Không được dùng từ “reset” mà không nêu phạm vi dữ liệu bị ảnh hưởng.

### 5.2. Reset chỉ sau khi chu trình kết thúc

Theo mô hình minh họa, reset chỉ hợp lệ từ `COMPLETED`, `FAILED` hoặc `CANCELLED`. Khi đang `RUNNING`, reset bị từ chối vì có thể làm mất công việc đang thực hiện.

Nếu muốn dừng một lần chạy rồi chuẩn bị lại, chuỗi sự kiện phải là:

```text
RUNNING --cancel--> CANCELLED --reset--> READY
```

Test cần xác minh reset không xóa dữ liệu của một lần chạy vẫn đang hoạt động. Nếu hệ thống có cơ chế hủy và reset nguyên tử, cần mô hình hóa rõ các bước hoặc trạng thái trung gian của cơ chế đó.

### 5.3. Reset nhiều lần

Trong mô hình này, sau một lần reset thành công, đối tượng ở `READY`. Một lần reset tiếp theo từ `READY` không hợp lệ vì chưa có chu trình mới kết thúc để đặt lại. Hệ thống giữ nguyên trạng thái và dữ liệu sẵn sàng.

Nếu sản phẩm cho phép reset `READY` để xóa dữ liệu nháp, hãy bổ sung quy tắc riêng. Cần phân biệt thao tác xóa dữ liệu nháp với reset một lần chạy đã kết thúc.

### 5.4. Sự kiện cũ đến sau reset

Một rủi ro quan trọng xuất hiện ở hệ thống bất đồng bộ. Lần chạy cũ có thể gửi callback hoặc thông điệp đến muộn sau khi reset đã chuẩn bị lần chạy mới.

Ví dụ:

1. Lần chạy A bắt đầu với `runId=A`.
2. A bị hủy và đối tượng được reset.
3. Lần chạy B bắt đầu với `runId=B`.
4. Một callback chậm của A đến sau khi B đang chạy.

Hệ thống phải nhận diện callback thuộc A và không để nó cập nhật tiến độ, kết quả hoặc trạng thái của B. Test cần xác minh sự kiện cũ bị bỏ qua hoặc được ghi nhận như sự kiện lỗi thời theo hợp đồng.

## 6. Xác định hành vi kết thúc

`terminate` đóng vòng đời đối tượng. Hành động có thể gồm dừng bộ lập lịch, hủy đăng ký sự kiện, đóng kết nối, giải phóng bộ nhớ, đóng tệp và ngăn yêu cầu mới.

### 6.1. Điều kiện được kết thúc

Theo mô hình minh họa, có thể terminate từ `UNINITIALIZED`, `READY`, `COMPLETED`, `FAILED` hoặc `CANCELLED`. Không thể terminate trực tiếp từ `RUNNING`; trước hết phải hoàn tất hoặc hủy công việc.

Sau terminate:

- Trạng thái là `TERMINATED`.
- Tài nguyên runtime được giải phóng theo hợp đồng.
- Không có công việc đang hoạt động.
- Không nhận thêm `initialize`, `start`, `reset` hoặc `cancel`.
- Sự kiện đến muộn không được làm sống lại đối tượng.

### 6.2. Terminate không đồng nghĩa với reset

Reset chuẩn bị cho lần chạy mới; terminate đóng đối tượng. Nếu gọi terminate rồi lại reset cùng đối tượng, đó là chuyển tiếp không hợp lệ theo mô hình.

Nếu sản phẩm cần khởi tạo lại sau khi đóng, cần xác định đó là một vòng đời mới hay một trạng thái `CLOSED` có thể mở lại. Việc này ảnh hưởng đến định danh, tài nguyên, lịch sử và tính nhất quán của các sự kiện đến muộn.

### 6.3. Terminate khi đang chạy

Nếu một hệ thống cho phép đóng ngay khi đang xử lý, nó phải xác định cách xử lý công việc đang chạy: hủy ngay, chờ hoàn tất, lưu trạng thái tiếp tục hay rollback. Không thể kiểm thử đúng nếu chỉ có câu “đóng phiên”.

Trong mô hình bài học, terminate khi `RUNNING` bị từ chối. Người dùng phải gửi `cancel`, chờ trạng thái `CANCELLED`, rồi mới terminate. Cách này tạo chuỗi dễ kiểm chứng:

```text
RUNNING -> CANCELLED -> TERMINATED
```

### 6.4. Sự kiện sau khi đã terminate

Mọi sự kiện vòng đời sau `TERMINATED` đều bị từ chối theo mô hình. Test cần kiểm tra:

- Trạng thái vẫn là `TERMINATED`.
- Không tạo `runId` mới.
- Không cấp phát lại tài nguyên.
- Không ghi đè lịch sử kết thúc.
- Không phát sinh tác động phụ như ghi dữ liệu hoặc gửi thông báo thành công.

Nếu API trả một mã lỗi cụ thể cho đối tượng đã đóng, mã đó cần được xác định trong hợp đồng. Điều quan trọng là sự kiện không làm đối tượng chuyển về trạng thái hoạt động.

## 7. Bảng chuyển tiếp hợp lệ và không hợp lệ

Bảng sau tóm tắt hành vi trong mô hình minh họa. “Giữ nguyên” có nghĩa trạng thái và dữ liệu liên quan không bị thay đổi ngoài phản hồi lỗi hoặc log được cho phép.

| Trạng thái hiện tại | Sự kiện | Điều kiện | Trạng thái kế tiếp | Kết quả |
|---|---|---|---|---|
| `UNINITIALIZED` | `initialize` | Cấu hình và phụ thuộc hợp lệ | `READY` | Khởi tạo thành công |
| `UNINITIALIZED` | `initialize` | Cấu hình hoặc phụ thuộc không hợp lệ | `UNINITIALIZED` | Trả lỗi; không giữ tài nguyên một phần |
| `UNINITIALIZED` | `terminate` | Luôn được phép | `TERMINATED` | Đóng đối tượng chưa khởi tạo |
| `READY` | `start` | Điều kiện bắt đầu thỏa mãn | `RUNNING` | Tạo `runId` và bắt đầu xử lý |
| `READY` | `initialize` | Đã khởi tạo | `READY` | Từ chối initialize lặp |
| `READY` | `reset` | Chưa có lần chạy kết thúc | `READY` | Từ chối reset; giữ nguyên cấu hình |
| `READY` | `terminate` | Luôn được phép | `TERMINATED` | Giải phóng tài nguyên |
| `RUNNING` | `complete` | Xử lý thành công | `COMPLETED` | Lưu kết quả cuối |
| `RUNNING` | `fail` | Xảy ra lỗi kết thúc | `FAILED` | Lưu lỗi và kết quả liên quan |
| `RUNNING` | `cancel` | Hủy được chấp nhận | `CANCELLED` | Dừng công việc và ghi nhận hủy |
| `RUNNING` | `reset` | Bất kỳ | `RUNNING` | Từ chối; không xóa dữ liệu đang chạy |
| `RUNNING` | `terminate` | Bất kỳ | `RUNNING` | Từ chối; cần hoàn tất hoặc hủy trước |
| `COMPLETED` | `reset` | Luôn được phép | `READY` | Xóa ngữ cảnh lần chạy, giữ lịch sử |
| `FAILED` | `reset` | Luôn được phép | `READY` | Xóa lỗi khỏi ngữ cảnh hiện hành, giữ lịch sử |
| `CANCELLED` | `reset` | Luôn được phép | `READY` | Chuẩn bị lần chạy mới |
| `COMPLETED`, `FAILED`, `CANCELLED` | `terminate` | Luôn được phép | `TERMINATED` | Đóng vòng đời |
| `TERMINATED` | Bất kỳ sự kiện vòng đời | Bất kỳ | `TERMINATED` | Từ chối; không có tác động phụ |

Khi triển khai thật, một sự kiện không hợp lệ có thể trả mã lỗi, bỏ qua hoặc ghi nhận vào nhật ký. Cách phản hồi cần theo hợp đồng; test phải kiểm tra cả trạng thái và tác động, không chỉ cách biểu diễn lỗi.

## 8. Thiết kế test cho chuỗi khởi tạo, đặt lại và kết thúc

### 8.1. Kiểm thử khởi tạo

Các trường hợp cần có:

- Khởi tạo với cấu hình hợp lệ và phụ thuộc sẵn sàng.
- Khởi tạo với cấu hình thiếu hoặc sai.
- Khởi tạo khi một phụ thuộc bắt buộc không khả dụng.
- Thử lại sau khi điều kiện lỗi đã được khắc phục.
- Gọi initialize lần hai khi đối tượng đã `READY`.
- Gọi start trước initialize.

Đối với khởi tạo thất bại, kiểm tra đối tượng còn ở trạng thái ban đầu, không có tài nguyên rò rỉ và có thể thử lại nếu chính sách cho phép.

### 8.2. Kiểm thử đặt lại

Thử reset sau từng kết quả kết thúc của chu trình:

- `COMPLETED -> READY`.
- `FAILED -> READY`.
- `CANCELLED -> READY`.

Với mỗi trường hợp, xác minh:

- Dữ liệu tạm của lần chạy cũ không còn trong ngữ cảnh mới.
- Cấu hình dùng chung vẫn còn.
- Lịch sử của lần chạy cũ được giữ theo chính sách.
- Lần chạy mới nhận định danh khác.
- Kết quả, lỗi hoặc cờ hủy cũ không ảnh hưởng lần chạy mới.
- Có thể start lại sau reset.

Thêm các trường hợp reset khi `UNINITIALIZED`, `READY`, `RUNNING` và `TERMINATED` để xác minh các chuyển tiếp không hợp lệ.

### 8.3. Kiểm thử kết thúc

Thử terminate từ từng trạng thái được phép và xác minh tài nguyên được giải phóng. Thử terminate từ `RUNNING` để xác minh bị từ chối theo mô hình. Sau khi terminate, gửi lại initialize, start, reset và các callback cũ để bảo đảm đối tượng không hoạt động trở lại.

### 8.4. Kiểm thử chuỗi dài hơn một lần chạy

Một số lỗi chỉ xuất hiện sau khi reset và chạy lại. Ví dụ, bộ đếm không được đặt về 0, listener bị đăng ký nhiều lần, kết quả cũ còn trong cache hoặc callback của lần chạy trước ghi đè kết quả mới.

Hãy kiểm tra ít nhất một chuỗi có hai lần chạy, chẳng hạn:

```text
initialize -> start -> complete -> reset
           -> start -> fail -> reset -> terminate
```

Xác minh mỗi lần chạy có định danh riêng, lịch sử không bị ghi đè và số lượng tài nguyên sau mỗi chu trình không tăng bất thường.

## 9. Test case mẫu

| ID | Mục tiêu | Tiền điều kiện / Chuỗi sự kiện | Kết quả mong đợi |
|---|---|---|---|
| TC-LIFE-001 | Khởi tạo thành công | `UNINITIALIZED`; cấu hình hợp lệ; phụ thuộc sẵn sàng; gọi `initialize` | Chuyển sang `READY`; tài nguyên được tạo đúng một lần |
| TC-LIFE-002 | Khởi tạo thất bại sạch | `UNINITIALIZED`; thiếu cấu hình bắt buộc; gọi `initialize` | Vẫn `UNINITIALIZED`; trả lỗi; không có tài nguyên hoặc dữ liệu một phần |
| TC-LIFE-003 | Thử lại sau khởi tạo thất bại | Khởi tạo thất bại; sửa cấu hình; gọi lại `initialize` | Chuyển sang `READY`; không có tài nguyên trùng từ lần thử trước |
| TC-LIFE-004 | Ngăn khởi tạo lặp | Đối tượng đang `READY`; gọi `initialize` lần hai | Từ chối; vẫn `READY`; cấu hình và số tài nguyên không đổi |
| TC-LIFE-005 | Không cho bắt đầu trước khởi tạo | Đối tượng `UNINITIALIZED`; gọi `start` | Từ chối; vẫn `UNINITIALIZED`; không tạo `runId` |
| TC-LIFE-006 | Bắt đầu lần chạy | Đối tượng `READY`; gọi `start` | Chuyển sang `RUNNING`; tạo `runId` mới |
| TC-LIFE-007 | Đặt lại sau hoàn tất | `RUNNING -> COMPLETED`; gọi `reset` | Chuyển sang `READY`; xóa dữ liệu tạm; giữ lịch sử lần chạy |
| TC-LIFE-008 | Đặt lại sau thất bại | `RUNNING -> FAILED`; gọi `reset` | Chuyển sang `READY`; lỗi cũ không còn là lỗi hiện hành |
| TC-LIFE-009 | Đặt lại sau hủy | `RUNNING -> CANCELLED`; gọi `reset` | Chuyển sang `READY`; cờ hủy được xóa khỏi ngữ cảnh mới |
| TC-LIFE-010 | Không reset khi đang chạy | Đối tượng `RUNNING`; gọi `reset` | Từ chối; vẫn `RUNNING`; tiến độ và `runId` không đổi |
| TC-LIFE-011 | Không reset khi chưa có chu trình kết thúc | Đối tượng `READY`; gọi `reset` | Từ chối; vẫn `READY`; không tạo lần chạy mới |
| TC-LIFE-012 | Bắt đầu lại sau reset | `COMPLETED -> reset -> READY`; gọi `start` | Chuyển sang `RUNNING`; `runId` khác lần trước |
| TC-LIFE-013 | Kết thúc khi sẵn sàng | Đối tượng `READY`; gọi `terminate` | Chuyển sang `TERMINATED`; giải phóng tài nguyên |
| TC-LIFE-014 | Không terminate trực tiếp khi đang chạy | Đối tượng `RUNNING`; gọi `terminate` | Từ chối; vẫn `RUNNING`; không giải phóng tài nguyên đang dùng dở |
| TC-LIFE-015 | Hủy rồi terminate | `RUNNING -> cancel -> CANCELLED -> terminate` | Chuyển sang `TERMINATED`; không còn công việc hoạt động |
| TC-LIFE-016 | Không nhận sự kiện sau terminate | Đối tượng `TERMINATED`; gọi `initialize`, `start`, `reset` | Tất cả bị từ chối; trạng thái và dữ liệu không đổi |
| TC-LIFE-017 | Bỏ qua callback cũ sau reset | Lần chạy A bị hủy và reset; lần chạy B đang chạy; callback A đến muộn | Callback A không thay đổi trạng thái, tiến độ hoặc kết quả của B |

Các test trên là ví dụ cho mô hình đã nêu. Nếu sản phẩm có hợp đồng khác về initialize lặp, reset từ `READY` hoặc terminate khi đang chạy, cần thay đổi mô hình và expected result trước khi dùng làm tiêu chí nghiệm thu.

## 10. Tiêu chí bao phủ chuỗi trạng thái

### 10.1. Bao phủ trạng thái

Đảm bảo mỗi trạng thái trong phạm vi được đi tới ít nhất một lần. Bao phủ trạng thái giúp xác minh hệ thống có thể đạt đến `UNINITIALIZED`, `READY`, `RUNNING`, `COMPLETED`, `FAILED`, `CANCELLED` và `TERMINATED`.

Tuy nhiên, chỉ đi tới mỗi trạng thái chưa chứng minh các chuyển tiếp đều đúng. Một test có thể đạt `READY` qua khởi tạo nhưng chưa kiểm tra `READY` sau reset.

### 10.2. Bao phủ chuyển tiếp

Mỗi chuyển tiếp hợp lệ trong mô hình cần được thực thi ít nhất một lần. Đặc biệt, phải kiểm tra các đường reset từ cả `COMPLETED`, `FAILED` và `CANCELLED`, vì chúng có thể dùng logic dọn dẹp khác nhau.

### 10.3. Bao phủ cặp chuyển tiếp và chuỗi

Bao phủ cặp chuyển tiếp kiểm tra hai chuyển tiếp liên tiếp. Ví dụ:

- `RUNNING -> COMPLETED -> READY`.
- `RUNNING -> FAILED -> READY`.
- `RUNNING -> CANCELLED -> READY`.
- `CANCELLED -> READY -> RUNNING`.
- `COMPLETED -> TERMINATED`.

Các chuỗi dài hơn giúp phát hiện lỗi tích lũy như listener trùng, bộ đếm không reset, tài nguyên rò rỉ hoặc callback cũ tác động lên lần chạy mới.

### 10.4. Bao phủ chuyển tiếp không hợp lệ

Kiểm tra sự kiện sai trạng thái: start trước initialize, reset khi running, terminate khi running, start sau completed mà chưa reset, hoặc bất kỳ sự kiện nào sau terminate. Mỗi trường hợp phải xác minh trạng thái và dữ liệu không bị thay đổi trái phép.

### 10.5. Bao phủ lỗi và phục hồi

Ngoài luồng thành công, kiểm tra khởi tạo thất bại, xử lý thất bại, hủy, reset sau lỗi và retry. Mục tiêu là chứng minh đối tượng có thể phục hồi về trạng thái hợp lệ mà không mang theo dữ liệu hỏng hoặc tài nguyên còn sót.

## 11. Bất biến cần kiểm tra

Bất biến là điều kiện phải luôn đúng trong các trạng thái hoặc chuỗi chuyển tiếp thuộc phạm vi.

Với mô hình minh họa:

- Một đối tượng chỉ có tối đa một lần chạy ở trạng thái `RUNNING`.
- `RUNNING` phải có `runId` hiện hành.
- `READY` không có lần chạy đang hoạt động.
- `COMPLETED`, `FAILED` và `CANCELLED` đều có một kết quả kết thúc cho lần chạy tương ứng.
- Reset không xóa lịch sử kiểm toán nếu chính sách yêu cầu giữ lịch sử.
- Sau reset, dữ liệu tạm của lần chạy cũ không xuất hiện như dữ liệu của lần chạy mới.
- Sau `TERMINATED`, không có tài nguyên runtime hoặc tác vụ hoạt động còn tồn tại ngoài phần được phép giữ lại.
- Sự kiện mang `runId` cũ không thể thay đổi trạng thái của lần chạy mới.
- Một lần chạy không thể đồng thời có hai trạng thái kết thúc khác nhau.

Các bất biến này nên được kiểm tra sau mỗi bước của chuỗi, không chỉ ở trạng thái cuối. Nếu chỉ kiểm tra cuối cùng, một trạng thái sai tạm thời có thể gây tác động phụ rồi bị che khuất.

## 12. Kiểm soát tính lặp lại và cô lập test

Test vòng đời dễ bị ảnh hưởng bởi trạng thái còn sót từ test trước. Để kết quả ổn định:

- Tạo một đối tượng hoặc phiên độc lập cho mỗi test khi có thể.
- Dùng fixture hoặc API hỗ trợ thiết lập trạng thái ban đầu một cách xác định.
- Không dùng một đối tượng đã `TERMINATED` cho test tiếp theo.
- Ghi lại `runId`, định danh đối tượng và thứ tự sự kiện.
- Cố định thời gian hoặc phụ thuộc ngoài khi chúng ảnh hưởng đến chuyển trạng thái.
- Chờ sự kiện bất đồng bộ hoàn tất bằng điều kiện quan sát được thay vì delay cố định nếu có thể.
- Dọn tài nguyên trong teardown và xác minh việc dọn dẹp thành công.

Nếu test cần kiểm tra reset, không nên tạo lại đối tượng mới giữa hai lần chạy vì như vậy sẽ không kiểm tra được khả năng tái sử dụng cùng đối tượng. Ngược lại, test terminate cần đối tượng riêng để không làm ảnh hưởng các test khác.

## 13. Những nhầm lẫn thường gặp

**“Completed nghĩa là đối tượng đã kết thúc hoàn toàn.”** Completed có thể chỉ là kết quả của một lần chạy. Đối tượng vẫn có thể reset và chạy tiếp nếu mô hình cho phép.

**“Reset giống initialize.”** Initialize tạo trạng thái sẵn sàng lần đầu; reset dọn ngữ cảnh của một chu trình đã kết thúc và chuẩn bị chu trình mới. Dữ liệu được giữ và xóa có thể khác nhau.

**“Restart luôn là một chuyển tiếp đơn.”** Restart có thể gồm reset rồi start. Cần xác định hành vi khi một bước thành công và bước tiếp theo thất bại.

**“Terminate có thể gọi bất kỳ lúc nào.”** Nếu đối tượng đang chạy, phải xác định công việc được hủy, chờ hay rollback. Không tự giả định có thể giải phóng ngay.

**“Đặt lại trạng thái là đủ.”** Nếu chỉ đổi nhãn trạng thái mà không xóa dữ liệu cũ, thay run ID hoặc xử lý callback trễ, lần chạy mới có thể nhận dữ liệu sai.

**“Không có sự kiện hợp lệ thì không cần test.”** Chuyển tiếp không hợp lệ là nguồn lỗi quan trọng. Cần xác minh hệ thống từ chối an toàn và không tạo tác động phụ.

**“Chỉ cần test một chu trình.”** Lỗi rò rỉ, listener trùng và dữ liệu cũ thường chỉ xuất hiện sau nhiều lần reset và chạy lại.

## 14. Checklist thiết kế kiểm thử

Trước khi hoàn tất bộ test, hãy rà soát:

- Trạng thái ban đầu và trạng thái sẵn sàng đã được phân biệt chưa?
- Initialize có điều kiện, kết quả thất bại và quy tắc gọi lặp rõ ràng chưa?
- Đã phân biệt kết thúc một lần chạy với kết thúc toàn bộ đối tượng chưa?
- Reset được phép từ những trạng thái nào?
- Dữ liệu nào bị xóa, dữ liệu nào được giữ và định danh lần chạy thay đổi ra sao?
- Reset khi đang chạy có bị từ chối hoặc có quy trình hủy rõ ràng không?
- Terminate có xác định điều kiện, tài nguyên và hành vi sau kết thúc không?
- Sự kiện sau terminate và callback cũ được xử lý thế nào?
- Đã kiểm tra cả đường thành công, thất bại, hủy và retry chưa?
- Đã bao phủ trạng thái, chuyển tiếp, cặp chuyển tiếp và chuyển tiếp không hợp lệ chưa?
- Bất biến được xác minh sau các bước quan trọng chưa?
- Test có độc lập, lặp lại được và dọn tài nguyên đúng cách không?

## 15. Tự kiểm tra kiến thức

1. Vì sao cần phân biệt `COMPLETED` với `TERMINATED`?
2. Trong mô hình bài học, tại sao reset khi `RUNNING` bị từ chối?
3. Sau reset, những dữ liệu nào nên được xóa và dữ liệu nào có thể cần giữ lại?
4. Một callback của lần chạy cũ đến sau khi lần chạy mới đã bắt đầu. Hệ thống cần bảo đảm điều gì?
5. Vì sao kiểm tra bao phủ trạng thái chưa đủ để chứng minh chuỗi trạng thái đúng?
6. Nếu initialize thất bại giữa chừng, cần xác minh những gì trước khi thử lại?

**Gợi ý trả lời:**

1. `COMPLETED` kết thúc một lần chạy nhưng đối tượng có thể reset để chạy lại; `TERMINATED` đóng toàn bộ vòng đời và không nhận sự kiện mới.
2. Vì reset có thể xóa dữ liệu của công việc đang hoạt động. Theo mô hình, phải cancel để lần chạy kết thúc rồi mới reset.
3. Xóa tiến độ, kết quả và lỗi khỏi ngữ cảnh hiện hành; giữ cấu hình dùng chung và lịch sử kiểm toán theo chính sách; không tái sử dụng run ID cũ.
4. Callback cũ phải được nhận diện theo run ID/generation và không được thay đổi trạng thái, tiến độ hoặc kết quả của lần chạy mới.
5. Có thể đi tới mọi trạng thái nhưng bỏ sót một chuyển tiếp, một điều kiện bảo vệ hoặc một chuỗi sự kiện gây lỗi. Cần bao phủ chuyển tiếp và chuỗi.
6. Xác minh trạng thái vẫn sạch, tài nguyên và đăng ký sự kiện một phần đã được giải phóng, lỗi được báo đúng và retry không tạo tài nguyên trùng.

## 16. Ghi nhớ khi kiểm thử vòng đời

- Initialize tạo trạng thái sẵn sàng ban đầu; reset chuẩn bị chu trình mới; terminate đóng vòng đời đối tượng.
- Phân biệt trạng thái kết thúc của một lần chạy với trạng thái kết thúc vĩnh viễn của đối tượng.
- Mỗi chuyển tiếp cần có trạng thái trước, sự kiện, điều kiện, trạng thái sau và hành động quan sát được.
- Xác định rõ dữ liệu được xóa, dữ liệu được giữ, run ID và lịch sử sau reset.
- Kiểm tra khởi tạo thất bại, khởi tạo lặp, reset sai trạng thái và sự kiện sau terminate.
- Xử lý callback và thông điệp cũ để chúng không tác động lên chu trình mới.
- Kết hợp bao phủ trạng thái, chuyển tiếp, chuỗi chuyển tiếp, chuyển tiếp không hợp lệ và bất biến.
