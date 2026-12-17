# Điểm bắt đầu và kết thúc trách nhiệm của từng bên

> Một kiện hàng đã được quét mã chưa chắc đã được bàn giao, và một lần giao thành công chưa chắc đã hoàn tất nghĩa vụ thu hộ. Muốn xác định ai đang phải hành động, phải gắn trách nhiệm với đúng đối tượng, đúng mốc tiếp nhận và bằng chứng bàn giao được hai bên thừa nhận.

## Mục tiêu học tập

- Phân biệt trách nhiệm nhận giữ kiện, thực hiện công việc, cung cấp dịch vụ, chứng từ và COD trong cùng một lần bàn giao.
- Xác định điều kiện bắt đầu và kết thúc nhận giữ cho từng kiện, kể cả khi bảng kê chỉ được tiếp nhận một phần.
- Thiết kế quy tắc và tiêu chí nghiệm thu để nhật ký quét, bằng chứng giao hàng và xác nhận nhận tiền không bị dùng thay thế cho nhau.
- Kiểm chứng chuỗi bàn giao khi sự kiện bị lặp, gửi muộn hoặc chưa đủ bằng chứng, đồng thời chỉ rõ người xử lý phần còn mở.
- Tính khoản COD đã thu, đã nhận nộp và còn chênh lệch từ dữ kiện, không cộng trùng các lần luân chuyển tiền.

## 1. Bối cảnh và phạm vi

Một đơn logistics thường đi qua chủ hàng, nhân viên lấy hàng, kho xuất phát, trung tâm chia chọn, nhà thầu vận chuyển, nhân viên giao và người nhận. Nếu chỉ dùng câu “bên vận chuyển chịu trách nhiệm từ lúc lấy đến lúc giao”, hệ thống không trả lời được những câu hỏi thực tế:

- Nhân viên đã quét ba kiện nhưng kho mới đếm và nhận hai kiện. Kiện còn lại thuộc trách nhiệm của ai?
- Nhà thầu đã có bảng kê nhưng từ chối nhận kiện móp. Bên giao có được đóng chuyến và giải phóng trách nhiệm không?
- Người nhận ký cho một kiện trong vận đơn nhiều kiện. Có thể đánh dấu toàn bộ vận đơn đã giao không?
- Người giao đã thu tiền nhưng chưa nộp đủ. Việc giao hàng đã xong có làm kết thúc nghĩa vụ tiền thu hộ không?
- Bằng chứng bàn giao được đồng bộ muộn có được làm mất trách nhiệm của người đang giữ hàng trên hệ thống không?

Bài này phân tích **ranh giới trách nhiệm vận hành**: ai phải giữ hàng, xác nhận, xử lý ngoại lệ, cung cấp chứng từ và đối soát tại từng thời điểm. Đây không phải quy tắc mặc định về quyền sở hữu hàng hóa, chuyển rủi ro thương mại, trách nhiệm bồi thường hay kết luận pháp lý. Những vấn đề đó phải đối chiếu hợp đồng, điều kiện dịch vụ và quy định áp dụng của từng trường hợp.

Mục tiêu là chuyển thỏa thuận nghiệp vụ thành quy tắc vận hành có thể kiểm chứng, thay vì suy trách nhiệm chỉ từ tên trạng thái.

## 2. Chốt đúng đối tượng trước khi nói ai chịu trách nhiệm

| Đối tượng | Ý nghĩa trong bài | Câu hỏi trách nhiệm điển hình |
| --- | --- | --- |
| Đơn hàng | Nhu cầu thương mại giữa người bán và người mua; có thể được tách thành nhiều luồng vận chuyển | Chủ hàng đã chuẩn bị đủ phần hàng phải gửi chưa? |
| Kiện hàng | Đơn vị vật lý được nhận diện và bàn giao riêng | Ai đang giữ kiện `K02`; đã chấp nhận tình trạng nào? |
| Vận đơn | Hồ sơ dịch vụ vận chuyển liên kết các kiện trong phạm vi thỏa thuận | Bên cung cấp dịch vụ còn nghĩa vụ nào chưa hoàn tất? |
| Chuyến/chặng vận chuyển | Hoạt động di chuyển hoặc gom bàn giao giữa các điểm | Nhà thầu đã tiếp nhận những kiện nào cho chặng này? |
| Lần giao | Một lần tiếp cận người nhận theo nhiệm vụ giao cụ thể | Ai đã thực hiện, kết quả ra sao, vì sao phải giao lại? |
| Khoản thu hộ COD | Khoản tiền được ủy nhiệm thu và chuyển trả theo quy tắc riêng | Ai đang giữ tiền; còn phải nộp hoặc đối soát bao nhiêu? |
| Hồ sơ ngoại lệ | Công việc xác minh sự cố gắn với kiện, tiền hoặc chứng từ | Ai đang xử lý và ai có quyền quyết định hướng xử lý? |

Không dùng kết quả của đối tượng này thay cho đối tượng khác. `Lần giao thành công` có thể chỉ liên quan một kiện; `kiện đã giao` không đồng nghĩa `COD đã chuyển trả`; `vận đơn đã đóng` không chứng minh rằng hồ sơ khiếu nại hoặc nghĩa vụ lưu chứng từ đã kết thúc.

Trong mô hình đơn giản của bài, mỗi kiện có một **bên giữ hàng được xác nhận** tại một thời điểm. Trong thực tế có thể có bên quản lý kho và bên thực hiện xử lý cùng tham gia; khi đó cần ghi rõ bên nào nhận giữ vật lý, bên nào điều phối, không tự tạo hai chủ thể giữ cùng một kiện do dữ liệu trùng.

## 3. Tách các lớp trách nhiệm

Một lần bàn giao có thể thay đổi một lớp nhưng giữ nguyên những lớp còn lại.

