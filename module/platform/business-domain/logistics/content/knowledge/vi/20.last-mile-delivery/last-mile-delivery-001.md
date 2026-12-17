# Mở lần giao và ghi nhận thời điểm bắt đầu tiếp cận người nhận

> **Trọng tâm bài học:** Xác định ranh giới mở một lần giao bằng hành động tiếp cận thực tế, đúng người và đúng phạm vi kiện, thay vì dùng mốc nhận tuyến hay đồng bộ dữ liệu. **Nguyên tắc cốt lõi:** Giữ riêng thời điểm xảy ra, thời điểm máy chủ nhận và thời điểm chấp nhận; một lần giao không được nhân đôi hoặc bị mở lại bởi quét trùng, gửi lại hay cập nhật đến muộn.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt đơn hàng, kiện hàng, vận đơn và lần giao khi xác định phạm vi mở lần giao.
2. Xác định hành động đủ điều kiện bắt đầu tiếp cận và kiểm tra quyền phân công, căn cứ nhận bàn giao hàng.
3. Thiết kế bộ dữ liệu mở lần giao có định danh ổn định, phạm vi kiện và các mốc thời gian tách biệt.
4. Xử lý yêu cầu trùng, mất kết nối, dữ liệu đến sai thứ tự và xung đột phân công mà không làm sai lịch sử.
5. Kiểm chứng kết quả giao một phần bằng nhật ký quét mã, POD và bảng kê COD, không suy diễn giao đủ hoặc đã đối soát.
6. Viết quy tắc nghiệp vụ và tiêu chí nghiệm thu kiểm tra được cho thao tác mở lần giao.

## 1. Vì sao cần một mốc bắt đầu lần giao riêng?

Một nhân viên đã nhận tuyến không có nghĩa là đã tiếp cận mọi người nhận trên tuyến. Xe đến khu vực cũng không có nghĩa là đã gọi điện, đến điểm hẹn hoặc thực hiện một hành động giao hàng cụ thể. Nếu hệ thống dùng thời điểm xuất kho, nhận tuyến hay đồng bộ ứng dụng làm thời điểm bắt đầu tiếp cận, báo cáo thời gian phục vụ tại điểm giao sẽ sai và việc kiểm tra khiếu nại trở nên khó khăn.

**Mở lần giao** là ghi nhận một đợt thực hiện giao cụ thể đối với hàng hóa thuộc phạm vi được phép giao. **Thời điểm bắt đầu tiếp cận** là thời điểm nhân viên thực sự bắt đầu hành động nghiệp vụ tiếp cận người nhận trong đợt đó, theo quy tắc mà doanh nghiệp đã thống nhất.

Hai khái niệm này liên quan nhưng không đồng nhất với thời điểm bản ghi được tạo trên máy chủ. Khi mất kết nối, nhân viên có thể bắt đầu tiếp cận lúc 09:02, lưu sự kiện trên thiết bị và đến 09:11 máy chủ mới nhận được. Sự kiện không được tự động chuyển thành “bắt đầu tiếp cận lúc 09:11”.

Bài học tập trung vào điểm chuyển từ **đã được giao nhiệm vụ giao hàng** sang **đang thực hiện lần giao**, gồm điều kiện mở, dữ liệu cần ghi, trách nhiệm bàn giao, xử lý ngoại lệ và tiêu chí nghiệm thu. Các quy tắc dưới đây là mô hình minh họa cho hàng hóa thông thường; doanh nghiệp phải xác nhận chính sách cụ thể trước khi áp dụng.

## 2. Xác định đúng đối tượng đang thay đổi

| Đối tượng | Ý nghĩa trong nghiệp vụ | Điều không được suy ra khi mở lần giao |
|---|---|---|
| Đơn hàng | Yêu cầu mua bán hoặc yêu cầu thực hiện dịch vụ của khách hàng | Toàn bộ đơn đã giao hoặc mọi hàng trong đơn đều đang được tiếp cận |
| Kiện hàng | Đơn vị đóng gói vật lý có mã để nhận diện, quét và bàn giao | Kiện đã đến tay người nhận chỉ vì nhân viên bấm bắt đầu |
| Vận đơn | Hồ sơ vận chuyển nhận diện phạm vi hàng hóa và nghĩa vụ giao nhận | Mọi kiện thuộc vận đơn cùng có một kết quả giao |
| Lần giao | Một đợt thực hiện giao có định danh, người thực hiện, phạm vi và thời điểm riêng | Mỗi cuộc gọi, mỗi lần quét hay mỗi lần gửi lại dữ liệu là một lần giao mới |

Một đơn hàng có thể được chia thành nhiều vận đơn. Một vận đơn có thể gồm nhiều kiện. Một vận đơn có thể cần nhiều lần giao nếu lần trước đã kết thúc nhưng chưa giao hết. Quan hệ thực tế giữa các đối tượng phải được mô tả theo mô hình vận hành, không suy ra chỉ từ tên trường trên màn hình.

### 2.1. Quy ước phạm vi cho ví dụ trong bài

Bài học sử dụng quy ước sau để tránh nhập nhằng:

- Một lần giao gắn với một vận đơn, một phiên bản điểm giao và danh sách kiện được phép thực hiện trong lần đó.
- Các vận đơn cùng điểm dừng có thể có chung `stop_visit_id` để tổ chức tuyến, nhưng vẫn có `attempt_id` riêng.
- Danh sách kiện tham gia được chụp lại tại lúc mở. Không tự thêm kiện vừa được điều chuyển vào danh sách sau khi lần giao đã mở.
- Một vận đơn chỉ có tối đa một lần giao đang hoạt động cho cùng nghĩa vụ giao tại thời điểm đó. Khi cần xử lý song song theo từng nhóm kiện, phải tách phạm vi nghiệp vụ rõ ràng trước, không chỉ bỏ chặn kiểm tra trùng.
- Số lần giao được tính từ các lần giao nghiệp vụ hợp lệ. Bản ghi bị hủy do thao tác nhầm, sự kiện bị từ chối và lần đồng bộ lại không tự làm tăng số lần giao thất bại.

Không nên dùng `đơn hàng + ngày giao` làm định danh lần giao: cùng một ngày có thể có hai đợt giao khác nhau, còn một lần giao có thể kéo qua thời điểm chuyển ngày.

## 3. Chọn sự kiện nào làm mốc bắt đầu tiếp cận?

BA cần làm rõ câu hỏi: **Hành động thực tế nào đủ điều kiện để nói nhân viên đã bắt đầu tiếp cận người nhận trong lần giao này?**

Ví dụ, doanh nghiệp quy định mốc bắt đầu là thời điểm nhân viên chủ động thực hiện hành động đầu tiên để giao tại điểm đã phân công: gọi người nhận khi chuẩn bị giao tại điểm đó, đến quầy tiếp nhận hoặc đến địa chỉ để tìm người nhận. Cuộc gọi xác nhận lịch vào đầu ca không thuộc quy tắc này.

Điều quan trọng là chọn một nghĩa nhất quán, hướng dẫn nhân viên và lưu loại hành động làm căn cứ. Không nên để mỗi nhân viên tự hiểu “bắt đầu” theo cách khác nhau.