| Lớp trách nhiệm | Điều phải theo dõi | Không được suy diễn thành |
| --- | --- | --- |
| Giữ và bảo quản hàng | Bên thực sự chấp nhận giữ kiện, địa điểm, tình trạng khi nhận | Quyền sở hữu hàng hóa hoặc nghĩa vụ bồi thường cuối cùng |
| Thực hiện công việc | Người/bộ phận có nhiệm vụ lấy, chia chọn, vận chuyển, giao hoặc hoàn | Bên chịu trách nhiệm dịch vụ với khách hàng luôn được thay thế |
| Cung cấp dịch vụ | Chủ thể cam kết với chủ hàng về phạm vi dịch vụ | Mọi nghĩa vụ tự chuyển sang nhà thầu khi giao một chặng |
| Chứng từ và dữ liệu | Ai lập, xác nhận, lưu và sửa sai bằng chứng | Một lần quét mã tự có hiệu lực như biên bản tiếp nhận |
| Thu, giữ và chuyển trả COD | Ai được phép thu, ai giữ tiền, ai đối soát, ai chuyển trả | Nghĩa vụ kết thúc ngay khi giao kiện thành công |
| Xử lý ngoại lệ | Ai phải mở hồ sơ, phản hồi, bảo quản bằng chứng, xin quyết định | Người tiếp nhận hồ sơ mặc nhiên là người gây sự cố |

Ví dụ: nhà thầu `NT-B` nhận kiện từ đơn vị vận chuyển `VC-A`. Việc giữ hàng của chặng có thể chuyển sang `NT-B`, nhưng `VC-A` vẫn là đầu mối dịch vụ với chủ hàng theo hợp đồng giả định. Nếu cần xác minh kiện thiếu, `VC-A` không được trả lời “đã giao nhà thầu nên hết trách nhiệm” chỉ dựa vào chuyển giao vật lý. Phân công nội bộ và quan hệ hợp đồng phải được mô hình hóa riêng.

Tương tự, một nhân viên kho đổi ca có thể chuyển trách nhiệm công việc nội bộ mà không thay đổi pháp nhân nhận giữ hàng. Trường `người thực hiện` không nên bị dùng thay cho trường `bên nhận giữ`.

## 4. Một ranh giới trách nhiệm cần đủ những gì?

Định nghĩa một mốc bắt đầu/kết thúc bằng sáu thành phần:

1. **Đối tượng cụ thể:** kiện nào, khoản tiền nào, chứng từ nào; không chỉ một mã vận đơn tổng.
2. **Bên giao và bên nhận:** xác định cả đơn vị và người đại diện được phân quyền.
3. **Hành vi thực tế:** tiếp nhận, bàn giao một phần, giao cho người nhận, nộp tiền hoặc nhận hoàn.
4. **Điều kiện chấp nhận:** đúng định danh, số lượng, tình trạng và phạm vi được nhận.
5. **Bằng chứng:** xác nhận hai bên theo cơ chế được thống nhất; có thể là biên bản điện tử kèm danh sách kiện và ngoại lệ.
6. **Quy tắc hiệu lực:** mốc nào được dùng để ghi nhận nghiệp vụ, cách xử lý thiếu bằng chứng, từ chối và cập nhật muộn.

### 4.1. Mẫu phát biểu quy tắc rõ ràng

Thay câu mơ hồ:

> Nhà thầu chịu trách nhiệm khi xe xuất bến.

Bằng quy tắc có thể kiểm thử:

> Với từng kiện trong danh sách bàn giao, nhà thầu bắt đầu trách nhiệm nhận giữ cho chặng khi người nhận được phân quyền xác nhận đúng kiện, ghi nhận tình trạng và chấp nhận nhận giữ. Lệnh điều xe, bảng kê dự kiến và thao tác quét của bên giao không tự hoàn tất tiếp nhận. Kiện bị từ chối hoặc chưa được đối chiếu tiếp tục ở bên giữ trước đó, trừ khi có quy trình ngoại lệ được phê duyệt và ghi nhận rõ.

Quy tắc này vẫn phải được điều chỉnh theo thỏa thuận cụ thể. Nếu doanh nghiệp cho phép bàn giao qua tủ nhận hàng, bãi trung chuyển hoặc cơ chế xác nhận tự động, phải mô tả cơ chế được chấp thuận thay vì tùy tiện bỏ yêu cầu bằng chứng.

### 4.2. Đừng đồng nhất thời điểm vật lý với thời điểm hệ thống xác nhận

Cần phân biệt:

- **Thời điểm xảy ra:** khi sự kiện tiếp nhận thực sự diễn ra, theo bằng chứng hiện có.
- **Thời điểm hệ thống nhận dữ liệu:** khi máy chủ nhận sự kiện trực tuyến hoặc sau đồng bộ.
- **Thời điểm xác minh:** khi bằng chứng đủ để hệ thống chấp nhận kết quả.

Khi chưa có dữ liệu đáng tin cậy, nên hiển thị “đang chờ xác minh bàn giao”, không khẳng định ai đang giữ vật lý chỉ vì người trước đó là bên cuối cùng đã được xác nhận. Trong điều tra có thể tách `bên giữ được xác nhận gần nhất` với `thông tin giữ hàng đang chờ xác minh`.

Đồng bộ muộn không có nghĩa trách nhiệm thực tế bắt đầu muộn; cũng không phải lý do để cho một thiết bị tự ý ghi lùi thời gian và thay toàn bộ lịch sử. Việc ghi nhận hiệu lực quá khứ cần bằng chứng, thứ tự sự kiện hợp lệ và cơ chế xử lý xung đột.

## 5. Ma trận bắt đầu và kết thúc theo từng điểm bàn giao

Bảng dưới là thiết kế vận hành minh họa. Doanh nghiệp phải xác nhận lại điều kiện với các bên trước khi áp dụng.