| Tình huống quan sát được | Cách xử lý theo chính sách minh họa |
|---|---|
| Nhân viên nhận tuyến lúc đầu ca | Chưa mở lần giao cho toàn bộ vận đơn |
| Xe đi vào khu vực gần điểm giao | Chỉ là tín hiệu hỗ trợ, chưa tự động xác nhận tiếp cận |
| Nhân viên gọi xác nhận lịch giao vào buổi chiều | Ghi nhận liên hệ trước giao, chưa phải bắt đầu lần giao buổi chiều |
| Nhân viên bắt đầu gọi người nhận để thực hiện giao tại điểm hiện tại | Có thể mở lần giao và lấy thời điểm bắt đầu cuộc gọi làm mốc tiếp cận |
| Nhân viên đến quầy giao nhận của tòa nhà và bắt đầu yêu cầu gặp người nhận | Có thể mở lần giao với loại hành động “tiếp cận trực tiếp” |
| Nhân viên chỉ mở màn hình chi tiết vận đơn | Không đủ căn cứ xác nhận bắt đầu tiếp cận |
| Nhân viên bấm “Bắt đầu” nhưng sau đó xác nhận bấm nhầm | Xử lý hủy bản ghi theo thẩm quyền, không ghi thành giao thất bại |

Nếu hệ thống có bước chuẩn bị trước khi thực hiện, nên dùng trạng thái **chờ bắt đầu** hoặc bản ghi chuẩn bị riêng. Việc giữ chỗ dữ liệu trước không được âm thầm tạo mốc thời gian phục vụ thật.

### 3.1. Không đánh đồng bắt đầu tiếp cận với liên hệ thành công

Mở lần giao có thể diễn ra trước khi người nhận nghe máy hoặc trước khi nhân viên tìm thấy người nhận. Vì vậy:

- Không nghe máy không làm mất sự kiện bắt đầu đã xảy ra.
- Nghe máy không chứng minh đã giao hàng.
- Đã đến địa chỉ không chứng minh người nhận có mặt.
- Chưa giao được ngay không mặc nhiên là một lần giao thất bại. Phải có bước kết thúc và lý do phù hợp.

## 4. Điều kiện trước khi mở lần giao

Các điều kiện phải kiểm tra theo dữ liệu hiện có và quyền thực hiện, không chỉ theo việc nút “Bắt đầu” có hiện trên giao diện hay không.

### 4.1. Phân công và trách nhiệm hàng hóa

1. Nhân viên được phân công hợp lệ cho vận đơn hoặc phạm vi kiện cần giao.
2. Phân công chưa bị thay thế, thu hồi hoặc hủy theo thông tin có hiệu lực.
3. Các kiện được chọn thuộc danh sách được phép giao và chưa có kết quả cuối cùng loại chúng khỏi phạm vi này.
4. Có căn cứ nhân viên đã nhận trách nhiệm đối với hàng: nhật ký quét nhận, bảng kê bàn giao hoặc xác nhận bàn giao hợp lệ khác theo chính sách.
5. Không có lần giao đang hoạt động khác gây chồng lấn nghĩa vụ giao.

**Mở lần giao không thay thế việc bàn giao hàng.** Nếu nhật ký chỉ thể hiện kiện đang do kho giữ, việc nhân viên bấm bắt đầu không được tự đổi người giữ hàng. Hệ thống cần báo thiếu căn cứ nhận hàng hoặc đưa vào luồng xử lý ngoại lệ có người chịu trách nhiệm.

Nếu hàng đi theo một nhóm nhân viên, cần xác định người chịu trách nhiệm nghiệp vụ và người trực tiếp thao tác. Hai vai trò có thể khác nhau nhưng phải truy vết được.

### 4.2. Điều kiện tại điểm giao

- Điểm giao và thông tin liên hệ sử dụng đúng phiên bản được cho phép.
- Vận đơn không bị giữ giao, yêu cầu thu hồi hoặc hủy giao đã có hiệu lực mà nhân viên đã biết.
- Các thay đổi quan trọng như đổi người nhận, đổi điểm giao hoặc thay đổi khoản cần thu phải theo quy trình được phép, không sửa ngầm khi bấm bắt đầu.
- Có đủ dữ liệu tối thiểu để nhận diện phạm vi và ghi nhận thời điểm. Nếu được phép làm việc ngoại tuyến, ứng dụng phải có bản phân công và quy tắc ngoại tuyến còn hiệu lực.

Trạng thái “đang đi giao” của vận đơn thường chỉ có nghĩa hàng đã vào tuyến. Nó không phải bằng chứng nhân viên đã bắt đầu tiếp cận người nhận.

## 5. Luồng nghiệp vụ từ thao tác đến xác nhận

### 5.1. Luồng thông thường

1. **Chọn đúng nhiệm vụ giao.** Nhân viên mở điểm giao, kiểm tra vận đơn và danh sách kiện. Nếu có nhiều vận đơn tại cùng địa chỉ, màn hình phải cho thấy rõ phạm vi đang thao tác.
2. **Đối chiếu hàng đang chịu trách nhiệm.** Quét mã hoặc chọn từ danh sách nhận bàn giao theo quy định. Việc quét nhận diện không tự chứng minh hành động tiếp cận đã xảy ra.
3. **Thực hiện hành động tiếp cận đầu tiên.** Ví dụ bắt đầu gọi để giao tại điểm hoặc tiếp cận trực tiếp người nhận.
4. **Ghi sự kiện bắt đầu.** Tạo định danh lần giao và sự kiện ổn định, lưu thời điểm xảy ra, người thao tác, loại tiếp cận và phạm vi kiện.
5. **Kiểm tra quy tắc mở.** Hệ thống xác thực phân công, trạng thái hiện tại, xung đột và phạm vi hàng. Nếu ngoại tuyến, thực hiện kiểm tra cục bộ trong giới hạn được phép và chờ xác nhận trung tâm.
6. **Trả kết quả rõ ràng.** Phân biệt “đã được máy chủ chấp nhận”, “đã lưu trên thiết bị, chờ đồng bộ” và “cần xử lý ngoại lệ”.
7. **Tiếp tục ghi nhận diễn biến.** Liên hệ thành công, yêu cầu chờ, hẹn lại hoặc kết quả giao được ghi tiếp theo quy trình tương ứng. Không tạo một lần giao mới cho mỗi diễn biến.

### 5.2. Mô hình trạng thái tối thiểu

```mermaid
flowchart TD
    A["Nhiệm vụ đã phân công"] --> B["Tiếp cận thực tế và gửi START_APPROACH"]
    B --> C{"Đủ quyền, bàn giao và không chồng lấn?"}
    C -->|"Không đủ hoặc xung đột"| D["Từ chối hoặc chờ xác minh; giữ dấu vết"]
    C -->|"Đủ và được chấp nhận"| E["Lần giao đang hoạt động"]
    E --> F["Kết thúc: giao đủ"]
    E --> G["Kết thúc: giao một phần"]
    E --> H["Kết thúc: chưa giao được, có lý do"]
    E -->|"Mở nhầm, có phê duyệt"| I["Hủy bản ghi; giữ lịch sử"]
    G --> J["Xử lý kiện còn lại; đợt sau mở lần mới nếu hợp lệ"]
```

Các nhánh sau nút “Lần giao đang hoạt động” thể hiện trạng thái **của lần giao**, không phải sơ đồ trạng thái đầy đủ của vận đơn hoặc kiện; phần trước đó mô tả kiểm tra mở. Một lần giao kết thúc bằng giao một phần vẫn có thể để lại các kiện chưa giao thuộc nghĩa vụ tiếp tục xử lý.

Trạng thái xử lý dữ liệu như `chờ đồng bộ`, `chờ xác minh` hoặc `bị từ chối` cần thể hiện riêng. “Đang chờ đồng bộ” không phải một kết quả giao hàng.

## 6. Dữ liệu và chứng cứ cần giữ

### 6.1. Bộ dữ liệu tối thiểu