| Điểm bàn giao | Trước khi tiếp nhận hợp lệ | Điều kiện bắt đầu trách nhiệm mới | Điều kiện kết thúc trách nhiệm nhận giữ trước đó | Phần có thể còn tồn tại |
| --- | --- | --- | --- | --- |
| Chủ hàng → đơn vị lấy hàng | Chủ hàng chuẩn bị và bảo quản kiện chưa bàn giao | Đại diện đơn vị vận chuyển nhận đúng kiện, tình trạng và chứng từ theo phạm vi tiếp nhận | Có xác nhận nhận giữ cho đúng kiện | Chủ hàng vẫn chịu nghĩa vụ thông tin, đóng gói hoặc chứng từ theo thỏa thuận; chưa kết luận lỗi khi phát sinh hỏng |
| Nhân viên lấy hàng → kho/bưu cục | Bên lấy hàng còn trách nhiệm về kiện đã nhận nhưng chưa được kho nhận | Kho đối chiếu và xác nhận danh sách nhận thực tế | Kho chấp nhận từng kiện hoặc tập kiện được chỉ rõ | Chênh lệch phải mở hồ sơ; không đóng bằng số kiện trên kế hoạch |
| Kho/bưu cục → trung tâm hoặc nhà thầu chặng | Bên giữ tại điểm xuất còn chịu trách nhiệm với kiện chưa được nhận | Bên chặng nhận đúng kiện, niêm phong/tình trạng và danh sách được chấp nhận | Bằng chứng bàn giao được ghi nhận theo quy tắc hiệu lực | Đơn vị dịch vụ vẫn có thể còn cam kết với chủ hàng; chứng từ lỗi chưa được xóa |
| Điểm phát → người giao | Điểm phát giữ kiện chưa giao cho người giao | Người giao được phân quyền nhận nhiệm vụ cùng danh sách kiện thực nhận | Đối chiếu xong phần nhận, phần từ chối được tách riêng | Việc giữ tiền chưa bắt đầu nếu chưa thu tiền thực tế |
| Người giao → người nhận hợp lệ | Người giao tiếp tục giữ kiện nếu chỉ đến địa chỉ hoặc báo khách không nghe máy | Người nhận hoặc đại diện hợp lệ chấp nhận đúng kiện, có bằng chứng theo dịch vụ | Có kết quả giao được chấp nhận cho chính kiện đó | COD, khiếu nại, chứng từ hoặc phần chưa giao có thể còn mở |
| Người giao → điểm giữ hàng sau giao thất bại | Người giao còn giữ kiện chưa giao thành công | Điểm nhận lại kiểm đếm và chấp nhận | Hoàn tất nhận lại đúng kiện và ghi nhận tình trạng | Một lần giao thất bại vẫn là lịch sử; không xóa rồi coi như chưa từng giao |
| Luồng hoàn → chủ hàng | Bên vận chuyển/điểm hoàn giữ kiện trong luồng hoàn | Chủ hàng hoặc điểm nhận hoàn hợp lệ tiếp nhận và ghi nhận ngoại lệ | Có bằng chứng nhận hoàn phù hợp | Phí, COD, chênh lệch hàng hoặc tranh chấp chưa chắc đã xong |

Điểm quan trọng: “kết thúc nhận giữ” không phải “kết thúc mọi nghĩa vụ”. Một biên bản tiếp nhận có ghi thiếu hoặc hư hỏng vừa có thể hoàn tất chuyển giao phần đã nhận, vừa mở công việc xác minh cho phần ngoại lệ.

## 6. Mô hình hóa bàn giao như một giao dịch có kết quả từng kiện

Một bảng kê dự kiến thể hiện **ý định chuyển giao**. Biên bản tiếp nhận thể hiện **kết quả thực tế**. Hai tài liệu không nhất thiết giống nhau về số kiện.

```mermaid
flowchart TD
    A["Lập danh sách dự kiến bàn giao"] --> B["Bên giao xuất trình kiện và bằng chứng"]
    B --> C["Bên nhận kiểm đếm và kiểm tra tình trạng"]
    C --> D{"Chấp nhận kiện?"}
    D -->|"Có"| E["Xác nhận tiếp nhận đúng kiện"]
    E --> F["Cập nhật bên giữ được xác nhận"]
    D -->|"Không"| G["Ghi lý do từ chối và bên đang giữ"]
    C --> H["Tách phần thiếu hoặc chưa đối chiếu"]
    G --> I["Mở ngoại lệ và giao người xử lý"]
    H --> I
    F --> J["Lưu bằng chứng và đối soát kết quả"]
    I --> J
```

Một kiện chỉ được chuyển sang kết quả `đã nhận` theo điều kiện tiếp nhận được định nghĩa. Không cho trạng thái của bảng kê tự áp xuống mọi kiện vì phần lớn kiện đã được nhận.

### 6.1. Những dữ liệu tối thiểu của kết quả bàn giao

| Nhóm | Dữ liệu cần có | Mục đích vận hành |
| --- | --- | --- |
| Định danh | Mã bàn giao, mã sự kiện, mã kiện, vận đơn liên quan | Phân biệt từng lần chuyển giao và tránh xử lý trùng |
| Chủ thể | Bên giao, bên nhận, người xác nhận và vai trò được phép | Biết ai đại diện và ai có quyền chấp nhận |
| Địa điểm/chặng | Điểm xuất, điểm nhận, chặng hoặc chuyến | Đặt trách nhiệm vào đúng phần của chuỗi |
| Kết quả từng kiện | Chấp nhận, từ chối, chưa đối chiếu; lý do | Không biến tiếp nhận một phần thành toàn bộ |
| Tình trạng | Niêm phong, vỏ kiện, số lượng hoặc trọng lượng kiểm tra khi cần | Ghi rõ tình trạng được quan sát, không khẳng định nội dung chưa kiểm |
| Mốc thời gian | Thời điểm xảy ra, thời điểm ghi nhận, thời điểm xác minh khi cần | Xử lý mất kết nối và sự kiện đến sai thứ tự |
| Bằng chứng | Tham chiếu ảnh, xác nhận, biên bản hoặc chứng từ theo dịch vụ | Cho phép truy vết lại điều kiện chuyển giao |
| Ngoại lệ | Mã hồ sơ, người xử lý, bước tiếp theo và thời hạn theo thỏa thuận | Không để kiện hoặc chênh lệch rơi vào khoảng trống trách nhiệm |

Bằng chứng chỉ nên lưu những dữ liệu cần thiết và giới hạn quyền truy cập phù hợp. Ví dụ, ảnh bằng chứng giao hàng không nên được công khai chỉ vì mã vận đơn có thể tra cứu; thông tin người nhận, địa chỉ và chữ ký cần được bảo vệ theo chính sách áp dụng.

### 6.2. Phân biệt sự kiện và kết luận

- `Nhân viên quét xuất kho` là một **quan sát/thao tác**.
- `Bên nhận xác nhận nhận K01` là **xác nhận bàn giao** theo quy tắc đã chốt.
- `Nhà thầu gây mất K01` là một **kết luận sự cố**, cần quy trình điều tra.

Không dùng dữ liệu quan sát như kết luận trách nhiệm bồi thường. Nhật ký giúp khoanh vùng và kiểm chứng nhưng có thể thiếu, trùng hoặc sai thời gian; hệ thống phải giữ dấu vết sửa sai.

## 7. Bộ quy tắc chuyển trách nhiệm có thể kiểm thử