| Nhóm | Dữ liệu gợi ý | Mục đích nghiệp vụ |
|---|---|---|
| Định danh | `attempt_id`, `event_id`, `waybill_id` | Phân biệt lần giao và sự kiện, chống tạo trùng khi gửi lại |
| Phạm vi | Danh sách `parcel_id`, phiên bản điểm giao | Biết hàng nào thực sự tham gia lần giao |
| Phân công | Mã phân công, phiên bản phân công, người chịu trách nhiệm | Xác định quyền và trách nhiệm tại thời điểm bắt đầu |
| Người thực hiện | Nhân viên thao tác, thiết bị hoặc phiên ứng dụng | Điều tra thao tác nhầm, tài khoản dùng sai và tranh chấp |
| Thời gian | Thời điểm xảy ra, múi giờ/độ lệch, thời điểm máy chủ nhận | Tách sự thật nghiệp vụ khỏi độ trễ truyền dữ liệu |
| Căn cứ bắt đầu | Gọi điện để giao, tiếp cận trực tiếp hoặc loại được phép khác | Giải thích vì sao mốc bắt đầu được ghi nhận |
| Tham chiếu bàn giao | Sự kiện quét nhận hoặc bảng kê giao hàng cho nhân viên | Kiểm tra nhân viên có quyền chịu trách nhiệm với kiện |
| Bối cảnh đồng bộ | Trực tuyến/ngoại tuyến, thứ tự sự kiện cục bộ, phiên bản quy tắc | Xử lý cập nhật muộn và sai thứ tự |
| Kiểm soát | Kết quả chấp nhận, lý do từ chối, tham chiếu điều chỉnh | Giữ dấu vết kiểm tra thay vì sửa mất lịch sử |

Không bắt buộc thu thập mọi dữ liệu kỹ thuật cho mọi ca giao. BA phải gắn từng trường với nhu cầu vận hành hoặc kiểm soát thực tế.

### 6.2. Nhiều mốc thời gian nhưng chỉ một nghĩa cho mỗi mốc

- `approach_started_at`: khi hành động tiếp cận thực sự bắt đầu.
- `server_received_at`: khi máy chủ nhận sự kiện.
- `accepted_at`: khi sự kiện được chấp nhận theo quy tắc nghiệp vụ.
- Thời điểm tạo bản ghi kỹ thuật hoặc giữ chỗ, nếu có: không dùng thay `approach_started_at`.

Phải quy định nguồn đồng hồ, cách thể hiện múi giờ và cách phát hiện sai lệch. Nếu đồng hồ thiết bị đáng ngờ, giữ cả thời gian thiết bị gửi và thời gian máy chủ nhận, gắn cờ cần xác minh. Không tự sửa mọi sự kiện ngoại tuyến thành thời gian đồng bộ để làm sạch báo cáo.

Ví dụ doanh nghiệp có thể đặt ngưỡng cảnh báo chênh lệch đồng hồ. Giá trị ngưỡng phải được xác nhận theo điều kiện thiết bị và tuyến thực tế; bài học không coi một số phút cụ thể là chuẩn chung.

### 6.3. Chứng cứ nào chứng minh điều gì?

| Nguồn | Có thể hỗ trợ xác minh | Không đủ để khẳng định riêng lẻ |
|---|---|---|
| Nhật ký quét nhận từ kho | Kiện đã được ghi nhận bàn giao cho nhân viên | Người nhận đã được tiếp cận |
| Sự kiện bắt đầu có người thao tác và thời gian | Nhân viên đã khai báo bắt đầu hành động giao | Người nhận đã nghe máy hay nhận hàng |
| Nhật ký liên hệ phù hợp | Có hành động liên hệ trong đợt giao | Đã giao đúng số kiện, đã thu đúng tiền |
| Vị trí tại thời điểm bắt đầu, nếu được phép thu thập | Hỗ trợ kiểm tra nhân viên ở khu vực phù hợp | Chắc chắn đã gặp đúng người nhận |
| Bằng chứng giao hàng (POD) | Hỗ trợ xác nhận bàn giao kết quả theo phạm vi, người nhận và thời gian | Tiền COD đã được nộp đủ về đơn vị vận chuyển |
| Bảng kê COD và đối soát | Khoản phải thu, khai báo đã thu, nộp tiền và chênh lệch | Thời điểm bắt đầu tiếp cận nếu không có sự kiện tương ứng |

Dữ liệu liên hệ, vị trí và hình ảnh phải được giới hạn theo mục đích. Không yêu cầu ghi âm cuộc gọi hoặc chụp thông tin riêng của người nhận chỉ để chứng minh đã bấm bắt đầu.

## 7. Quy tắc chống trùng và cập nhật sai thứ tự

### 7.1. Bấm hai lần, quét hai lần, gửi lại nhiều lần

Phải phân biệt **trùng sự kiện** với **trùng ý định nghiệp vụ**:

- Cùng `event_id` được gửi lại: trả kết quả đã xử lý, không tạo lần giao mới và không thay thời điểm ban đầu.
- Hai `event_id` khác nhau nhưng cùng yêu cầu bắt đầu cho một lần giao đang hoạt động: phát hiện xung đột hoặc trả về lần giao hiện có; không chỉ dựa vào khóa chống trùng kỹ thuật.
- Quét cùng mã kiện hai lần trong bước xác nhận danh sách: danh sách vẫn có một kiện, không nhân đôi số lượng hay nghĩa vụ COD.
- Hai nhân viên đồng thời mở cùng phạm vi: chỉ phân công có hiệu lực được chấp nhận; xung đột còn lại phải được hiển thị để xử lý.

Cần có kiểm soát tại nơi quyết định trạng thái chung, không chỉ khóa nút trên một thiết bị. Khi phản hồi bị mất, nhân viên phải có cách xem kết quả của yêu cầu cũ trước khi thử tạo lần giao khác.

### 7.2. Sự kiện kết quả đến trước sự kiện bắt đầu

Ứng dụng ngoại tuyến có thể tạo sự kiện theo thứ tự đúng nhưng truyền lên không đúng thứ tự. Ví dụ máy chủ nhận kết quả giao lúc 09:11:01 và sự kiện bắt đầu lúc 09:11:04, trong khi thời gian xảy ra lần lượt là 09:08 và 09:02.

Hệ thống cần dựa vào liên kết lần giao, quan hệ trước sau và thời gian xảy ra để kiểm tra. Một cách xử lý là giữ kết quả ở trạng thái chờ sự kiện tiền đề rồi hoàn tất khi đã xác minh đủ. Không được:

- Tự dựng thời điểm bắt đầu bằng thời điểm nhận kết quả.
- Đánh dấu giao thất bại chỉ vì sự kiện bắt đầu đến muộn.
- Cho sự kiện bắt đầu đến muộn kéo một lần giao đã kết thúc trở lại “đang hoạt động”.

Nếu thời gian xảy ra cho thấy kết quả có trước bắt đầu, hoặc thứ tự và phân công mâu thuẫn, chuyển sang ngoại lệ để xác minh. Có thể giữ lịch sử gốc và bổ sung bản điều chỉnh được phê duyệt; không xóa dấu vết để ép chuỗi sự kiện trông hợp lệ.

### 7.3. Sự kiện từ phiên bản phân công cũ

Khi nhân viên A mất mạng, điều phối có thể đã chuyển nhiệm vụ cho B. Một sự kiện ngoại tuyến của A không được chấp nhận chỉ vì thời gian trên thiết bị có vẻ sớm hơn.

BA phải xác định: thời điểm chuyển trách nhiệm thực tế, căn cứ bàn giao hàng, quyền làm ngoại tuyến và cách giải quyết xung đột. Trong lúc chưa rõ, ghi nhận sự kiện để kiểm tra nhưng không cho hai lần giao đồng thời được coi là hợp lệ. Thời gian thiết bị không phải quyền ưu tiên tuyệt đối.