### 7.1. Tiếp nhận hợp lệ

**Quy tắc R01:** Chỉ tạo kết quả chuyển nhận giữ cho kiện có định danh khớp, bên nhận hợp lệ, điều kiện tiếp nhận đạt và bằng chứng đáp ứng cơ chế đã thống nhất.

**Tiêu chí nghiệm thu:**

- **Given:** `K01` đang do bưu cục `BC-A` giữ; nhà thầu `NT-B` được phép nhận chặng `C01`.
- **When:** Đại diện hợp lệ của `NT-B` chấp nhận `K01`, ghi tình trạng và xác nhận biên bản `BG-01`.
- **Then:** Hệ thống ghi nhận `NT-B` là bên giữ được xác nhận của `K01`, kết thúc khoảng nhận giữ tương ứng của `BC-A`; bằng chứng và người xác nhận vẫn truy xuất được.

### 7.2. Chưa đủ bằng chứng

**Quy tắc R02:** Quét mã, in bảng kê, xếp xe hoặc gán nhiệm vụ không tự chuyển trách nhiệm nếu chưa đáp ứng điều kiện tiếp nhận.

- **Given:** `K02` có trong bảng kê nhưng chưa có kết quả kiểm đếm của bên nhận.
- **When:** Nhân viên bên giao quét `K02` và đóng thao tác xuất.
- **Then:** `K02` không tự có trạng thái đã được bên nhận tiếp nhận; nếu hàng đã di chuyển thực tế, tạo ngoại lệ chờ xác minh và giao rõ người xử lý.

### 7.3. Bàn giao một phần

**Quy tắc R03:** Ghi nhận kết quả độc lập theo kiện; tổng bảng kê phải đối chiếu được bằng phần chấp nhận, từ chối và chưa đối chiếu.

- **Given:** Bảng kê có `K01`, `K02`, `K03`.
- **When:** Bên nhận chấp nhận `K01`, từ chối `K02` vì vỏ kiện rách, chưa thấy `K03`.
- **Then:** Chỉ `K01` đổi bên giữ được xác nhận; `K02` và `K03` có ngoại lệ riêng. Không đóng vận đơn hoặc bảng kê như đã hoàn tất toàn bộ.

### 7.4. Quét trùng

**Quy tắc R04:** Gửi lại cùng một sự kiện không tạo thêm một lần chuyển giao, một lần nhận hoặc một khoản COD.

Đối chiếu mã sự kiện và dữ kiện nghiệp vụ liên quan. Hai sự kiện khác mã vẫn có thể là bản sao nghiệp vụ; cần phát hiện trùng theo đúng phạm vi, không xóa mọi lần quét cùng mã kiện vì một kiện có thể được bàn giao hợp lệ nhiều lần.

### 7.5. Sai thứ tự và mất kết nối

**Quy tắc R05:** Sự kiện đến sau không mặc nhiên là trạng thái mới nhất về mặt nghiệp vụ. Nếu dữ liệu nhận hàng của nhà thầu đến sau bằng chứng nhận tại kho đích, hệ thống phải tái dựng chuỗi có kiểm soát hoặc chờ xác minh, không kéo kiện quay lại bên giữ cũ chỉ theo thời điểm máy chủ nhận dữ liệu.

**Quy tắc R06:** Thiết bị mất kết nối phải giữ mã sự kiện và bằng chứng cần thiết để gửi lại. Trong thời gian chưa xác minh, màn hình không được biến “chưa đồng bộ” thành “bên kia đã nhận chắc chắn”.

### 7.6. Sửa sai

**Quy tắc R07:** Một bàn giao đã xác nhận sai cần sự kiện điều chỉnh hoặc quy trình hủy có phân quyền, giữ lý do và dấu vết. Không sửa trực tiếp người nhận cũ thành người khác rồi xóa bản gốc, vì như vậy mất chuỗi nhận giữ và làm sai đối soát.

## 8. COD là một chuỗi trách nhiệm riêng

COD có thể đi cùng kiện nhưng không phải là một thuộc tính “đã thu” đủ để đóng mọi công việc. Cần tách:

1. Số tiền **được phép thu** cho lần giao/phần giao cụ thể.
2. Số tiền **đã thu thực tế**, phương thức và chứng từ liên quan.
3. Số tiền **người thu còn giữ**.
4. Số tiền **đã bàn giao/nộp** và bên nào xác nhận nhận tiền.
5. Số tiền **đã chuyển trả**, phần chênh lệch và hồ sơ đang xử lý.

Một bảng kê thu hộ có thể xác nhận một nghĩa vụ tiền khác với biên bản bàn giao kiện. Việc đóng ca giao hàng không được tự đóng phần chênh lệch COD.

| Mốc | Bắt đầu nghĩa vụ theo thiết kế minh họa | Kết thúc phần nghĩa vụ đó | Dữ liệu không đủ để tự kết luận |
| --- | --- | --- | --- |
| Người giao thu tiền | Đã nhận tiền hợp lệ từ người trả, ghi nhận giao dịch | Bên nhận tiền tiếp theo chấp nhận khoản nộp hoặc có xử lý được phê duyệt | Chỉ đánh dấu giao thành công |
| Điểm thu tiền nhận nộp | Kiểm đếm và xác nhận khoản thực nhận | Bên ngân quỹ/đối soát tiếp nhận theo quy trình | Số tiền dự kiến trên bảng kê |
| Đơn vị dịch vụ chuyển trả chủ hàng | Đến hạn thực hiện theo hợp đồng và khoản đối soát đủ điều kiện | Chuyển trả được xác nhận theo phương thức thỏa thuận | Chỉ tạo lệnh chuyển hoặc trạng thái nội bộ “đã duyệt” |

Trong trường hợp thu chuyển khoản, phải mô tả cơ chế xác nhận nhận tiền và cách đối soát với đúng đơn/kiện. Ảnh chụp màn hình của người trả không luôn thay thế xác nhận từ kênh thu tiền được doanh nghiệp chấp nhận.

Nếu một vận đơn nhiều kiện cho phép giao một phần, số COD thu cho phần đó phải có quy tắc phân bổ được xác nhận. Không tự chia đều tổng COD theo số kiện và không mặc nhiên thu toàn bộ COD khi chỉ giao một kiện.

## 9. Ví dụ hoàn chỉnh: bàn giao một phần, giao thành công và lệch COD

### 9.1. Dữ kiện và giả định