## 8. Ngoại lệ cần thiết kế trước

| Ngoại lệ | Cách xử lý cần thể hiện | Điều cần tránh |
|---|---|---|
| Thiếu một kiện trước khi bắt đầu | Chặn hoặc cho chọn phần kiện đủ điều kiện nếu chính sách cho phép; ghi rõ kiện thiếu và trách nhiệm xử lý | Mở đủ danh sách rồi mặc định mọi kiện cùng đi giao |
| Bấm bắt đầu quá sớm | Cho báo sai và xử lý điều chỉnh/hủy có lý do, dấu vết và thẩm quyền | Ghi thành người nhận vắng mặt để đóng lần giao |
| Người nhận không nghe máy | Ghi diễn biến trong lần đang hoạt động; chỉ kết thúc theo quy tắc số lần liên hệ/thời gian chờ đã thống nhất | Tự mở thêm một lần giao cho mỗi cuộc gọi |
| Người nhận yêu cầu đổi địa chỉ | Chuyển luồng xác nhận thay đổi điểm giao; giữ liên hệ với phiên bản cũ | Sửa địa chỉ cũ làm mất căn cứ của lần tiếp cận đã diễn ra |
| Không có kết nối | Lưu sự kiện bền vững trên thiết bị, hiển thị chưa đồng bộ, gửi lại bằng định danh cũ | Hiển thị đã xác nhận trung tâm khi chưa có phản hồi |
| Không có dữ liệu phân công ngoại tuyến hợp lệ | Không giả lập chấp nhận; hướng dẫn luồng điều phối ngoại lệ | Cho mở tùy ý rồi kỳ vọng đối soát sẽ tự sửa |
| Ứng dụng đóng sau khi bấm bắt đầu | Khôi phục sự kiện/lần giao đã lưu và kiểm tra kết quả máy chủ | Tạo lại lần mới mỗi lần mở ứng dụng |
| Đã kết thúc nhưng còn dữ liệu bắt đầu gửi lại | Nhận diện sự kiện cũ, không mở lại trạng thái hoạt động | Lấy bản cập nhật đến sau làm trạng thái mới nhất vô điều kiện |
| Lần đang hoạt động bị bỏ quên khi nhân viên hết ca | Đưa vào danh sách cần xử lý, có bàn giao và người giải quyết | Tự kết luận giao thất bại hoặc tự tạo lần tiếp theo để né khóa |

## 9. Sản phẩm mẫu: hai kiện, giao một phần, đồng bộ muộn

Tất cả mã và dữ kiện dưới đây là minh họa. Không sử dụng thông tin người nhận thật.

### 9.1. Bối cảnh

- Đơn `DH-2401` có vận đơn `VD-2401` gồm hai kiện `K-01`, `K-02`.
- Nhân viên `NV-17` đã nhận đủ hai kiện theo bảng kê `BG-71`; nhật ký quét nhận hoàn tất lúc 08:10.
- Phân công `PC-36`, phiên bản 3, đang có hiệu lực cho cả hai kiện.
- Theo chính sách minh họa, cho phép giao một phần nếu người nhận đồng ý. Khoản COD của phần hàng được tách và xác nhận sẵn: `K-01` là 300.000 đồng, `K-02` là 200.000 đồng; không có phí thu thêm trong ví dụ.
- Số tiền trên là quy tắc đã xác nhận cho tình huống này, không phải quy tắc mặc định “chia COD theo số kiện”.

### 9.2. Diễn biến

| Thời điểm xảy ra | Sự kiện | Ý nghĩa |
|---|---|---|
| 08:10 | Quét nhận hai kiện từ kho | Chuyển trách nhiệm theo bàn giao, chưa bắt đầu tiếp cận |
| 09:00 | Mất kết nối dữ liệu | Ứng dụng tiếp tục theo quyền ngoại tuyến đã được cấp |
| 09:02 | Nhân viên bắt đầu gọi để giao tại điểm, mở `LG-501` | Mốc bắt đầu tiếp cận là 09:02; phạm vi ban đầu gồm hai kiện |
| 09:02 | Nhân viên bấm lại vì chưa thấy phản hồi | Ứng dụng dùng lại sự kiện đã lưu hoặc trả về lần đang có, không tạo `LG-502` |
| 09:04 | Người nhận nghe máy và xác nhận chỉ nhận `K-01` | Diễn biến của `LG-501`, chưa phải bằng chứng đã giao |
| 09:08 | Bàn giao `K-01`, ghi POD phù hợp và khai báo thu 300.000 đồng | Kết quả phần đã giao; `K-02` chưa được giao |
| 09:09 | Kết thúc `LG-501` với kết quả giao một phần | Danh sách ban đầu vẫn được giữ; kết quả được ghi theo từng kiện |
| 09:11 | Kết nối trở lại, máy chủ nhận các sự kiện | Thời gian nhận không thay thế các mốc 09:02, 09:08, 09:09 |

### 9.3. Trạng thái và trách nhiệm sau xử lý

- `LG-501` đã kết thúc với kết quả giao một phần. Nó không còn là lần đang hoạt động chỉ vì `K-02` chưa giao.
- `K-01` có kết quả giao và POD tương ứng. `K-02` còn trong trách nhiệm của nhân viên cho đến khi có bàn giao hoặc xử lý tiếp hợp lệ.
- Vận đơn không được đánh dấu giao đủ. Đơn hàng cũng không được suy ra hoàn tất chỉ từ kết quả của `K-01`.
- Việc giao lại `K-02` ở một đợt sau cần lần giao mới theo quy tắc tái giao, không sửa danh sách ban đầu của `LG-501` thành chỉ có `K-01` để che phần chưa giao.
- Bảng kê COD ghi phần phải thu của kết quả giao này là 300.000 đồng và phần khai báo đã thu là 300.000 đồng. 200.000 đồng còn lại thuộc phần chưa giao, không phải tự động là thiếu tiền của nhân viên trong lần này.

Nếu cuối ca số tiền nhân viên nộp cho phần đã thu chỉ có 290.000 đồng, có chênh lệch 10.000 đồng cần đối soát. Đây là trạng thái trách nhiệm tiền, không phải lý do đổi mốc bắt đầu hoặc xóa kết quả giao đã có bằng chứng. Cũng cần phân biệt **khai báo đã thu**, **tiền thực nhận khi bàn giao quỹ** và **kết quả đối soát**.

### 9.4. Tính thời gian đúng mục đích

Trong ví dụ:

- Từ bắt đầu tiếp cận đến bàn giao phần đã giao: 09:08 − 09:02 = **6 phút**.
- Từ bắt đầu tiếp cận đến đóng lần giao: 09:09 − 09:02 = **7 phút**.
- Độ trễ truyền sự kiện bắt đầu đến lúc nhận ở máy chủ: 09:11 − 09:02 = **9 phút**, nếu cùng mốc đồng hồ đã được xác minh.

Ba đại lượng không thay thế nhau. Không gọi 7 phút là toàn bộ thời gian vận chuyển, vì khoảng đó không bao gồm tiếp nhận, xử lý kho và trung chuyển. Nếu sự kiện chưa được xác minh hoặc thiếu mốc, báo cáo cần chỉ rõ chưa đủ dữ liệu thay vì tự điền 0 phút.

### 9.5. Sản phẩm đầu ra để đối chiếu nghiệm thu