Chủ hàng `CH-A` tạo đơn `DH-7301`, sử dụng vận đơn `VD-7301` gồm ba kiện:

| Kiện | COD được phân bổ trong thỏa thuận minh họa | Kết quả tại lúc lấy hàng |
| --- | ---: | --- |
| `K01` | 450.000 đồng | Đơn vị vận chuyển `VC-A` tiếp nhận hợp lệ |
| `K02` | 300.000 đồng | `VC-A` tiếp nhận hợp lệ |
| `K03` | 150.000 đồng | Từ chối nhận vì nhãn không khớp; vẫn tại chủ hàng |

Tổng COD dự kiến của đơn là 900.000 đồng. Các mức phân bổ trên là **giả định đã được các bên thống nhất cho ví dụ**, không phải công thức mặc định của logistics. Chủ hàng cho phép giao một phần và chỉ thu đúng phần COD đã xác định. `VC-A` thuê `NT-B` vận chuyển một chặng nhưng vẫn là đầu mối cung cấp dịch vụ với chủ hàng theo hợp đồng giả định.

### 9.2. Chuỗi bàn giao và kết quả

| Bước | Sự kiện và bằng chứng | Bên giữ được xác nhận sau bước | Công việc còn mở |
| --- | --- | --- | --- |
| 1 | Biên bản lấy hàng ghi nhận nhận `K01`, `K02`; `K03` bị từ chối | `VC-A`: `K01`, `K02`; `CH-A`: `K03` | Chủ hàng sửa nhãn `K03`; chưa tính `K03` là kiện thất lạc của `VC-A` |
| 2 | Bảng kê chặng dự kiến có `K01`, `K02`; `NT-B` nhận `K01`, từ chối `K02` bị móp, có ảnh và lý do | `NT-B`: `K01`; `VC-A`: `K02`; `CH-A`: `K03` | `VC-A` mở hồ sơ tình trạng `K02`, chưa kết luận người gây hỏng |
| 3 | Điểm phát của `VC-A` nhận `K01` từ `NT-B`, đối chiếu và xác nhận | Điểm phát thuộc `VC-A` giữ `K01`; các kiện khác không đổi | Kết thúc nhận giữ chặng của `NT-B` đối với `K01`, không xóa chứng từ chặng |
| 4 | Người giao nhận `K01` qua biên bản nội bộ | `VC-A` vẫn là đơn vị giữ; người giao là người thực hiện được giao nhận giữ nội bộ | Chuẩn bị đúng số COD 450.000 đồng cho phần giao |
| 5 | Người nhận hợp lệ nhận `K01`, bằng chứng giao hàng khớp kiện; người giao thu 450.000 đồng | Người nhận đã nhận `K01`; `K02` và `K03` không đổi | Người giao còn nghĩa vụ nộp 450.000 đồng; `VD-7301` mới giao một phần |
| 6 | Điểm thu tiền kiểm đếm nhận 440.000 đồng, ghi chênh lệch 10.000 đồng | Không đổi bên giữ hàng | Ghi thực nhận 440.000 đồng; 10.000 đồng chưa được giải trình vẫn là khoản mở theo quy trình |
| 7 | Chủ hàng cho phép hoàn `K02`; chủ hàng tiếp nhận hoàn và ghi rõ tình trạng | Chủ hàng nhận lại `K02` | Kết thúc nhận giữ hoàn của `VC-A` cho `K02`; hồ sơ hỏng, phí và chênh COD vẫn theo dõi riêng |

Không cộng số tiền “thu” và “nộp” thành tổng COD đã nhận từ khách: 440.000 đồng là luân chuyển của chính khoản đã thu 450.000 đồng, không phải khoản thu mới. Tại bước 6, tổng khoản thu từ khách vẫn là 450.000 đồng; khoản đã được điểm thu tiền nhận là 440.000 đồng; phần còn mở là 10.000 đồng. Đó cũng chưa đồng nghĩa chủ hàng đã được chuyển trả 440.000 đồng.

### 9.3. Bộ kết quả nghiệp vụ phải xuất ra được

**Sổ theo dõi kiện sau bước 7:**

| Kiện | Kết quả vật lý gần nhất đã xác nhận | Kết quả dịch vụ | Ngoại lệ liên quan |
| --- | --- | --- | --- |
| `K01` | Người nhận đã nhận | Giao thành công cho phần kiện này | COD chưa hoàn tất toàn bộ chuỗi chuyển trả |
| `K02` | Chủ hàng đã nhận hoàn | Hoàn theo quyết định đã xác nhận | Hồ sơ hư hỏng còn trạng thái xử lý riêng |
| `K03` | Chưa được đơn vị vận chuyển tiếp nhận | Chưa thực hiện vận chuyển | Nhãn không khớp; cần sửa trước lần gửi mới |

**Bản ghi theo dõi COD:**

| Nội dung | Số tiền |
| --- | ---: |
| Được phép thu cho `K01` | 450.000 đồng |
| Đã thu thực tế | 450.000 đồng |
| Điểm thu tiền xác nhận thực nhận từ người giao | 440.000 đồng |
| Chênh lệch chờ xử lý | 10.000 đồng |
| Đã chuyển trả chủ hàng | Chưa có bằng chứng trong dữ kiện; không tự điền |

**Điều kiện chốt:** Không được đóng toàn bộ hồ sơ vận đơn như “mọi nghĩa vụ đã xong”. Phần hàng của `K01` đã hoàn thành; `K02` đã nhận hoàn nhưng ngoại lệ còn mở; `K03` chưa được nhận vận chuyển; COD cần tiếp tục xử lý. Việc doanh nghiệp muốn đóng vận đơn vận hành trong khi giữ sổ ngoại lệ và công nợ mở phải được định nghĩa rõ, không dùng một cờ đóng duy nhất để khóa mọi luồng.

### 9.4. Vì sao thiết kế như vậy?

1. **Bám kiện để tránh chuyển sai trách nhiệm:** bảng kê hai kiện không chứng minh nhà thầu nhận cả hai. Lưu kết quả từng kiện giúp không quy `K02` cho nhà thầu khi bên này đã từ chối.
2. **Tách pháp nhân và người thực hiện:** đổi từ điểm phát sang người giao là thay đổi nhận giữ nội bộ; không tự thay đầu mối dịch vụ đối với chủ hàng.
3. **Tách hàng và tiền:** người nhận đã nhận hàng là bằng chứng kết thúc phần giao của `K01`, không xóa 10.000 đồng chênh lệch hoặc tự xác nhận tiền đã về chủ hàng.
4. **Giữ ngoại lệ sau bàn giao:** việc chủ hàng nhận hoàn `K02` không tự là kết luận ai gây hư hỏng. Hồ sơ có thể cần ảnh, biên bản tại nhiều điểm và thỏa thuận xử lý.