Giả sử sau khi nhận dữ liệu lúc 09:11, trung tâm đã xác minh hợp lệ phân công, quyền ngoại tuyến và chuỗi sự kiện của luồng chính. Bộ kết quả tối thiểu phải nhất quán như sau; đây là đầu ra nghiệp vụ, không áp đặt cấu trúc cơ sở dữ liệu.

| Thành phần | Kết quả phải lưu/hiển thị |
|---|---|
| Lần giao | `attempt_id = LG-501`, `waybill_id = VD-2401`, người chịu trách nhiệm `NV-17` |
| Căn cứ quyền và nhận hàng | Phân công `PC-36` phiên bản 3; bảng kê `BG-71` và các sự kiện quét nhận lúc 08:10 |
| Phạm vi khi mở | Hai kiện duy nhất `K-01`, `K-02`; giữ nguyên danh sách này sau giao một phần |
| Mốc bắt đầu | `approach_started_at = 09:02`; căn cứ là bắt đầu gọi để giao tại điểm |
| Mốc nhận dữ liệu | `server_received_at = 09:11`; không thay thế mốc 09:02 |
| Trạng thái sau xử lý | Đã kết thúc giao một phần lúc 09:09; không còn lần hoạt động cho đợt này |
| Kết quả từng kiện | `K-01` bàn giao lúc 09:08, liên kết POD của chính kiện đó; `K-02` chưa giao, vẫn do `NV-17` giữ theo dữ kiện hiện có |
| Tổng hợp vận đơn/đơn | `VD-2401` chưa giao đủ; không tự kết luận `DH-2401` hoàn tất |
| Dòng COD của phần đã giao | Phải thu 300.000 đồng, khai báo đã thu 300.000 đồng; tiền nộp quỹ chưa được cung cấp, chưa kết luận đối soát xong |
| Phần hàng chưa giao | 200.000 đồng thuộc nghĩa vụ của `K-02` chưa giao; không ghi thành tiền nhân viên đã thu thiếu |
| Chỉ tiêu thời gian | Tiếp cận đến bàn giao phần đã giao: 6 phút; đến đóng lần: 7 phút; trễ nhận sự kiện bắt đầu: 9 phút nếu đồng hồ hợp lệ |

Định danh sự kiện mở phải được lưu cùng lần giao và được giữ nguyên khi gửi lại. Thời điểm chấp nhận tại trung tâm cần ghi theo nhật ký thực tế; không tự điền bằng 09:11 chỉ vì đó là thời điểm nhận dữ liệu.

| Nhánh kiểm tra | Quyết định và kết quả mong đợi |
|---|---|
| Gửi lại sự kiện mở đã được chấp nhận | Trả cùng `LG-501` và mốc 09:02; số lần giao hợp lệ vẫn là 1 |
| Gói kết thúc đến trước gói mở | Chờ đủ tiền đề và xác minh chuỗi theo thời điểm xảy ra; sau đó giữ kết quả kết thúc, không mở lại lần giao |
| Quét `K-01` hai lần | Phạm vi vẫn chỉ có hai kiện riêng biệt; phần COD của `K-01` vẫn là 300.000 đồng |
| Chỉ nộp quỹ 290.000 đồng cho khoản đã khai báo thu 300.000 đồng | Mở ngoại lệ đối soát thiếu 10.000 đồng; không đổi POD, thời điểm bắt đầu hoặc kết quả giao của `K-01` |

**Các quyết định thiết kế và lý do:**

1. **Chụp phạm vi khi mở, lưu kết quả theo từng kiện.** Nhờ vậy người rà soát thấy rõ vì sao lần giao kết thúc một phần, thay vì hiểu sai rằng `K-02` chưa từng tham gia.
2. **Tách thời gian xảy ra khỏi thời gian nhận/chấp nhận.** Báo cáo phục vụ tại điểm không bị cộng thêm thời gian mất mạng, còn bộ phận vận hành vẫn đo được độ trễ đồng bộ.
3. **Kiểm tra cả định danh sự kiện và nghĩa vụ đang hoạt động.** Gửi lại cùng mã không tạo trùng; một mã mới do bấm lại cũng không vượt qua điều kiện chỉ có một lần hoạt động chồng lấn.
4. **Tách kết quả giao hàng khỏi trách nhiệm tiền.** POD giải thích kiện nào đã giao; bảng kê COD và chứng từ nộp quỹ giải thích khoản nào đã thu/nộp, nên ngoại lệ tiền không viết lại lịch sử giao nhận.

## 10. Quy tắc nghiệp vụ và tiêu chí nghiệm thu

### 10.1. Bộ quy tắc có thể dùng để trao đổi với vận hành

| Mã | Quy tắc cần thống nhất |
|---|---|
| LG-01 | Chỉ người có phân công/quyền hợp lệ mới được mở lần giao cho phạm vi hàng đang được phép thực hiện |
| LG-02 | Mỗi lần giao có định danh ổn định; mỗi sự kiện có định danh ổn định xuyên suốt gửi lại và đồng bộ |
| LG-03 | Mốc tiếp cận dựa trên hành động thực tế đã định nghĩa, không dựa mặc định vào nhận tuyến, quét xuất kho hoặc nhận dữ liệu |
| LG-04 | Một yêu cầu trùng không tạo thêm lần giao, không tăng số lần thất bại và không đổi mốc bắt đầu |
| LG-05 | Mở lần giao không tự xác nhận giao kiện, chuyển trách nhiệm tiền hoặc tạo POD |
| LG-06 | Sự kiện ngoại tuyến giữ thời điểm xảy ra và bối cảnh phân công; được kiểm tra xung đột trước khi công nhận ở hệ thống trung tâm |
| LG-07 | Kết quả ghi theo phạm vi thực tế, đặc biệt khi giao một phần; không cập nhật đồng loạt mọi kiện chỉ từ trạng thái vận đơn |
| LG-08 | Mọi điều chỉnh mốc bắt đầu hoặc hủy lần mở nhầm phải có lý do, người thực hiện, quyền phù hợp và lịch sử trước/sau |
| LG-09 | Sự kiện đến muộn không được kéo lùi một trạng thái kết thúc đã hợp lệ |
| LG-10 | Lệch COD được theo dõi như ngoại lệ tiền và trách nhiệm đối soát, không dùng để viết lại lịch sử tiếp cận |

### 10.2. Các ca nghiệm thu trọng yếu

**Ca A: Mở đúng phạm vi.** Với nhân viên đã nhận hai kiện và có phân công hợp lệ, khi bắt đầu hành động tiếp cận theo quy định, hệ thống tạo một lần giao chứa đúng hai kiện, lưu mốc thời gian và giữ tham chiếu bàn giao. Chưa có kiện nào được tự đánh dấu giao thành công, chưa phát sinh xác nhận thu tiền.

**Ca B: Gửi lại cùng sự kiện.** Với sự kiện mở đã được chấp nhận nhưng thiết bị chưa nhận phản hồi, khi gửi lại cùng `event_id`, hệ thống trả về cùng lần giao và cùng mốc bắt đầu. Số lần giao chỉ là một.

**Ca C: Hai yêu cầu khác mã nhưng cùng ý định.** Với một lần giao đang hoạt động, khi có yêu cầu mở thứ hai cho cùng phạm vi, hệ thống trả về xung đột hoặc lần hiện có theo chính sách. Không có hai lần hoạt động chồng lấn và không thay âm thầm người chịu trách nhiệm.

**Ca D: Quét trùng kiện.** Với danh sách đã có `K-01`, khi nhân viên quét lại mã đó, danh sách vẫn chỉ có một `K-01`; không cộng thêm kiện và không nhân đôi phần COD.

**Ca E: Thiếu căn cứ nhận hàng.** Với kiện vẫn do kho chịu trách nhiệm và không có ngoại lệ được duyệt, khi nhân viên mở lần giao, hệ thống không tự tạo bàn giao. Thông báo chỉ ra kiện và điều kiện còn thiếu để nhân viên/điều phối xử lý.

**Ca F: Ngoại tuyến hợp lệ.** Với dữ liệu phân công ngoại tuyến còn hiệu lực, khi bắt đầu lúc 09:02 và đồng bộ lúc 09:11, giao diện hiển thị đúng trạng thái chờ đồng bộ trước khi có phản hồi. Sau khi được chấp nhận, mốc tiếp cận vẫn là 09:02, thời điểm nhận là 09:11.

**Ca G: Kết quả đến trước.** Với các sự kiện cùng lần giao nhưng gói kết quả đến máy chủ trước gói bắt đầu, hệ thống giữ và đối chiếu đủ tiền đề theo chính sách. Sau khi hợp lệ, lần giao có kết quả cuối đúng; không chuyển từ đã kết thúc về đang hoạt động khi nhận gói bắt đầu muộn.

**Ca H: Phân công cũ xung đột.** Với nhiệm vụ đã được chuyển cho người khác trong khi thiết bị cũ ngoại tuyến, khi sự kiện cũ đồng bộ, hệ thống nhận diện khác phiên bản, giữ dấu vết và chuyển luồng xác minh. Không chấp nhận song song chỉ vì thời gian thiết bị cũ sớm hơn.

**Ca I: Giao một phần.** Với ví dụ `LG-501`, khi chỉ `K-01` có bằng chứng giao và khoản thu hợp lệ, lần giao kết thúc giao một phần; `K-02` không có trạng thái giao thành công và vận đơn chưa giao đủ. Bảng kê tiền phản ánh đúng phần được phép thu, không coi phần chưa giao là tiền đã thu thiếu.

**Ca J: Điều chỉnh và kiểm tra lịch sử.** Với mốc bắt đầu bị ghi sai, khi người có thẩm quyền điều chỉnh, hệ thống giữ giá trị gốc, giá trị mới, lý do và người duyệt theo chính sách. Báo cáo sử dụng mốc đã được chấp nhận và có thể truy ngược nguồn điều chỉnh.

## 11. Câu hỏi BA cần chốt với các bên

Với vận hành giao nhận:

- Hành động nào chính thức mở lần giao? Cuộc gọi trước khi đi giao có được tính không?
- Khi nào kết thúc một lần, khi nào vẫn tiếp tục cùng lần? Trường hợp rời điểm rồi quay lại xử lý ra sao?
- Có cho mở với một phần kiện không? Kiện còn lại đang ở đâu, ai chịu trách nhiệm?
- Ai xử lý một lần đang hoạt động nhưng nhân viên hết ca hoặc mất thiết bị?

Với điều phối và kiểm soát:

- Căn cứ nào chứng minh quyền mở và quyền giữ kiện? Thay đổi phân công có hiệu lực khi nào?
- Ai được hủy mở nhầm, đổi mốc thời gian hoặc xác minh xung đột ngoại tuyến?
- Trong thời gian chờ xác minh, nhân viên tiếp tục thao tác được gì và báo cáo hiển thị ra sao?

Với đối soát và sản phẩm:

- Khi giao một phần, khoản phải thu được xác định ở cấp nào? Có thể tách nghĩa vụ thu hay phải xử lý ngoại lệ?
- Chỉ tiêu thời gian dùng mốc xảy ra nào, loại trừ dữ liệu chưa xác minh ra sao?
- Người dùng có phân biệt được “đã lưu trên thiết bị” với “đã được trung tâm xác nhận” không?

## 12. Lỗi thường gặp và cách sửa

| # | Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Lấy giờ nhận tuyến hoặc mở màn hình làm giờ tiếp cận | Dùng sự kiện chuẩn bị thay hành động giao thực tế; thời gian phục vụ bị kéo dài sai | Sai: mở màn hình 13:20 là bắt đầu. Đúng: ghi 13:23 khi bắt đầu gọi để giao tại điểm theo chính sách |
| 2 | Nhân viên bấm bắt đầu thì hệ thống tự chuyển kiện từ kho sang nhân viên | Nhầm mở lần giao với bàn giao vật lý; mất căn cứ trách nhiệm khi thiếu hàng | Kiểm tra nhật ký quét nhận hoặc bảng kê hợp lệ; nếu thiếu, chặn/chờ ngoại lệ được duyệt, không tự sinh xác nhận nhận hàng |
| 3 | Mỗi lần gửi lại hoặc quét lại tạo một lần giao/kiện mới | Chỉ xử lý theo từng yêu cầu nhận được, không nhận diện trùng; tăng sai số lần giao và khoản COD | Giữ nguyên `event_id` khi gửi lại; duy nhất hóa mã kiện trong phạm vi và kiểm tra lần hoạt động cho cùng nghĩa vụ |
| 4 | Sau đồng bộ, thay 09:02 thành 09:11 hoặc lấy sự kiện đến cuối làm trạng thái mới nhất | Đánh đồng thứ tự truyền với thứ tự nghiệp vụ; sai thời lượng hoặc mở lại lần đã kết thúc | Lưu riêng mốc xảy ra/nhận/chấp nhận, đối chiếu tiền đề và phiên bản; sự kiện bắt đầu muộn không kéo trạng thái từ kết thúc về hoạt động |
| 5 | Chấp nhận sự kiện ngoại tuyến của phân công cũ vì đồng hồ thiết bị sớm hơn | Bỏ qua chuyển trách nhiệm thực tế; hai người cùng có lần giao hợp lệ cho một phạm vi | Giữ sự kiện gốc, kiểm tra phiên bản phân công, quyền ngoại tuyến và bằng chứng bàn giao; đưa xung đột đi xác minh trước khi công nhận |
| 6 | Một kiện có POD thì vận đơn thành giao đủ; phần COD chưa giao bị ghi thiếu tiền | Gộp trạng thái kiện, vận đơn và tiền; gây đóng nhầm nghĩa vụ giao hoặc quy sai trách nhiệm tiền | Lưu kết quả theo từng kiện và tổng hợp theo quy tắc; chỉ tính COD phần được phép thu. Với `K-01` đã giao, phải thu 300.000 đồng, không phải toàn bộ 500.000 đồng |
| 7 | Bấm nhầm được đóng bằng lý do người nhận vắng mặt, hoặc sửa thẳng giờ gốc | Né luồng điều chỉnh; tăng sai số lần giao thất bại và xóa khả năng kiểm tra khiếu nại | Dùng hủy mở nhầm/điều chỉnh có quyền, lý do, giá trị trước–sau và người phê duyệt; không giả lập kết quả giao thất bại |

## 13. Bài thực hành

Các bài độc lập, không cộng dồn mã, hàng hóa hoặc tiền giữa các bài. Dữ kiện là minh họa cho hàng thông thường; chỉ áp dụng những chính sách đã nêu trong từng đề.

**Bài 1. Chọn mốc và tính thời lượng.** `NV-21` đã nhận kiện `K-11` của `VD-11`, phân công hợp lệ. Nhân viên nhận tuyến 08:30, mở màn hình 09:05, bắt đầu gọi để giao tại điểm 09:07, bàn giao kiện và có POD 09:13, đóng lần giao đủ 09:14. Máy chủ nhận sự kiện bắt đầu lúc 09:20. Chính sách lấy hành động gọi để giao tại điểm làm mốc bắt đầu; các đồng hồ đã được xác minh cùng múi giờ. Yêu cầu: xác định mốc bắt đầu, thời lượng đến bàn giao, thời lượng đến đóng lần và độ trễ nhận sự kiện; nêu vì sao không chọn hai mốc chuẩn bị.