### 9.5. Nhánh biên: người giao gửi lại sự kiện thu tiền

Thiết bị của người giao mất kết nối sau bước 5. Khi nối lại, sự kiện `THU-7301-K01-01` được gửi hai lần.

- Hệ thống nhận biết cùng mã sự kiện và cùng nội dung, chỉ ghi nhận một giao dịch thu 450.000 đồng.
- Bản sao không tạo khoản thu thứ hai, không làm tổng thu thành 900.000 đồng.
- Nếu cùng mã nhưng số tiền khác nhau, không âm thầm chọn bản đến sau; đánh dấu xung đột để người có thẩm quyền xử lý.
- Thời gian máy chủ nhận sự kiện có thể sau thời gian nhận nộp tiền. Hệ thống giữ cả hai mốc và kiểm tra chuỗi, không tự kết luận người giao nộp tiền trước khi thu chỉ dựa vào thứ tự đồng bộ.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả | Cách sửa trong yêu cầu nghiệp vụ |
| --- | --- | --- |
| Quét xuất kho là chấm dứt nhận giữ của kho | Kiện chưa được bên nhận kiểm đếm bị rơi vào khoảng trống | Tách thao tác quét với kết quả tiếp nhận; yêu cầu xác nhận và kết quả từng kiện |
| Nhận một phần nhưng đóng toàn bảng kê | Phần thiếu không có người xử lý; báo cáo nhận đủ sai | Bắt buộc đối chiếu nhận/từ chối/chưa đối chiếu; không đóng toàn bộ khi còn phần chưa rõ |
| Giao một kiện là hoàn tất cả vận đơn | Phần hàng còn lại biến mất khỏi nhiệm vụ vận hành | Kết quả cấp kiện/lần giao được tổng hợp có điều kiện lên vận đơn |
| Giao nhà thầu là hết nghĩa vụ với chủ hàng | Không ai đứng ra xử lý thông tin hoặc ngoại lệ dịch vụ | Tách bên giữ hàng theo chặng và bên cam kết dịch vụ theo hợp đồng |
| POD có chữ ký là bằng chứng đủ cho mọi nội dung | Không biết ký nhận kiện nào, ai ký và ngoại lệ gì | Ràng buộc chứng từ với danh sách kiện, vai trò người nhận và phạm vi xác nhận |
| Giao thành công thì đóng COD | Tiền chưa nộp, thiếu tiền hoặc chưa chuyển trả bị bỏ sót | Có chuỗi trạng thái và đối soát COD riêng, ghi số tiền thực nhận |
| Sự kiện đến sau ghi đè toàn bộ trạng thái | Đồng bộ muộn kéo ngược bên giữ và làm sai lịch sử | Tách thời điểm xảy ra/ghi nhận, kiểm tra quan hệ trước-sau và xử lý xung đột |
| Người đang giữ bị mặc định là người gây hỏng | Kết luận vượt quá bằng chứng và bỏ qua ngoại lệ lúc nhận | Ghi tình trạng tiếp nhận, giữ hồ sơ điều tra; không đồng nhất nhận giữ với kết luận bồi thường |

## Bài thực hành

### Bài 1. Hai kiện trong bảng kê, một kiện được nhận

Bảng kê `BG-21` có `A01`, `A02`. Bên giao quét cả hai. Bên nhận xác nhận `A01`, ghi từ chối `A02` vì nhãn khác bảng kê; `A02` vẫn ở khu chờ của bên giao.

**Yêu cầu:** Lập bảng bên giữ được xác nhận cho từng kiện, bằng chứng cần giữ và bước tiếp theo. Nêu rõ có được coi bảng kê đã bàn giao đủ hay không.

### Bài 2. Người nhận nhận hàng nhưng tiền chưa được đối soát

Người giao giao hợp lệ `B01`, thu COD 600.000 đồng. Điểm nhận nộp xác nhận 580.000 đồng và tạo biên bản chênh lệch. Chưa có dữ liệu chuyển trả chủ hàng.

**Yêu cầu:** Tách kết quả phần hàng, số thu thực tế, số nhận nộp, số chênh lệch và phần chưa biết. Chỉ rõ nghĩa vụ nào không thể bị đóng bằng trạng thái giao hàng.

### Bài 3. Dữ liệu đến sai thứ tự

Hệ thống nhận sự kiện kho đích nhận `C01` trước, sau đó mới nhận biên bản nhà thầu tiếp nhận `C01` tại kho xuất do thiết bị mất mạng. Hai biên bản có mã riêng và bằng chứng khớp chuỗi, nhưng cần xác minh các mốc thời gian.

**Yêu cầu:** Đề xuất cách hiển thị trạng thái trong lúc xác minh; liệt kê dữ liệu cần đối chiếu trước khi công nhận lại chuỗi. Không dùng thứ tự nhận dữ liệu làm thứ tự nhận giữ.

### Bài 4. Thiết kế điều kiện đóng sau một lần giao một phần

Đơn `DH-91` có vận đơn `VD-91`, gồm `D01` và `D02`. Thỏa thuận cho phép giao một phần; COD đã phân bổ được duyệt là 320.000 đồng cho `D01`, 180.000 đồng cho `D02`. Bằng chứng `POD-91-1` xác nhận người nhận hợp lệ đã nhận riêng `D01`; giao dịch `THU-91-1` ghi đã thu 320.000 đồng. `D02` giao thất bại và đã được điểm phát nhận lại hợp lệ qua `BG-91-R`. Điểm thu tiền xác nhận nhận nộp 310.000 đồng. Thiết bị gửi lại cùng `THU-91-1` với nội dung không đổi; chưa có chứng từ chuyển trả chủ hàng.