**Bài 2. Yêu cầu trùng và phạm vi kiện.** `NV-22` đã nhận đủ `K-21`, `K-22` của `VD-22`, phân công hợp lệ và chưa có lần hoạt động. Lúc 14:00, nhân viên bắt đầu gọi để giao tại điểm, lưu `E-201` mở `LG-201`; sự kiện được chấp nhận cùng lúc. Lúc 14:01 gửi lại nguyên `E-201`; lúc 14:02 ứng dụng tạo `E-202` nhưng vẫn yêu cầu mở lại cùng nghĩa vụ trong khi `LG-201` còn hoạt động. Trong bước xác nhận danh sách có hai lần quét `K-21` và một lần quét `K-22`. Yêu cầu: lập bảng quyết định cho ba yêu cầu mở, nêu số lần giao hoạt động, mốc bắt đầu được giữ và danh sách kiện cuối cùng; chỉ ra hai lớp kiểm soát trùng khác nhau.

**Bài 3. Ngoại tuyến và cập nhật đến sai thứ tự.** `VD-33` chỉ gồm kiện `K-31` đã được bàn giao cho `NV-23`. Phân công và quyền ngoại tuyến đều hợp lệ, không có điều chuyển. Với cùng `LG-301` của vận đơn này, máy chủ nhận theo thứ tự: `E-303` lúc 10:20:01 (đóng giao đủ, xảy ra 10:12), `E-302` lúc 10:20:02 (giao kiện và POD, xảy ra 10:11), `E-301` lúc 10:20:04 (bắt đầu tiếp cận, xảy ra 10:04). Các mốc xảy ra đã được xác minh. Chính sách giữ kết quả chưa đủ tiền đề để kiểm tra, không tự dựng sự kiện thiếu. Yêu cầu: mô tả trạng thái xử lý khi nhận gói đầu, chuỗi nghiệp vụ sau khi nhận đủ và kết quả cuối; tính thời lượng tiếp cận đến đóng lần. Nêu cách xử lý thay thế nếu sau xác minh, mốc giao kiện thực tế lại là 10:03 trong khi bắt đầu vẫn là 10:04.

**Bài 4. Thiết kế nghiệm thu từ một ca giao một phần.** Nhân viên đã nhận một vận đơn gồm hai kiện. Lúc 13:20, nhân viên mở màn hình chi tiết. Lúc 13:23, nhân viên bắt đầu gọi để giao tại điểm, lưu sự kiện ngoại tuyến `E-81`. Lúc 13:24, ứng dụng thử gửi lại `E-81` hai lần nhưng chưa có kết nối. Lúc 13:28, chỉ một kiện được bàn giao và có POD phù hợp; kiện còn lại vẫn do nhân viên giữ. Máy chủ nhận đủ các dữ liệu vừa mô tả lúc 13:35. Chính sách cho phép mở ngoại tuyến và giao một phần, các điều kiện mở khác đều hợp lệ. Đề không cung cấp sự kiện đóng lần giao hoặc dữ liệu tiền.

Đầu ra bài 4 gồm bảng kết luận cho năm điểm sau và ít nhất bốn tiêu chí Given–When–Then có thể kiểm thử:

- **4.1.** Mốc bắt đầu tiếp cận và số lần giao hợp lệ là gì?
- **4.2.** Mở màn hình lúc 13:20 có làm phát sinh lần giao không?
- **4.3.** Có được đánh dấu cả vận đơn giao đủ hay tự suy ra lần giao đã đóng không?
- **4.4.** Có thể dùng thời điểm máy chủ nhận để tính thời gian tiếp cận đến bàn giao không?
- **4.5.** Chỉ có POD thì đã đủ kết luận nghĩa vụ COD hoàn tất chưa?

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Mốc bắt đầu là **09:07**; đến bàn giao là **6 phút**, đến đóng lần là **7 phút**, độ trễ nhận sự kiện bắt đầu là **13 phút**. Nhận tuyến 08:30 và mở màn hình 09:05 chưa phải hành động tiếp cận theo chính sách. Mốc 09:20 chỉ giải thích độ trễ dữ liệu, không cộng vào thời gian phục vụ tại điểm.

**Bài 2.** Kết quả mong đợi:

| Yêu cầu | Quyết định | Ảnh hưởng |
|---|---|---|
| `E-201` lần đầu | Chấp nhận mở `LG-201` | Một lần hoạt động, bắt đầu 14:00 |
| Gửi lại `E-201` | Trả kết quả đã xử lý | Không thêm lần, không đổi giờ |
| `E-202` cùng nghĩa vụ đang hoạt động | Trả lần hiện có hoặc báo xung đột theo chính sách | Không chấp nhận lần hoạt động thứ hai |

Cuối cùng có **1 lần hoạt động**, mốc **14:00**, phạm vi **hai kiện duy nhất `K-21` và `K-22`**. Lớp định danh sự kiện xử lý gửi lại nguyên mã; lớp kiểm tra nghĩa vụ đang hoạt động xử lý ý định trùng nhưng khác mã. Danh sách kiện cũng phải loại quét lặp, nếu không cùng một kiện có thể bị tính hai lần dù chỉ có một lần giao.

**Bài 3.** Khi nhận `E-303`, giữ kết quả **chờ tiền đề/xác minh**, chưa tự tạo mốc mở hoặc công bố chuỗi hoàn tất hợp lệ. Khi nhận đủ và xác minh, chuỗi là **bắt đầu 10:04 → giao có POD 10:11 → đóng giao đủ 10:12**. Kết quả cuối là đã kết thúc giao đủ; gói mở nhận sau không làm nó hoạt động trở lại. Thời lượng đến đóng lần là **8 phút**, không phải khoảng từ 10:20:01 đến 10:20:04. Nếu giao thực tế 10:03 trước bắt đầu 10:04, chuyển sang ngoại lệ thời gian/quan hệ sự kiện; giữ lịch sử gốc và yêu cầu xác minh hoặc điều chỉnh có phê duyệt, không tự tráo hai mốc để hợp thức hóa.

**Bài 4.** Bảng kết luận:

| Điểm | Kết luận và lý do |
|---|---|
| 4.1 | Bắt đầu **13:23**, có **1 lần giao hợp lệ** sau khi trung tâm chấp nhận; gửi lại cùng `E-81` không tạo thêm lần |
| 4.2 | Không phát sinh lần lúc 13:20; xem chi tiết chưa phải hành động tiếp cận |
| 4.3 | Vận đơn chưa giao đủ. Có POD cho một kiện nhưng chưa có sự kiện đóng, nên chưa đủ căn cứ kết luận lần giao đã kết thúc một phần |
| 4.4 | Không thay mốc xảy ra bằng 13:35. Từ 13:23 đến 13:28 là **5 phút** đến bàn giao phần đã giao nếu các mốc hợp lệ; chưa tính được thời lượng đến đóng lần |
| 4.5 | Chưa đủ dữ liệu tiền. POD không chứng minh số phải thu, khai báo đã thu hoặc tiền đã nộp và đối soát |

Bốn tiêu chí nghiệm thu mẫu:

1. **Given** phân công, bàn giao và quyền ngoại tuyến hợp lệ, **When** nhân viên bắt đầu gọi để giao lúc 13:23, **Then** lưu một sự kiện có định danh ổn định, mốc 13:23, phạm vi hai kiện và trạng thái chờ đồng bộ; không tự xác nhận đã được trung tâm chấp nhận.
2. **Given** sự kiện `E-81` đã lưu, **When** thiết bị gửi lại hai lần và trung tâm xử lý, **Then** chỉ một lần giao hợp lệ được tạo và mốc bắt đầu không thay đổi, vì đây là cùng sự kiện.
3. **Given** chỉ một kiện có POD lúc 13:28, **When** cập nhật kết quả, **Then** chỉ kiện đó có kết quả giao, kiện còn lại giữ trách nhiệm hiện tại; không tự đóng lần hoặc đánh dấu vận đơn giao đủ vì chưa đủ căn cứ.
4. **Given** chưa có dữ liệu COD và chứng từ nộp quỹ, **When** hiển thị kết quả giao một kiện, **Then** không đánh dấu COD đã đối soát hoặc tự suy ra số tiền đã thu từ POD.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao hai vận đơn cùng một điểm dừng có thể chung `stop_visit_id` nhưng vẫn cần `attempt_id` riêng?
2. Khi người nhận không nghe máy ở cuộc gọi tiếp cận đầu tiên, có phải xóa mốc bắt đầu hoặc mở một lần mới cho cuộc gọi tiếp theo không? Vì sao?
3. `approach_started_at`, `server_received_at` và `accepted_at` mô tả ba sự kiện nào?
4. Vì sao chỉ khóa nút “Bắt đầu” trên một thiết bị không đủ ngăn hai lần giao hoạt động chồng lấn?
5. Nếu nhân viên đồng bộ sự kiện từ phiên bản phân công cũ sau khi nhiệm vụ đã chuyển người, thời gian thiết bị sớm hơn có đủ để ưu tiên chấp nhận không?
6. Khi nào mở nhầm nên bị hủy thay vì ghi “giao thất bại”, và cần giữ lại những dấu vết nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `stop_visit_id` tổ chức một lần ghé điểm; `attempt_id` nhận diện đợt thực hiện của từng vận đơn và phạm vi kiện. Tách chúng giúp ghi kết quả, nghĩa vụ tiền và tái giao độc lập, không làm một vận đơn thừa hưởng sai kết quả của vận đơn khác.
2. Không tự xóa mốc hoặc mở lần mới. Hành động tiếp cận thực tế đã xảy ra dù liên hệ chưa thành công; các lần gọi tiếp theo vẫn là diễn biến của cùng lần đang hoạt động, trừ khi lần trước đã kết thúc và đủ điều kiện mở đợt khác.
3. Lần lượt là **hành động tiếp cận xảy ra**, **máy chủ nhận sự kiện**, và **sự kiện được chấp nhận theo quy tắc**. Tách ba mốc giúp phân biệt thời gian phục vụ, độ trễ truyền và thời gian chờ xác minh; chúng không nhất thiết bằng nhau.
4. Thiết bị khác hoặc một yêu cầu mới sau khi mất phản hồi vẫn có thể gửi mở. Cần kiểm soát cả định danh sự kiện lẫn phạm vi nghĩa vụ đang hoạt động tại nơi quyết định trạng thái chung, không chỉ hạn chế một thao tác giao diện.
5. Không. Đồng hồ thiết bị không xác nhận quyền thực hiện hay thời điểm chuyển trách nhiệm vật lý; phải kiểm tra phiên bản, quyền ngoại tuyến và bàn giao hàng, giữ xung đột để xác minh trước khi công nhận.
6. Khi bản ghi mở không phản ánh một đợt tiếp cận thực tế hợp lệ và được xác nhận là thao tác nhầm, không nên biến nó thành một lần giao thất bại. Giữ sự kiện gốc, lý do hủy, người thao tác, người có quyền phê duyệt và lịch sử trước–sau để số lần giao và kiểm tra khiếu nại không bị sai.

</details>

## 15. Checklist nghiệm thu

- [ ] Định nghĩa rõ hành động bắt đầu; kiểm thử nhận tuyến, mở màn hình và cuộc gọi xác nhận trước giao không tự mở lần.
- [ ] Lần giao nhận diện đúng vận đơn, phiên bản điểm giao và danh sách mã kiện duy nhất; không tự thêm kiện sau khi mở.
- [ ] Quyền mở khớp phân công có hiệu lực và có căn cứ nhận trách nhiệm hàng từ nhật ký quét/bảng kê; mở lần không tự tạo bàn giao.
- [ ] Gửi lại cùng sự kiện trả cùng lần và mốc bắt đầu; yêu cầu khác mã cho cùng nghĩa vụ không tạo hai lần hoạt động chồng lấn.
- [ ] Thời điểm xảy ra, nhận và chấp nhận được phân biệt; dữ liệu sai đồng hồ được gắn cờ thay vì sửa ngầm.
- [ ] Khi mất mạng, lưu bền vững định danh và dữ kiện, hiển thị chờ đồng bộ; khôi phục ứng dụng không tạo lần mới.
- [ ] Kết quả đến trước mở được giữ chờ đủ tiền đề; mở đến muộn không kéo lần đã kết thúc về hoạt động.
- [ ] Phiên bản phân công cũ và chuyển người được kiểm tra bằng chứng trách nhiệm, không ưu tiên chỉ theo giờ thiết bị.
- [ ] Giao một phần giữ phạm vi ban đầu, kết quả và POD theo kiện; chỉ đóng lần khi có căn cứ đóng hợp lệ.
- [ ] Bảng kê COD tách phải thu, khai báo đã thu, nộp quỹ và chênh lệch; tiền của phần chưa giao không bị ghi thành thiếu tiền đã thu.
- [ ] Hủy mở nhầm/điều chỉnh giữ lý do, người có quyền và lịch sử trước–sau; không tăng sai số lần giao thất bại.
- [ ] Nhật ký đủ truy ngược lần giao–kiện–phân công–bàn giao; dữ liệu liên hệ/vị trí chỉ được thu theo mục đích và quyền đã thống nhất.

## 16. Ghi nhớ

Mở lần giao phải tạo được một ranh giới nghiệp vụ đáng tin cậy: đúng người, đúng hàng, đúng lần thực hiện và đúng thời điểm bắt đầu hành động. Ranh giới đó phải đứng vững khi quét trùng, truyền lại, mất kết nối, giao một phần hoặc phát sinh chênh lệch tiền, thay vì bị viết lại bởi bản cập nhật đến sau cùng. Bộ quy tắc trong bài là chính sách minh họa; các chuẩn tham khảo dưới đây hỗ trợ mô hình sự kiện và truy vết, không tự quy định doanh nghiệp phải mở lần giao bằng cuộc gọi hay phải cho phép giao một phần.

## 17. Tài liệu tham khảo

1. [GS1 — EPCIS Standard](https://www.gs1.org/standards/epcis): Tra cứu cách mô tả sự kiện truy vết, thời điểm xảy ra, thời điểm ghi nhận và ngữ cảnh đối tượng; dùng để rà soát mô hình sự kiện mở lần giao/đồng bộ muộn, không thay quy tắc nghiệp vụ riêng.
2. [GS1 — Global Traceability Standard](https://www.gs1.org/standards/traceability): Tra cứu sự kiện theo dõi trọng yếu và dữ liệu cần giữ xuyên chuỗi cung ứng; hỗ trợ nối căn cứ quét nhận bàn giao với phạm vi hàng được phép mở lần giao.
3. [IETF — RFC 3339: Date and Time on the Internet: Timestamps](https://www.rfc-editor.org/rfc/rfc3339): Tra cứu biểu diễn dấu thời gian và độ lệch múi giờ khi trao đổi dữ liệu; giúp tránh so sánh sai các mốc tiếp cận/nhận dữ liệu, nhưng không tự chứng minh đồng hồ thiết bị chính xác.