**Yêu cầu:** Thiết kế bảng kết quả cho từng kiện và bảng COD; viết ba tiêu chí Given–When–Then cho nhận lại `D02`, xử lý bản sao `THU-91-1` và yêu cầu đóng toàn bộ hồ sơ. Mỗi tiêu chí cần nêu kết quả được phép ghi, phần phải giữ mở và bằng chứng liên quan. Không tự bổ sung quyết định giao lại hoặc hoàn `D02` khi dữ kiện chưa có.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1:** `A01` đã chuyển nhận giữ cho bên nhận theo biên bản hợp lệ; `A02` vẫn ở bên giao trong dữ kiện đã cho. Giữ bản ghi quét, kết quả tiếp nhận/từ chối, lý do nhãn không khớp và bằng chứng vị trí/tình trạng. Bên giao phải xử lý nhãn và tổ chức lần bàn giao mới khi đủ điều kiện. Không coi bảng kê đã bàn giao đủ vì mới một trong hai kiện được chấp nhận.

2. **Bài 2:** Phần giao `B01` đã thành công. Đã thu 600.000 đồng, đã được điểm nhận nộp xác nhận 580.000 đồng, còn chênh 20.000 đồng; không có căn cứ điền số đã chuyển trả chủ hàng. Không cộng thu và nộp thành 1.180.000 đồng vì đây là cùng một dòng tiền ở hai điểm giữ. Phần chênh lệch, đối soát và chuyển trả phải được quản lý độc lập với hoàn tất giao kiện.

3. **Bài 3:** Giữ kết quả đã xác nhận và gắn cảnh báo chuỗi chờ xác minh thay vì kéo `C01` về kho xuất. Đối chiếu mã kiện, mã sự kiện, bên giao/nhận, chặng, thời điểm xảy ra và ghi nhận, người xác nhận, bằng chứng niêm phong/tình trạng và tính hợp lệ của thứ tự bàn giao. Sau xác minh mới hoàn thiện chuỗi bằng thao tác có dấu vết; không xóa biên bản gốc hoặc kết luận lỗi chỉ từ thứ tự đồng bộ.

4. **Bài 4:** Kết quả phải phân biệt phần đã giao, phần còn phải xử lý và chuỗi tiền chưa kết thúc:

   | Kiện | Kết quả và bằng chứng | Việc còn mở |
   | --- | --- | --- |
   | `D01` | Người nhận hợp lệ đã nhận, `POD-91-1` | Theo dõi COD riêng; không suy đã chuyển trả tiền |
   | `D02` | Lần giao thất bại; điểm phát đã nhận lại qua `BG-91-R` | Chờ quyết định giao lại/hoàn, không tự đặt kết quả cuối |

   | Chỉ tiêu COD | Kết quả theo dữ kiện |
   | --- | ---: |
   | Phân bổ được phép thu cho `D01` | 320.000 đồng |
   | Phân bổ cho `D02`, chưa có giao dịch thu | 180.000 đồng |
   | Đã thu thực tế qua `THU-91-1`, kể cả sau khi nhận bản sao | 320.000 đồng |
   | Điểm thu tiền đã xác nhận nhận nộp | 310.000 đồng |
   | Chênh lệch chờ xử lý | 10.000 đồng |
   | Đã chuyển trả chủ hàng | Chưa xác định, thiếu chứng từ |

   Không cộng khoản dự kiến với khoản đã thu, không coi số nhận nộp là khoản thu mới và không tăng tiền khi nhận bản sao.

   | Given | When | Then |
   | --- | --- | --- |
   | `D02` giao thất bại, người giao đang được xác nhận giữ; điểm phát có quyền nhận lại | Điểm phát kiểm đếm và xác nhận đúng `D02` qua `BG-91-R` | Chuyển nhận giữ cho điểm phát; kết thúc phần giữ của người giao cho lần bàn giao này, không xóa lần giao thất bại; giữ công việc chờ quyết định giao lại/hoàn |
   | `THU-91-1` đã ghi nhận thu 320.000 đồng | Nhận lại cùng mã và nội dung không đổi | Nhận biết bản sao, vẫn chỉ một khoản thu 320.000 đồng; lưu dấu tiếp nhận phù hợp, không đóng chênh lệch nhận nộp 10.000 đồng |
   | `D01` đã giao, `D02` còn ở điểm phát, COD chưa đối soát đủ và chưa có chứng từ chuyển trả | Có yêu cầu đóng hồ sơ theo nghĩa hoàn tất mọi nghĩa vụ | Không cho chốt hoàn tất toàn bộ; nêu rõ phần hàng, tiền và chứng từ còn mở cùng người xử lý; chỉ cho đóng riêng phần giao `D01` nếu quy trình cho phép |

   Ba tiêu chí tách ba sự kiện khác bản chất, nên một thao tác nhận lại kiện hay nhận bản sao thu tiền không thể đóng thay nghĩa vụ khác. Việc giao lại hoặc hoàn `D02` phải có quyết định hợp lệ sau đó.

</details>

## 10. Câu hỏi cần chốt với đơn vị vận hành

Trước khi triển khai quy tắc, người phân tích cần thu được câu trả lời cụ thể cho những câu hỏi sau:

- Bên nào được phép nhận giữ ở từng điểm; ai có thể đại diện xác nhận?
- Trong dịch vụ này, xác nhận tiếp nhận cần chữ ký, quét hai phía, kiểm đếm hay cơ chế khác?
- Điều kiện nhận có kiểm tra nội dung kiện hay chỉ vỏ ngoài và niêm phong? Phần không kiểm được ghi thế nào?
- Bảng kê có cho phép nhận một phần không? Ai xử lý phần thiếu và phần bị từ chối?
- Khi không có mạng, bằng chứng nào được giữ, ai xác minh và khoảng chờ được hiển thị ra sao?
- Kết quả giao một phần có được chấp nhận không; COD cho từng phần được quyết định ở đâu?
- Một lần giao thất bại kết thúc công việc nào và mở nghĩa vụ nhận lại kiện ở điểm nào?
- Ai có quyền sửa sai bàn giao; lịch sử và bằng chứng gốc được bảo toàn bằng cách nào?
- Khi nhận hoàn, chủ hàng xác nhận những gì; hồ sơ hư hỏng hoặc chênh lệch có được tiếp tục mở không?
- Điều kiện đóng phần vận hành, tiền và ngoại lệ có độc lập không? Báo cáo cần phân biệt những kết quả nào?

## Câu hỏi tự kiểm tra

1. Vì sao bên giữ được xác nhận gần nhất và bên cam kết dịch vụ với chủ hàng có thể không phải cùng một tổ chức?
2. Khi nhân viên đã quét xuất cả bảng kê nhưng bên nhận chưa kiểm đếm, có thể kết luận đã kết thúc nhận giữ của bên giao không? Cần phân biệt thông tin nào?
3. Một POD hợp lệ ghi nhận một trong ba kiện cho phép kết luận gì ở cấp kiện, vận đơn và COD?
4. Vì sao thời điểm hệ thống nhận dữ liệu không được dùng một mình để xác định thứ tự chuyển nhận giữ?
5. Chủ hàng đã nhận lại một kiện hoàn có tự làm kết thúc hồ sơ hư hỏng và nghĩa vụ lưu bằng chứng không?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–5</summary>

1. Nhà thầu có thể tiếp nhận giữ kiện cho một chặng trong khi đơn vị ký cam kết dịch vụ vẫn là đầu mối với chủ hàng theo thỏa thuận. Cần tách lớp nhận giữ và lớp cung cấp dịch vụ, vì chuyển vật lý không tự thay đổi toàn bộ quan hệ dịch vụ.
2. Chưa thể kết luận đã bàn giao hợp lệ chỉ từ quét xuất. Cần tách thao tác bên giao, việc hàng đã di chuyển thực tế và kết quả bên nhận chấp nhận; nếu hàng đã đi nhưng thiếu bằng chứng, mở ngoại lệ chờ xác minh với người xử lý rõ ràng.
3. Có thể xác nhận kết quả giao của đúng kiện và đúng phạm vi POD đã được chấp nhận. Hai kiện còn lại phải được theo dõi riêng, vận đơn chưa mặc nhiên giao đủ; COD chỉ ghi nhận khi có giao dịch và bằng chứng thu/nhận tiền theo quy tắc, không suy từ POD.
4. Thiết bị mất mạng có thể gửi một sự kiện cũ sau sự kiện mới hơn về nghiệp vụ. Cần đối chiếu thời điểm xảy ra, bằng chứng, bên giao/nhận và quan hệ các chặng; dùng thứ tự máy chủ nhận dữ liệu sẽ có nguy cơ kéo ngược bên giữ hoặc xóa lịch sử đúng.
5. Không. Nhận hoàn kết thúc phần nhận giữ của bên bàn giao đối với kiện được chủ hàng chấp nhận, nhưng hồ sơ hư hỏng, phí, COD và chứng từ có điều kiện đóng riêng. Giữ bằng chứng là cần thiết để tiếp tục xác minh nguyên nhân, không phải căn cứ mặc định quy lỗi cho bên vừa giữ kiện.

</details>

## Checklist nghiệm thu

- [ ] Quy tắc nêu rõ đối tượng cấp kiện hoặc khoản tiền, không dùng một trạng thái vận đơn để đại diện mọi nghĩa vụ.
- [ ] Từng điểm bàn giao có bên giao, bên nhận, đại diện hợp lệ và điều kiện chấp nhận kiểm chứng được.
- [ ] Thao tác quét và bảng kê dự kiến được phân biệt với bằng chứng tiếp nhận thực tế.
- [ ] Bảng kê nhận một phần tách được kiện chấp nhận, từ chối và chưa đối chiếu; từng ngoại lệ có người xử lý.
- [ ] Nhận giữ vật lý, công việc nội bộ và đầu mối cung cấp dịch vụ không bị gộp thành một trường trách nhiệm.
- [ ] POD liên kết đúng kiện, lần giao, người nhận và phạm vi xác nhận; không tự đóng phần chưa giao.
- [ ] COD phân biệt số được phép thu, thu thực tế, nhận nộp, chênh lệch và chuyển trả; phép tính không cộng trùng dòng tiền.
- [ ] Quét hoặc giao dịch gửi lại không tạo nhận giữ hay thu tiền lần thứ hai; dữ liệu xung đột có quy trình xử lý.
- [ ] Đồng bộ muộn bảo toàn mốc xảy ra, mốc nhận dữ liệu và bằng chứng; không ghi đè chỉ theo thứ tự đến.
- [ ] Quy trình điều chỉnh, nhận hoàn và đóng hồ sơ giữ lại lịch sử cùng các nghĩa vụ chưa kết thúc.

## 11. Ghi nhớ

Ranh giới trách nhiệm tốt không nằm ở một tên trạng thái chung mà ở **đối tượng + bên giao/nhận + điều kiện chấp nhận + bằng chứng + quy tắc hiệu lực**. Xác định chuyển nhận giữ ở cấp kiện, giữ riêng nghĩa vụ dịch vụ và chuỗi COD, đồng thời luôn giao người xử lý cho phần chưa xác minh. Chỉ như vậy hệ thống mới trả lời được “ai phải làm gì tiếp theo” mà không đánh đồng nhận giữ với quyền sở hữu, kết luận bồi thường hoặc hoàn tất mọi nghĩa vụ.

## Tài liệu tham khảo

Các nguồn dưới đây hỗ trợ cách phân tích dữ liệu và khả năng truy vết. Ma trận, quy tắc nhận giữ và chính sách COD trong bài là thiết kế minh họa; các tài liệu này không thay thế hợp đồng hoặc tự quyết định trách nhiệm pháp lý của từng bên.

1. [GS1: EPCIS Standard, Release 2.0](https://ref.gs1.org/standards/epcis/2.0.0/): tra cứu các thành phần sự kiện, thời điểm xảy ra/ghi nhận, địa điểm và cơ chế khai báo lỗi để giữ khả năng truy vết khi dữ liệu đến muộn hoặc cần sửa sai.
2. [GS1: EPCIS and CBV Implementation Guideline 2.0, mục 5.2](https://ref.gs1.org/guidelines/epcis-cbv/2.0.0/): đối chiếu sự khác nhau giữa bên sở hữu, bên giữ vật lý và địa điểm khi mô tả điểm đầu/điểm cuối của chuyển giao; không suy quyền sở hữu từ việc nhận giữ.
3. [UNECE: White Paper on Integrated Track and Trace for Multimodal Transportation, ECE/TRADE/466](https://unece.org/trade/publications/white-paper-integrated-track-and-trace-multimodal-transportation-ecetrade466): tham khảo liên kết nhận diện và thông tin theo dõi hàng qua nhiều hợp đồng/chặng vận chuyển để bảo toàn tính liên tục của chuỗi bàn giao.
