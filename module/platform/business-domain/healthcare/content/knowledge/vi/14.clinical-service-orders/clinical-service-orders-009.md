# Thay dịch vụ theo quyết định được phê duyệt và lưu liên kết thay thế

> **Trọng tâm bài học:** Hệ thống vận hành ghi nhận và thi hành một quyết định thay dịch vụ đã được phê duyệt. **Nguyên tắc cốt lõi:** Mã dịch vụ mới và phần được thay phải đến từ quyết định có nguồn, thẩm quyền và phiên bản xác định; lịch sử dòng cũ cùng phần đã làm phải được bảo toàn, còn dòng mới chỉ được giải phóng khi đủ điều kiện chặn trùng.

## Mục tiêu học tập

1. Phân biệt sửa thông tin hành chính, thay phạm vi dịch vụ và điều chỉnh tài chính bằng các câu hỏi kiểm tra rõ ràng.
2. Lập bộ dữ liệu đầu vào đủ để truy từ chỉ định mới về chỉ định cũ và đúng phiên bản quyết định phê duyệt.
3. Mô tả trình tự chặn nhận việc mới, xác nhận phần đã làm, tạo dòng thay thế và giải phóng dòng mới mà không tạo khoảng trống cho làm trùng.
4. Tách được hiệu lực thay thế, thực hiện, kết quả và thanh toán trong một tình huống hủy–hoàn.
5. Đối chiếu số lượng, tiền người bệnh, phần bên chi trả và bằng chứng audit trước khi đóng yêu cầu thay thế.

## 1. Bối cảnh và phạm vi

Bài học không lựa chọn dịch vụ thay thế, không xây dựng tiêu chí chuyên môn và không hướng dẫn chẩn đoán hoặc điều trị. Toàn bộ mã, người, số tiền và quy tắc phân bổ trong ví dụ đều giả lập.

Trong vận hành cơ sở y tế, một chỉ định có thể đã được tiếp nhận, xếp hàng, giữ lịch hoặc thu tiền trước khi có quyết định thay dịch vụ. Nếu nhân viên chỉ sửa mã dịch vụ trên dòng cũ, hệ thống có thể mất dấu yêu cầu ban đầu, trả kết quả vào sai chỉ định hoặc đồng thời thu phí hai dòng. Nếu hủy dòng cũ trước khi các nơi nhận xác nhận dừng phần chưa làm, công việc cũ vẫn có thể tiếp tục ngoài màn hình của người sửa.

Bài này nằm trong nghiệp vụ **Chỉ định dịch vụ** của module BUSINESS_DOMAIN_HEALTHCARE. Kiến thức BA nền tảng như khảo sát, mô hình hóa yêu cầu và kỹ thuật viết đặc tả được học ở BUSINESS_ANALYSIS; ở đây các kỹ thuật đó được áp dụng vào đối tượng và bàn giao cụ thể của cơ sở y tế.

## 2. Phân biệt các đối tượng trước khi thiết kế luồng

| Đối tượng | Vai trò trong luồng thay dịch vụ | Điều không được suy diễn |
|---|---|---|
| Hồ sơ người bệnh | Nhận diện chủ thể và quyền truy cập | Có cùng họ tên không chứng minh là cùng hồ sơ |
| Lịch hẹn | Giữ thời điểm và nguồn lực dự kiến | Đổi lịch không tự đổi nội dung chỉ định |
| Lượt tiếp nhận/lượt khám | Ngữ cảnh vận hành của lần phục vụ | Thay một dòng chỉ định không tự hủy cả lượt |
| Chỉ định dịch vụ | Yêu cầu có phạm vi, số lượng và bên ban hành | Không phải bản ghi xác nhận đã thực hiện |
| Quyết định thay thế | Căn cứ có thẩm quyền quy định phần cũ cần thay và phần mới được phép tạo | Không được suy ra từ ghi chú tự do hoặc thao tác thu ngân |
| Tác vụ thực hiện | Giao việc, nhận việc, bắt đầu, hoàn tất theo từng phần | Tác vụ bị chặn không làm biến mất công việc đã xảy ra |
| Kết quả | Sản phẩm có nguồn gốc gắn với thực hiện và chỉ định | Không chuyển kết quả cũ sang dòng mới chỉ vì mã mới đang có hiệu lực |
| Dòng phí, hóa đơn, thu–hoàn, hồ sơ bên chi trả | Theo dõi nghĩa vụ, chứng từ và dòng tiền riêng | Hủy chỉ định không có nghĩa đã hoàn tiền hoặc đã hủy hồ sơ thanh toán |

Trong mô hình tham khảo HL7 FHIR R4, `ServiceRequest` biểu diễn yêu cầu dịch vụ, còn `Task` theo dõi công việc thực hiện; trường `ServiceRequest.replaces` tham chiếu yêu cầu được thay thế. Đây là gợi ý phân tách đối tượng, không phải quy trình thay thế hoàn chỉnh cho mọi cơ sở. [HL7 FHIR R4 ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html)

Một quyết định thay một dòng cũng có thể ảnh hưởng nhiều tác vụ, nhiều dòng phí và nhiều thông điệp tích hợp. Vì vậy, nên có **hồ sơ thay thế** riêng để điều phối và theo dõi thiếu sót, thay vì dùng một cờ `đã đổi` trên chỉ định.

## 3. Sửa metadata hay thay phạm vi?

### 3.1. Ba nhóm thay đổi cần luồng khác nhau

| Nhóm | Ví dụ giả lập | Xử lý nghiệp vụ |
|---|---|---|
| Sửa metadata không thay phạm vi | Sửa lỗi chính tả trong nhãn hành chính không được dùng để quyết định thực hiện, thu phí hoặc phân quyền | Giữ định danh chỉ định; lưu phiên bản trước/sau, người sửa và lý do theo quyền được cấp |
| Thay phạm vi dịch vụ | Quyết định `QD-GD-009/v2` yêu cầu thay phần chưa làm của `DV-GD-A` bằng mã `DV-GD-B` đã nêu trong quyết định | Giữ dòng cũ, tạo dòng mới có liên kết thay thế, kiểm soát phần được thay và đồng bộ các bên |
| Điều chỉnh tài chính hoặc danh mục | Sửa giá đã áp sai; cập nhật tên hiển thị của danh mục cho tương lai | Mở luồng điều chỉnh phù hợp; không tự tạo một dịch vụ thay thế để cân tiền |

Tên trường không quyết định mức độ thay đổi. Một ô tên là “ghi chú” nhưng chứa thông tin mà bộ phận thực hiện dựa vào vẫn có thể làm thay phạm vi. Tương tự, đổi số lượng, đơn vị tính hoặc đơn vị nhận việc cần đánh giá tác động và thẩm quyền; không mặc nhiên xếp vào sửa metadata.

### 3.2. Câu hỏi kiểm tra trước khi chọn luồng

- Dịch vụ, số lượng hoặc phần công việc đã được phê duyệt có thay đổi không?
- Bộ phận thực hiện có phải nhận một yêu cầu khác hay hiểu khác về phần được phép làm không?
- Có thay đổi bên chịu phí, giá hoặc bằng chứng cần cho hồ sơ thanh toán không?
- Dữ liệu cũ đã được phát hành cho hệ thống khác, in thành phiếu hoặc dùng để lập chứng từ chưa?
- Người thao tác có đúng quyền cho loại thay đổi này không?

Nếu chưa xác định được tác động, chuyển về người có thẩm quyền phân loại. Hệ thống không tự chọn mã thay thế hoặc tự kết luận hai dịch vụ tương đương. Trường hợp chỉ đổi lịch sử dụng luồng điều phối lịch và vẫn giữ ràng buộc với chỉ định hợp lệ.

## 4. Quyết định được phê duyệt là đầu vào có kiểm chứng

### 4.1. Bộ thông tin tối thiểu

| Nhóm thông tin | Dữ liệu cần lưu |
|---|---|
| Nguồn quyết định | Mã tài liệu/hệ thống nguồn, nơi ban hành, liên kết bản được kiểm soát, phiên bản cố định |
| Thẩm quyền | Người ban hành/phê duyệt, vai trò, phạm vi tổ chức được phép quyết định, bằng chứng xác thực theo quy trình cơ sở |
| Hiệu lực | Trạng thái phê duyệt, thời điểm hiệu lực, tình trạng bị thay thế/thu hồi nếu có |
| Đối tượng | Định danh hồ sơ, lượt và chỉ định cũ kèm phiên bản dùng khi xét duyệt |
| Phạm vi thay | Toàn bộ hay một phần; số lượng/phần chưa làm cụ thể; mã dịch vụ mới và số lượng được quyết định sẵn |
| Phần đã làm | Bản chụp thực hiện và bên xác nhận; cách xử lý phần này do người có thẩm quyền xác định |
| Căn cứ vận hành | Mã lý do, ghi chú hành chính, danh sách nơi cần dừng/nhận việc, yêu cầu xác nhận liên quan |
| Tác động tài chính | Phiên bản giá, bên chịu phí, yêu cầu điều chỉnh, bằng chứng phê duyệt tài chính tách biệt |

Liên kết kiểu “mở tài liệu mới nhất” không đủ cho truy vết. Hồ sơ thay thế phải chỉ ra chính xác phiên bản nào đã làm căn cứ. Nếu lưu thêm dấu kiểm tra toàn vẹn, dấu đó không thay cho kiểm tra thẩm quyền hoặc hiệu lực.

### 4.2. Điều kiện tiếp nhận và áp dụng

1. Người gửi có quyền khởi tạo yêu cầu và được truy cập đúng hồ sơ/lượt.
2. Quyết định có nguồn có thể kiểm tra, đã được phê duyệt bởi vai trò phù hợp và đang có hiệu lực cho phạm vi cần thay.
3. Các định danh và phiên bản khớp; không dùng tên người bệnh làm khóa ghép.
4. Bộ phận thực hiện xác nhận tình trạng thực tế, kể cả tác vụ ngoài hệ thống đang chờ cập nhật.
5. Phần thay không bao gồm phần đã làm trừ khi có quyết định xử lý riêng. Quyết định xử lý riêng cũng không được xóa sự kiện đã làm.
6. Dòng mới và các điều kiện giải phóng phải đúng đầu vào được phê duyệt; thiếu mã mới thì yêu cầu bổ sung, không gợi ý mã để tự điền.

Quyền chuyên môn, quyền điều phối và quyền tài chính là ba phạm vi khác nhau. Thu ngân không phê duyệt thay nội dung dịch vụ; người phê duyệt nội dung không vì thế được phép xóa hóa đơn hoặc duyệt hoàn tiền cho chính mình. Cơ sở có thể cho một người kiêm vai trò khi chính sách cho phép, nhưng hệ thống vẫn phải ghi rõ vai trò đang được sử dụng và kiểm soát xung đột nhiệm vụ.

## 5. Liên kết thay thế phải bảo toàn lịch sử

### 5.1. Ví dụ dữ liệu nghiệp vụ

Các trường sau là mô hình nội bộ minh họa, **không phải payload FHIR**:

```json
{
  "replacementCaseId": "TT-GD-009",
  "subjectId": "NB-GD-009",
  "encounterId": "LUOT-GD-009",
  "sourceOrder": {"id": "CD-GD-091", "expectedVersion": 4},
  "decision": {
    "id": "QD-GD-009",
    "version": 2,
    "source": "KHO-QD-GIA-LAP",
    "approvalRef": "PD-GD-009",
    "authorityRef": "VAI-TRO-PD-GD-01"
  },
  "scope": {"unit": "don-vi-gia-lap", "replaceQuantity": 2},
  "targetOrder": {
    "id": "CD-GD-092",
    "serviceCode": "DV-GD-B",
    "quantity": 2,
    "replacesOrderId": "CD-GD-091"
  },
  "operationKey": "TT-GD-009-APPLY-v1"
}
```

Mã `DV-GD-B` trong ví dụ đã có trong quyết định, không do hệ thống suy ra. `expectedVersion = 4` là điều kiện kiểm tra khi bắt đầu áp dụng; nếu dòng cũ đã thay đổi, hồ sơ phải được đối chiếu lại trước khi tiếp tục.

### 5.2. Các bất biến cần giữ

- Dòng cũ vẫn tra cứu được; không ghi đè mã A thành B rồi giữ nguyên toàn bộ lịch sử như chưa từng thay.
- Dòng mới trỏ tới dòng cũ; giao diện dòng cũ có thể suy ra danh sách dòng thay thế từ liên kết này. Tránh hai nguồn liên kết thuận/nghịch được sửa độc lập.
- Hồ sơ thay thế lưu riêng phần đã làm, phần bị dừng và phần được thay. Không cộng đơn vị khác nhau; nếu đơn vị khác, phải lưu bảng ánh xạ phạm vi đã được phê duyệt.
- Một phần của chỉ định cũ không được đồng thời thuộc hai hồ sơ thay thế có hiệu lực. Nhiều dòng mới chỉ hợp lệ nếu quyết định nêu rõ cách chia, không chồng phần.
- Không tạo vòng `A → B → A`. Nếu B lại bị thay bằng C, giữ chuỗi B thay A và C thay B, không sửa lịch sử thành A chưa từng tồn tại.
- Dòng mới giữ đúng chủ thể và ngữ cảnh đã phê duyệt. Nếu cần chuyển lượt hoặc cơ sở, phải có luồng có thẩm quyền riêng, không mượn thao tác thay mã để chuyển ngầm.
- Kết quả cũ và sự kiện thực hiện vẫn gắn với nguồn gốc cũ; liên kết thay thế giúp truy vết nhưng không chứng minh kết quả cũ là kết quả của dịch vụ mới.

FHIR R4 có trạng thái `revoked` cho yêu cầu bị thu hồi; không có giá trị chuẩn tên `replaced` trong tập trạng thái `ServiceRequest.status`. Khi tích hợp, cần đặc tả cách ánh xạ trạng thái nội bộ và quan hệ `replaces`, không gửi nguyên nhãn nội bộ như một mã chuẩn. [HL7 FHIR R4 ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html)

## 6. Luồng áp dụng và các điểm khóa

```mermaid
flowchart TD
    A["Nhận yêu cầu thay và phiên bản quyết định"] --> B{"Đủ nguồn, quyền, hiệu lực và đúng đối tượng?"}
    B -- Không --> X["Trả về hoặc chờ xác minh; chưa áp dụng"]
    B -- Có --> C["Khóa nhận việc mới cho phần cũ cần thay"]
    C --> D["Đối chiếu tác vụ, phần đã làm và phần đang làm"]
    D --> E{"Phạm vi khớp quyết định?"}
    E -- Không --> Y["Chờ xử lý chênh lệch có thẩm quyền"]
    E -- Có --> F["Tạo dòng mới đang giữ; lưu liên kết và căn cứ"]
    F --> G["Ghi hiệu lực thay phần cũ trong sổ nghiệp vụ"]
    G --> H["Gửi dừng phần cũ và nhận phần mới; theo dõi xác nhận"]
    H --> I{"Đủ xác nhận chặn trùng và điều kiện giải phóng?"}
    I -- Chưa --> J["Giữ dòng mới; chuyển hàng đợi xử lý"]
    J --> H
    I -- Đủ --> K["Giải phóng dòng mới đúng phạm vi"]
    K --> L["Đối chiếu phí, thu hoàn, bên chi trả và audit"]
    L --> M{"Tất cả đầu việc đã khép?"}
    M -- Chưa --> N["Giữ hồ sơ thay thế đang xử lý"]
    M -- Rồi --> O["Đóng hồ sơ thay thế"]
```

### 6.1. Chặn phần cũ trước khi giải phóng phần mới

“Khóa” ở đây là kiểm soát nghiệp vụ, không chỉ khóa một ô trên màn hình:

- Khóa nhận tác vụ mới cho **phần cũ cần thay**, áp dụng tại nơi thực sự nhận/bắt đầu việc. Không dừng toàn bộ lượt một cách máy móc.
- Dùng kiểm tra phiên bản để phát hiện người khác vừa xác nhận thực hiện hoặc thay đổi phạm vi.
- Chờ đơn vị nhận xác nhận trạng thái thực tế; thông báo đã gửi không bằng xác nhận đã ngừng nhận phần cũ.
- Nếu công việc đã bắt đầu, chuyển người có thẩm quyền xác định phần đã làm và phần còn lại; hệ thống không tự dừng một hoạt động đang diễn ra dựa trên khóa hành chính.
- Dòng mới được tạo ở trạng thái giữ. Chỉ giải phóng khi kiểm soát phần cũ và các điều kiện bắt buộc theo quy trình đã được xác nhận.

Lịch giữ cũ phải được hủy hoặc điều phối phù hợp và có biên nhận. Dịch vụ mới cần kiểm tra khả năng tiếp nhận riêng. Hết chỗ lịch mới không phải lý do để tự mở lại dịch vụ cũ hay tự đổi sang một dịch vụ thứ ba.

### 6.2. Không dùng một trạng thái cho mọi việc

| Chiều theo dõi | Ví dụ nhãn nội bộ | Ý nghĩa |
|---|---|---|
| Hồ sơ thay thế | Chờ duyệt, đang áp dụng, chờ đối soát, đóng, bị từ chối | Tiến độ điều phối tổng thể |
| Phạm vi chỉ định | Có hiệu lực, chặn nhận mới, thu hồi phần còn lại | Phần nào còn được phép nhận việc |
| Thực hiện | Chưa nhận, đã nhận, đang làm, đã làm một phần, hoàn tất | Sự kiện vận hành thực tế |
| Dòng mới | Đang giữ, đủ điều kiện giải phóng, đã giải phóng | Kiểm soát bắt đầu công việc thay thế |
| Tài chính | Chờ điều chỉnh phí, chờ hoàn, hoàn thất bại, đã đối soát | Nghĩa vụ và chứng từ, độc lập với việc ngừng làm |
| Tích hợp | Chờ xác nhận, đã xác nhận, có xung đột | Mức độ đồng thuận giữa các nơi nhận |

Đây là từ vựng đề xuất cho bài học, cần thống nhất lại với cơ sở. Dòng cũ đã làm một phần có thể giữ trạng thái thực hiện “một phần” và ghi phần còn lại bị thu hồi, không ép thành “chưa thực hiện”.

### 6.3. Khóa chống làm trùng và chống thu trùng khác nhau

Khóa chống làm trùng dựa trên định danh chỉ định, phần công việc và quyền nhận việc đang có hiệu lực. Khóa chống thu trùng dựa trên dòng phí, loại giao dịch và mã thao tác. Cùng mã dịch vụ có thể xuất hiện hợp lệ nhiều lần trong một lượt, nên không dùng cặp “người bệnh + mã dịch vụ” làm khóa duy nhất cho mọi trường hợp.

Yêu cầu áp dụng gửi lại với cùng `operationKey` và cùng nội dung phải trả về cùng hồ sơ/dòng thay thế, không tạo thêm. Cùng khóa nhưng khác phạm vi hoặc quyết định phải bị từ chối để đối chiếu. Các lần hoàn tiền cũng cần khóa riêng và mã giao dịch bên thanh toán; bấm lại nút hoặc nhận lại thông điệp không tạo một lần hoàn mới.

Nếu nhiều hệ thống tham gia, lưu yêu cầu phát sự kiện cùng thay đổi nghiệp vụ, theo dõi từng bên nhận và cho phép gửi lại có kiểm soát. Khi có lỗi, trạng thái phải thể hiện đang chờ đối soát. Không báo thành công chỉ vì hệ thống trung tâm đã đổi trạng thái, cũng không tự xóa các dấu vết vì chưa nhận được phản hồi.

## 7. Ví dụ hoàn chỉnh: chưa làm, đã thu tiền

### 7.1. Dữ kiện và giả định

- Hồ sơ `NB-GD-009`, lịch `LH-GD-009`, lượt `LUOT-GD-009` là ba đối tượng riêng.
- Chỉ định cũ `CD-GD-091/v4`: mã giả lập `DV-GD-A`, số lượng 2 đơn vị, giá 450.000 đồng/đơn vị. Tổng phí 900.000 đồng.
- Bộ phận thực hiện xác nhận chưa làm đơn vị nào và đã chặn nhận việc mới cho cả hai đơn vị.
- Phân bổ được xác nhận trong dữ kiện giả lập: người bệnh 270.000 đồng, bên chi trả mô phỏng 630.000 đồng. Người bệnh đã nộp đủ 270.000 đồng; bên chi trả chưa trả tiền, hồ sơ cũ chưa gửi.
- Quyết định `QD-GD-009/v2` đã được phê duyệt bởi vai trò hợp lệ yêu cầu thay cả hai đơn vị A bằng hai đơn vị `DV-GD-B`. Không đưa ra lý do hoặc tiêu chí chuyên môn để chọn B.
- Dòng mới `CD-GD-092`: 2 × 350.000 = 700.000 đồng. Phân bổ mới đã được xác nhận riêng trong dữ kiện: người bệnh 210.000 đồng, bên chi trả 490.000 đồng.
- Không có thuế, phí phạt, chiết khấu hoặc khoản khác. Ví dụ dùng phương án hoàn toàn bộ khoản thu cũ rồi thu khoản mới, không giả định chuyển cọc tự động.

Các tỷ lệ trên chỉ là dữ liệu bài tập, không phải chính sách bảo hiểm thực tế. Có quyết định thay dịch vụ không đồng nghĩa dịch vụ mới được bên chi trả chấp nhận. Trong vận hành thật phải kiểm tra điều kiện và phiên bản xác nhận riêng.

### 7.2. Diễn tiến và điểm thiết kế

1. **Tiếp nhận:** Nhân viên điều phối khởi tạo `TT-GD-009`, đính kèm đúng `QD-GD-009/v2`, chỉ định cũ và phiên bản 4. Hệ thống kiểm tra quyền, nguồn và hiệu lực.
2. **Đóng băng phần còn lại:** Đơn vị thực hiện xác nhận 0/2 đã làm; khóa cả hai đơn vị và gửi biên nhận. Nếu nhận được xác nhận bắt đầu việc đến muộn, dừng áp dụng để đối chiếu trước khi giải phóng dòng mới.
3. **Tạo dòng có kiểm soát:** Sinh `CD-GD-092` ở trạng thái giữ, liên kết thay `CD-GD-091` cho đúng hai đơn vị, dùng mã B và số lượng từ quyết định. Dòng cũ giữ nguyên mã A và lịch sử.
4. **Bàn giao:** Thu hồi phần cũ, hủy giữ lịch cũ theo quy trình, tạo/giữ lịch mới nếu cần; nơi nhận việc mới xác nhận. Giải phóng dòng mới chỉ sau khi các điều kiện vận hành bắt buộc đã thỏa mãn.
5. **Điều chỉnh phí:** Ghi điều chỉnh giảm toàn bộ 900.000 đồng của dòng cũ theo loại chứng từ phù hợp; tạo phí mới 700.000 đồng. Không xóa giao dịch thu cũ khỏi sổ.
6. **Thu–hoàn:** Người có quyền duyệt và thực hiện hoàn 270.000 đồng cho đúng bên đã nộp theo chứng từ gốc; xác minh trạng thái hoàn. Lập khoản thu mới 210.000 đồng. Nếu hoàn thất bại, ghi khoản còn phải hoàn thay vì đánh dấu đã xong.
7. **Bên chi trả:** Hủy dự kiến 630.000 đồng của dòng cũ trước khi gửi hồ sơ; tạo khoản của dòng mới 490.000 đồng theo bằng chứng phân bổ mới. Vì chưa nhận tiền của bên chi trả, không tạo giao dịch hoàn 630.000 đồng.
8. **Đối soát:** Xác nhận dòng cũ không còn phần có thể nhận việc, dòng mới chỉ sinh một lần, các chứng từ điều chỉnh/hoàn/thu khớp và audit có đủ căn cứ rồi mới đóng hồ sơ thay thế.

### 7.3. Bảng đối chiếu cuối tình huống

| Khoản | Ban đầu | Điều chỉnh do thay | Cuối cùng |
|---|---:|---:|---:|
| Phí dòng A | 900.000 | -900.000 | 0 |
| Phí dòng B | 0 | +700.000 | 700.000 |
| Nghĩa vụ người bệnh | 270.000 | -270.000 + 210.000 | 210.000 |
| Nghĩa vụ bên chi trả mô phỏng | 630.000 | -630.000 + 490.000 | 490.000 |
| Tiền người bệnh thực nộp ròng | 270.000 | -270.000 hoàn + 210.000 thu | 210.000 |
| Tiền thực nhận từ bên chi trả | 0 | 0 | 0 |

Kiểm tra: phí ròng 700.000 = 210.000 + 490.000. Tiền thực nhận ròng 210.000; khoản bên chi trả còn phải thanh toán theo dữ kiện là 490.000. Chỉ khi cả hai giao dịch hoàn và thu được xác nhận thành công mới dùng cột tiền cuối cùng như trên.

Nếu dòng cũ đã có hóa đơn phát hành hoặc hồ sơ bên chi trả đã gửi/được thanh toán, dùng luồng điều chỉnh tương ứng và giữ liên kết tới chứng từ gốc. Không suy từ bảng trên rằng luôn được xóa hóa đơn, thu hồi hồ sơ đã duyệt hay tự bù trừ khác bên nộp.

### 7.4. Tiêu chí nghiệm thu cho tình huống

- Từ `CD-GD-092` truy được `CD-GD-091/v4`, `TT-GD-009` và `QD-GD-009/v2`; từ dòng cũ thấy dòng mới cùng phần bị thay.
- Gửi lại yêu cầu áp dụng không tăng số chỉ định mới, số dòng phí hoặc số giao dịch hoàn.
- Sau điểm chặn có hiệu lực, yêu cầu bắt đầu hai đơn vị cũ bị từ chối ở hệ thống nhận việc và có log kết quả.
- Một thông điệp cũ đến muộn không tự mở lại dòng A. Nếu chứng minh công việc đã xảy ra trước điểm chặn, phát sinh đối soát có thẩm quyền.
- Dòng A không còn phí ròng; dòng B có 700.000 đồng; tiền và phần bên chi trả khớp bảng sau khi các giao dịch thành công.
- Chỉ nhân sự có quyền xem phần hồ sơ cần thiết; người không có quyền không mở được quyết định hoặc xem chi tiết nhạy cảm qua nhật ký.

### 7.5. Vì sao chọn ba điểm thiết kế này?

1. **Tạo dòng mới, giữ dòng cũ và phiên bản quyết định:** Nếu chỉ sửa mã A thành B, khoản thu cũ và sự kiện đã phát hành không còn căn cứ rõ ràng. Liên kết `CD-GD-092 → CD-GD-091/v4`, kèm phạm vi và `QD-GD-009/v2`, cho phép kiểm toán tái dựng chính xác quyết định đã được thi hành thay vì đọc một tài liệu “mới nhất” có thể đã đổi.
2. **Tách tạo dòng khỏi giải phóng:** Một dòng mới tồn tại chưa chứng minh nơi cũ đã ngừng nhận việc. Trạng thái giữ và biên nhận chặn tại nơi thực hiện bảo vệ khoảng chuyển tiếp; khi thông điệp đến muộn, hồ sơ có điểm dừng để đối chiếu mà không xóa công việc đã xảy ra.
3. **Tách điều chỉnh phí, hoàn tiền và phân bổ bên chi trả:** Phí cũ về 0 không có nghĩa 270.000 đồng đã trở lại người nộp. Theo dõi ba luồng riêng cho phép thấy khoản chờ hoàn, khoản phải thu 490.000 đồng và điều kiện đóng thực sự; không sinh hoàn tiền cho bên chưa từng trả.

## 8. Nhánh ngoại lệ: đã làm một phần

Nhánh này **độc lập** với số liệu kết thúc ở mục 7, không cộng hai kết quả với nhau.

Giữ dữ kiện đầu của dòng A: 2 đơn vị × 450.000 đồng, người bệnh đã nộp 270.000 đồng. Tuy nhiên, đơn vị thực hiện xác nhận đã làm **1 đơn vị**. Một quyết định được phê duyệt cho nhánh này chỉ cho thay **1 đơn vị chưa làm** bằng 1 đơn vị B giá 350.000 đồng. Dữ kiện phân bổ được xác nhận cho phần A giữ lại là người bệnh 135.000 đồng và bên chi trả 315.000 đồng; cho B mới là 105.000 đồng và 245.000 đồng.

Cách ghi nhận:

- Giữ 1 đơn vị A đã làm cùng tác vụ/kết quả và phí 450.000 đồng.
- Thu hồi đúng 1 đơn vị A chưa làm, điều chỉnh giảm 450.000 đồng; không xóa cả dòng cũ rồi tạo lại phần đã làm.
- Tạo B mới cho đúng 1 đơn vị được phép, phí 350.000 đồng, liên kết thay phần còn lại của A.
- Theo phương án hoàn khoản cũ thuộc phần bị hủy rồi thu khoản mới: hoàn 135.000 đồng cho người bệnh, thu 105.000 đồng cho B.
- Phí ròng = 450.000 + 350.000 = **800.000 đồng**. Người bệnh chịu 135.000 + 105.000 = **240.000 đồng**; bên chi trả chịu 315.000 + 245.000 = **560.000 đồng**.
- Tiền người bệnh thực nộp ròng khi các giao dịch đã thành công = 270.000 - 135.000 + 105.000 = **240.000 đồng**. Bên chi trả chưa trả tiền nên không phát sinh hoàn tiền cho bên này.

Nếu tác vụ không thể chia theo đơn vị như giả định, không được tự lấy một nửa số tiền hoặc số lượng làm phần đã thực hiện. Chuyển người có thẩm quyền xác định phạm vi và căn cứ tính phí được phép, giữ hồ sơ ở trạng thái chờ xử lý. Việc một phần đã làm có được sử dụng trong bước tiếp theo hay không cũng không do hệ thống hành chính tự quyết định.

## 9. Ngoại lệ, quyền xử lý và trạng thái chờ

| Tình huống | Cách xử lý cần đặc tả | Không được làm |
|---|---|---|
| Quyết định thiếu mã mới, sai hồ sơ hoặc không xác minh được nguồn | Trả về bổ sung/xác minh; chưa áp dụng thay thế | Chọn mã “gần giống” từ danh mục |
| Quyết định v2 bị thu hồi hoặc có v3 trước khi giải phóng | Giữ dòng mới, kiểm tra hiệu lực và đối chiếu lại phạm vi; lưu cả phiên bản đã từng sử dụng | Âm thầm trỏ liên kết cũ sang v3 |
| Thu hồi quyết định sau khi dòng mới đã được thực hiện | Mở hồ sơ xử lý mới có thẩm quyền, bảo toàn sự kiện đã xảy ra | Quay ngược toàn bộ lịch sử bằng nút hoàn tác |
| Hai người cùng thay một phần của A | Kiểm tra phiên bản và khóa phạm vi; một yêu cầu thắng, yêu cầu còn lại nhận xung đột | Tạo hai dòng B rồi để thu ngân tự chọn |
| Nơi thực hiện ngoại tuyến hoặc còn phiếu giấy | Giữ dòng mới theo điều kiện chặn trùng; điều phối xác minh bằng kênh được phê duyệt và lưu bằng chứng | Coi hết thời gian chờ là đã dừng thành công |
| Có kết quả cũ đến muộn | Lưu đúng chỉ định nguồn, đưa vào đối soát khi xung đột | Đổi mã kết quả sang dòng mới để khớp màn hình |
| Đã ngừng A nhưng chưa tạo được B | Hiển thị gián đoạn đang xử lý, thử lại với khóa thao tác; chuyển người có quyền quyết định bước tiếp | Tự mở lại A hoặc đổi sang mã khác |
| Hoàn tiền thất bại hoặc trạng thái không rõ | Tra theo mã giao dịch, ghi khoản chờ hoàn và người phụ trách, đối soát trước khi thử lại | Đánh dấu đã hoàn hoặc gửi lệnh hoàn khác không kiểm tra |
| Bên chi trả chưa xác nhận B | Tách “chờ xác nhận chi trả” khỏi hiệu lực quyết định; xử lý theo chính sách được phê duyệt | Tự chuyển toàn bộ sang người bệnh hoặc giữ nguyên quyền lợi của A |
| Hồ sơ cũ đã gửi/được trả tiền | Tạo yêu cầu điều chỉnh/thu hồi theo quy trình bên chi trả; theo dõi xác nhận và nghĩa vụ hoàn nếu có | Tạo dòng mới trong khi giữ nguyên yêu cầu thanh toán trùng cho phần cũ |

Không quy định một quy tắc chung rằng phải hoàn tiền xong mới được bắt đầu dòng mới. Điều kiện giải phóng do quy trình có thẩm quyền xác định và phải tách khỏi trạng thái tài chính. Tuy nhiên, hồ sơ thay thế tổng thể chưa được đóng nếu còn khoản hoàn, hồ sơ điều chỉnh hoặc xung đột chưa khép.

## 10. Audit, nguồn gốc và quyền truy cập

### 10.1. Phải trả lời được những câu hỏi nào?

- Ai khởi tạo, ai phê duyệt nội dung, ai xác nhận phần đã làm, ai phê duyệt hoàn tiền và ai thực hiện hoàn?
- Tại thời điểm áp dụng, quyết định phiên bản nào và vai trò nào cho phép thao tác?
- Đối tượng nào, phần nào, phiên bản trước/sau nào đã thay đổi?
- Điểm chặn phần cũ được nơi nào xác nhận? Dòng mới được giải phóng lúc nào và dựa trên điều kiện nào?
- Thông điệp nào đã gửi, nơi nào đã xác nhận, lần nào bị từ chối hoặc xử lý trùng?
- Phí và dòng tiền nào được điều chỉnh, bên nào còn nghĩa vụ, giao dịch nào chưa xác định kết quả?

Nhật ký cần có định danh sự kiện, hồ sơ thay thế, tương quan giữa hệ thống, người/vai trò, thời điểm sự kiện và thời điểm hệ thống nhận, đối tượng/phiên bản, hành động, kết quả và lý do. Ghi cả thao tác bị từ chối, xung đột và yêu cầu gửi lại; không chỉ ghi trường hợp thành công.

HL7 FHIR R4 phân biệt `Provenance` để mô tả hoạt động, nguồn và tác nhân tạo/sửa một phiên bản tài nguyên với `AuditEvent` dùng cho nhật ký sự kiện và kiểm soát truy cập. Có thể dùng hai góc nhìn này để thiết kế truy vết nguồn quyết định và nhật ký thao tác riêng. [HL7 FHIR R4 Provenance](https://hl7.org/fhir/R4/provenance.html), [HL7 FHIR R4 AuditEvent](https://hl7.org/fhir/R4/auditevent.html)

### 10.2. Kiểm soát dữ liệu và trách nhiệm

- Điều phối chỉ xem thông tin cần cho việc thay và bàn giao; thu ngân xem căn cứ tài chính phù hợp, không mặc nhiên truy cập toàn bộ nội dung chuyên môn.
- Nhật ký dùng mã tham chiếu và mô tả tối thiểu cần thiết, tránh sao chép nguyên nội dung nhạy cảm vào trường lý do hoặc thông báo lỗi.
- Bản ghi nguồn quyết định được quản lý phiên bản và quyền xem riêng; liên kết không được trở thành đường vòng bỏ qua quyền của tài liệu nguồn.
- Bảo vệ nhật ký khỏi sửa/xóa tùy tiện; khi cần sửa một sai sót nghiệp vụ, ghi sự kiện điều chỉnh có quan hệ với sự kiện cũ. Thời hạn lưu và quyền kiểm tra theo chính sách được phê duyệt.
- Có chủ sở hữu cho các hàng đợi “chờ dừng việc”, “chờ hoàn”, “chờ điều chỉnh bên chi trả”; trạng thái chờ phải đi kèm thời điểm kiểm tra và bước xử lý tiếp theo.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Sửa mã trực tiếp trên dòng đã phát hành | Không giải thích được đã yêu cầu gì và thu tiền theo căn cứ nào | Giữ dòng nguồn và phiên bản, tạo dòng thay thế có phạm vi |
| Coi thay dịch vụ là hủy cả lượt | Mất liên kết với dịch vụ khác không bị ảnh hưởng | Tác động đúng dòng/phần và các đối tượng phụ thuộc được xác định |
| Chỉ gửi thông báo dừng mà không chờ xác nhận | Đơn vị cũ và mới có thể cùng nhận việc | Xác nhận tại điểm nhận/bắt đầu việc, giữ dòng mới khi chưa đủ bằng chứng |
| Hủy toàn bộ dòng đã làm một phần | Mất kết quả, mất phí hợp lệ hoặc hoàn quá số tiền cần hoàn | Giữ phần đã làm, tách phần còn lại và căn cứ tính phí |
| Dùng liên kết thay thế như bằng chứng tương đương chuyên môn | Tự suy diễn cách sử dụng kết quả cũ | Chỉ dùng liên kết để truy vết; mọi quyết định chuyên môn là đầu vào có thẩm quyền |
| Nhân bản phân bổ bên chi trả từ A sang B | Hồ sơ thanh toán có thể không được chấp nhận | Kiểm tra phân bổ và xác nhận mới; thể hiện trạng thái chờ |
| Xóa khoản thu khi hủy phí | Không đối chiếu được tiền thật đã nhận/chưa hoàn | Giữ thu gốc, lập điều chỉnh và giao dịch hoàn có liên kết |
| Cho gửi lại lệnh tạo/hoàn bằng khóa mới tùy ý | Sinh dòng thay thế hoặc hoàn tiền nhiều lần | Quy định khóa ổn định, đối chiếu kết quả chưa rõ trước khi thao tác lại |
| Đóng yêu cầu ngay khi B được tạo | Che khuất lịch cũ, khoản hoàn hoặc hồ sơ thanh toán còn mở | Dùng điều kiện đóng bao phủ vận hành, tích hợp, tài chính và audit |

## Bài thực hành

Các bài dưới đây là bốn ca độc lập, không cộng số lượng, số tiền hoặc dùng quyết định của bài này cho bài khác. Mã dịch vụ mới là dữ kiện đã có sẵn trong quyết định giả lập, không yêu cầu người học lựa chọn dịch vụ.

### Bài 1. Phân loại thay đổi trước khi thao tác

**Đầu vào:** Chỉ định `CD-GD-150/v2` chưa thực hiện và đã phát hành cho nơi nhận. Có ba yêu cầu độc lập: (a) sửa “Quầy tiếp nhân” thành “Quầy tiếp nhận” trong nhãn hành chính chỉ để hiển thị, không dùng cho định tuyến, thực hiện, tính phí hoặc phân quyền; (b) quyết định `QD-GD-150/v1` đã được xác minh nguồn, quyền và hiệu lực, cho thay toàn bộ 1 đơn vị `DV-GD-M` bằng 1 đơn vị `DV-GD-N`; (c) sửa giá áp sai từ 500.000 đồng về 480.000 đồng theo căn cứ giá được xác nhận, không đổi dịch vụ hay số lượng. Cơ sở có các vai trò quản trị metadata, điều phối theo quyết định và kế toán điều chỉnh phí, mỗi vai trò chỉ có quyền tương ứng.

**Đầu ra cần nộp:** Lập bảng ba dòng gồm loại luồng, cách giữ/tạo định danh chỉ định, vai trò được thao tác và bằng chứng phải lưu. Với yêu cầu (a), nêu thêm cách xử lý thông tin đã phát hành mà không tạo dịch vụ thay thế giả.

### Bài 2. Quyết định đổi phiên bản khi đang giữ dòng mới

**Đầu vào:** `CD-GD-220/v5` có 2 đơn vị `DV-GD-K` chưa làm. Hồ sơ `TT-GD-220` đang giữ dòng mới `CD-GD-221`, được tạo từ `QD-GD-220/v2` cho thay hai đơn vị K bằng hai đơn vị `DV-GD-L`. Trước khi giải phóng, kho nguồn xác nhận v2 đã bị thu hồi và có v3, nhưng nhân viên tiếp nhận đang thao tác không có quyền xem v3 hoặc phê duyệt nội dung; thu ngân chỉ có quyền xem phần tài chính. Chưa có thông tin được phê duyệt về phạm vi v3.

**Đầu ra cần nộp:** Viết quyết định vận hành hiện tại, năm nhóm dữ liệu cần người có quyền đối chiếu trước khi đi tiếp, và hai tiêu chí Given–When–Then kiểm tra quyền truy cập. Chỉ ra liên kết nào phải giữ nguyên và vì sao không tự lấy v3 hoặc tự mở lại dòng cũ.

### Bài 3. Chặn trùng qua hai nơi nhận và lệnh gửi lại

**Đầu vào:** `CD-GD-330/v8` gồm hai đơn vị `DV-GD-P`, chưa có đơn vị nào được xác nhận đã làm. `QD-GD-330/v1` được xác minh hợp lệ, cho thay cả hai đơn vị bằng hai đơn vị `DV-GD-Q`. Lệnh áp dụng dùng khóa `TT-GD-330-APPLY-v1`, đã tạo `CD-GD-331` ở trạng thái giữ. Nơi nhận `NOI-GD-1` đã xác nhận chặn; `NOI-GD-2` ngoại tuyến và chưa xác nhận. Sau đó lần lượt nhận: lệnh áp dụng gửi lại cùng khóa/cùng nội dung; lệnh cùng khóa nhưng sửa số lượng thành 3; thông điệp từ nơi 2 báo một đơn vị P đã được làm trước điểm chặn trong khi hệ thống trung tâm chưa có sự kiện này.

**Đầu ra cần nộp:** Lập bảng xử lý cho bốn trạng thái/sự kiện: nơi 2 chưa xác nhận và ba thông điệp tiếp theo. Ghi trạng thái dòng mới, kết quả xử lý, phần bằng chứng cần lưu. Viết hai tiêu chí Given–When–Then: không tạo trùng khi gửi lại và không giải phóng khi còn xung đột thực hiện. Không tự quyết định sử dụng kết quả P cho Q.

### Bài 4. Tổng hợp phần đã làm, hoàn tiền và đóng hồ sơ

Một lượt giả lập có chỉ định `CD-GD-120/v6` gồm 3 đơn vị `DV-GD-X`, giá 200.000 đồng/đơn vị. Đã thực hiện 1 đơn vị; hai đơn vị còn lại chưa làm nhưng một nơi nhận chưa gửi xác nhận chặn. Người bệnh đã nộp 180.000 đồng cho cả dòng; phần bên chi trả là 420.000 đồng, chưa gửi hồ sơ và chưa nhận tiền.

Quyết định `QD-GD-120/v1` đã được phê duyệt, chỉ cho thay 2 đơn vị chưa làm bằng 2 đơn vị `DV-GD-Y` giá 150.000 đồng/đơn vị. Dữ kiện phân bổ đã xác nhận cho đơn vị X giữ lại: người bệnh 60.000 đồng, bên chi trả 140.000 đồng. Phân bổ cho hai đơn vị Y mới: người bệnh 90.000 đồng, bên chi trả 210.000 đồng. Không có khoản thuế, phí hay chiết khấu khác.

1. Liệt kê dữ liệu và quyền cần kiểm tra trước khi áp dụng. Khi chưa có xác nhận chặn của nơi nhận, dòng mới được ở trạng thái nào?
2. Vẽ quan hệ hồ sơ, lượt, chỉ định cũ, phần đã làm, chỉ định mới và quyết định. Phần nào không được xóa hoặc gắn lại nguồn?
3. Tính phí ròng, nghĩa vụ mỗi bên và tiền người bệnh nộp ròng nếu hoàn phần thu cũ thuộc hai đơn vị bị thay rồi thu tiền Y mới. Không tạo tiền hoàn cho bên chi trả khi chưa nhận tiền.
4. Viết ít nhất ba trường hợp kiểm thử: gửi lệnh áp dụng hai lần; xác nhận đã làm đến muộn; hoàn tiền có kết quả chưa rõ.
5. Nêu điều kiện để đóng hồ sơ thay thế tổng thể.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**Bài 1. Phân loại thay đổi**

| Yêu cầu | Luồng và định danh | Vai trò và bằng chứng |
|---|---|---|
| (a) Sửa nhãn chỉ để hiển thị | Sửa metadata, giữ định danh `CD-GD-150`; lưu phiên bản sau sửa | Vai trò quản trị metadata; lưu giá trị trước/sau, lý do, người và vai trò, phiên bản. Theo dõi bản cập nhật/đính chính đến nơi đã nhận nếu chính sách yêu cầu để không tồn tại hai nhãn khó đối chiếu |
| (b) Thay M bằng N theo quyết định | Hồ sơ thay thế, bảo toàn dòng nguồn; tạo dòng mới có liên kết tới `CD-GD-150/v2` và đúng một đơn vị được thay | Điều phối có quyền thi hành; giữ `QD-GD-150/v1`, bằng chứng nguồn/thẩm quyền/hiệu lực và xác nhận chặn trước khi giải phóng |
| (c) Giá áp sai | Điều chỉnh tài chính có liên kết dòng phí/chứng từ gốc, giữ dịch vụ và định danh chỉ định | Kế toán có quyền; lưu căn cứ giá, phê duyệt, điều chỉnh giảm 20.000 đồng và kết quả xử lý chứng từ/tiền nếu liên quan |

Giảm nghĩa vụ phí 20.000 đồng chưa chứng minh có tiền cần hoàn, vì đầu vào không cho biết đã thu bao nhiêu. Không tạo chỉ định mới cho (a) hoặc (c): chúng không phê duyệt một phạm vi dịch vụ khác.

**Bài 2. Đổi phiên bản quyết định**

- Giữ `CD-GD-221` chưa giải phóng, chuyển `TT-GD-220` sang chờ đối chiếu có người phụ trách. Không tự mở lại K: tình trạng quyết định mới và trạng thái tại nơi thực hiện chưa được xác minh đủ.
- Năm nhóm cần đối chiếu là: (1) nguồn và bằng chứng thu hồi v2; (2) định danh/phiên bản cố định, phê duyệt, thẩm quyền và hiệu lực v3; (3) hồ sơ/lượt/chỉ định nguồn và phiên bản hiện tại; (4) phạm vi được v3 cho phép cùng phần đã/đang làm và xác nhận chặn; (5) tác động tới dòng mới, lịch, tác vụ và tài chính theo quyền tương ứng. Phạm vi v3 chưa biết nên không tự suy ra K vẫn phải đổi sang L.
- Giữ liên kết lịch sử `CD-GD-221 → CD-GD-220/v5` và căn cứ từng dùng là `QD-GD-220/v2`; ghi sự kiện thu hồi và đối chiếu tiếp theo. Nếu được áp dụng v3, lưu căn cứ áp dụng mới như một bước có phiên bản, không sửa quá khứ thành v3 đã được dùng từ đầu.
- **Kiểm tra quyền 1:** Given nhân viên tiếp nhận không được xem v3, When mở liên kết v3 từ hồ sơ thay thế, Then từ chối xem nội dung và ghi sự kiện truy cập bị từ chối, không rò nội dung qua thông báo lỗi.
- **Kiểm tra quyền 2:** Given thu ngân chỉ có quyền tài chính, When mở căn cứ điều chỉnh và yêu cầu phê duyệt phạm vi thay, Then chỉ cho xem dữ liệu tài chính trong quyền và từ chối thao tác phê duyệt phạm vi. Liên kết tài liệu không cấp thêm quyền chuyên môn.

**Bài 3. Chặn trùng và lệnh gửi lại**

| Trạng thái/sự kiện | Dòng mới và kết quả | Bằng chứng cần giữ |
|---|---|---|
| Nơi 2 chưa xác nhận | `CD-GD-331` tiếp tục giữ; có người phụ trách xác minh theo kênh được phê duyệt | Danh sách nơi nhận, lần gửi, biên nhận nơi 1, trạng thái thiếu nơi 2 và bước tiếp theo |
| Cùng khóa/cùng nội dung | Trả về cùng `TT-GD-330` và `CD-GD-331`, không tạo thêm dòng hoặc khoản phí | Khóa, dấu nhận diện nội dung, kết quả lần gốc và lần gửi lại |
| Cùng khóa/khác số lượng | Từ chối xung đột nội dung, không biến hai đơn vị đã duyệt thành ba | Phạm vi gốc, yêu cầu mới, quyết định v1, người gửi và kết quả từ chối |
| Thông điệp báo đã làm đến muộn | Giữ dòng mới, đối chiếu thực tế và phạm vi với người có quyền; không xóa công việc P, không tự thay tiếp cả hai đơn vị | Chỉ định nguồn, đơn vị thực hiện, thời điểm xảy ra/nhận, chứng cứ trước điểm chặn và kết quả đối soát |

- **Kiểm tra 1:** Given lần gốc đã tạo `CD-GD-331`, When gửi lại cùng khóa và nội dung, Then số dòng thay thế vẫn là một, trả về kết quả gốc; vì gửi lại không phải quyết định thay thế lần nữa.
- **Kiểm tra 2:** Given một nơi chưa xác nhận chặn hoặc có sự kiện đã làm chưa đối chiếu, When yêu cầu giải phóng `CD-GD-331`, Then bị chặn và ghi lý do/người xử lý. Trạng thái trung tâm không thay cho bằng chứng nơi thực hiện.

**Bài 4. Tổng hợp phần đã làm, hoàn tiền và đóng hồ sơ**

1. Kiểm tra nguồn/phiên bản/hiệu lực quyết định, người phê duyệt, quyền thao tác, chủ thể/lượt, phiên bản 6, phạm vi hai đơn vị, thực hiện thực tế và căn cứ phân bổ tài chính. Dòng mới có thể được tạo ở trạng thái giữ theo thiết kế, nhưng chưa được giải phóng khi chưa đủ xác nhận chặn và các điều kiện bắt buộc khác; thiếu xác nhận có nghĩa chưa chứng minh đã kiểm soát trùng.
2. Quan hệ cần có: hồ sơ người bệnh → lượt; lượt → chỉ định X; tác vụ/kết quả của đơn vị X đã làm → chỉ định X; chỉ định Y mới → thay hai đơn vị chưa làm của X; hồ sơ thay thế → chỉ định nguồn cùng phiên bản và `QD-GD-120/v1`. Giữ một đơn vị X đã làm cùng tác vụ/kết quả và phí 200.000 đồng; không gắn kết quả X thành kết quả Y vì đó là nguồn gốc khác.
3. Phí ròng = 200.000 + 2 × 150.000 = **500.000 đồng**. Người bệnh chịu 60.000 + 90.000 = **150.000 đồng**; bên chi trả chịu 140.000 + 210.000 = **350.000 đồng**. Phần người bệnh đã nộp cho hai đơn vị X bị thay = 180.000 - 60.000 = **120.000 đồng**. Hoàn 120.000 rồi thu 90.000, tiền nộp ròng = 180.000 - 120.000 + 90.000 = **150.000 đồng** khi các giao dịch thành công. Bên chi trả chưa trả nên chỉ giảm nghĩa vụ X 280.000 đồng và ghi nghĩa vụ Y 210.000 đồng, không lập hoàn tiền 280.000 đồng. Phí ròng 500.000 đồng khớp tổng nghĩa vụ 150.000 + 350.000 đồng.
4. Ba trường hợp kiểm thử: gửi hai lần cùng khóa/cùng nội dung phải trả cùng dòng thay thế, không tăng phí; nhận xác nhận đã làm đến muộn phải giữ nguồn X và đưa vào đối chiếu phạm vi/thời điểm trước khi giải phóng; hoàn chưa rõ kết quả phải tra mã giao dịch và đối soát trước khi thử lại, không coi là thất bại để hoàn lần nữa. Các kiểm tra này bảo vệ cả công việc lẫn dòng tiền trước thông điệp lặp hoặc chậm.
5. Chỉ đóng khi phần cũ đã bị chặn/thu hồi đúng phạm vi, dòng mới có liên kết và bàn giao hợp lệ, lịch và tác vụ không còn chồng trùng chưa xử lý, phí/thu–hoàn/bên chi trả được đối soát, audit đủ và không còn đầu việc treo thuộc hồ sơ. Dòng mới đã tạo hoặc đã được giải phóng chỉ phản ánh một phần tiến độ, không đáp ứng mọi điều kiện đóng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao đổi lịch hẹn không tự phê duyệt một mã dịch vụ khác trong cùng lượt?
2. Liên kết `replaces` chứng minh điều gì và không chứng minh điều gì về kết quả của dịch vụ cũ?
3. Vì sao một người được phê duyệt nội dung dịch vụ vẫn có thể không được duyệt hoàn tiền?
4. Trong FHIR R4, có thể gửi `replaced` làm giá trị chuẩn của `ServiceRequest.status` không? Phải tách điều gì khi ánh xạ trạng thái nội bộ?
5. Vì sao audit cần cả thời điểm sự kiện xảy ra và thời điểm hệ thống nhận sự kiện?
6. Khoản hoàn cho người bệnh đã thành công nhưng hồ sơ điều chỉnh bên chi trả vẫn chờ xác nhận. Có thể đóng hồ sơ thay thế tổng thể chỉ vì tiền người bệnh đã khớp không?

<details>
<summary>Đáp án gợi ý cho sáu câu tự kiểm tra</summary>

1. Lịch hẹn quản lý thời điểm/nguồn lực, còn chỉ định quản lý nội dung và phạm vi được phép làm. Đổi lịch không cung cấp nguồn, thẩm quyền hay mã dịch vụ mới của quyết định thay thế, nên phải giữ ràng buộc với chỉ định hợp lệ.
2. `replaces` ghi quan hệ yêu cầu mới thay yêu cầu nguồn. Nó không xác nhận tương đương chuyên môn và không cho phép đổi nguồn kết quả; kết quả cũ vẫn gắn với chỉ định và thực hiện đã tạo ra nó.
3. Phê duyệt nội dung, điều phối và tài chính là các phạm vi quyền khác nhau. Phân tách chúng giúp ngăn một quyết định nội dung trở thành quyền tự ý chuyển tiền hoặc sửa chứng từ; vai trò kiêm nhiệm nếu được phép vẫn phải được ghi rõ và kiểm soát.
4. Không. Tập trạng thái R4 có `revoked` nhưng không có `replaced`; cần ánh xạ trạng thái theo ngữ nghĩa của yêu cầu và lưu quan hệ `replaces` riêng. Với thay một phần, phải đặc tả phần giữ lại/phần bị thu hồi thay vì mặc nhiên thu hồi cả yêu cầu.
5. Một sự kiện làm trước điểm chặn có thể đến sau điểm chặn. Giữ hai mốc cùng chứng cứ nguồn giúp đối chiếu đúng diễn tiến và phát hiện xung đột; thứ tự nhận thông điệp không đủ để kết luận công việc chưa từng xảy ra.
6. Không. Nghĩa vụ và hồ sơ của bên chi trả là luồng riêng; chưa có xác nhận nghĩa là còn đầu việc thuộc hồ sơ. Giữ trạng thái chờ đối soát và người phụ trách đến khi luồng đó được xử lý theo quy trình.

</details>

## Checklist trước khi xuất bản

- [ ] Đã phân biệt sửa metadata, thay phạm vi và điều chỉnh tài chính.
- [ ] Mã dịch vụ mới, số lượng và phần được thay đến từ quyết định được phê duyệt, không phải gợi ý tự động.
- [ ] Đã xác định nguồn, thẩm quyền, hiệu lực và phiên bản cố định của quyết định.
- [ ] Hồ sơ, lịch, lượt, chỉ định, tác vụ, kết quả và chứng từ được tách định danh.
- [ ] Dòng cũ và phần đã làm vẫn truy xuất được; liên kết cũ/mới không có vòng và không chồng phạm vi.
- [ ] Có điểm chặn tại nơi nhận việc, kiểm tra phiên bản và điều kiện giải phóng dòng mới.
- [ ] Có xử lý lệnh gửi lại, thông điệp đến muộn, nơi nhận ngoại tuyến và kết quả giao dịch chưa rõ.
- [ ] Có quy trình hủy/điều chỉnh phí và hoàn tiền riêng, không xóa lịch sử thu.
- [ ] Phần người bệnh, bên chi trả, tiền thực nhận và nghĩa vụ còn lại được đối chiếu độc lập.
- [ ] Có chủ sở hữu cho ngoại lệ, bằng chứng audit, quyền xem theo vai trò và điều kiện đóng hồ sơ tổng thể.

## Tài liệu tham khảo

Các nguồn dưới đây phục vụ mô hình dữ liệu và truy vết, không quyết định quy trình phê duyệt chuyên môn, giá hay quyền lợi chi trả của cơ sở:

1. [HL7 FHIR R4 ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html): yêu cầu dịch vụ, quan hệ `replaces`, trạng thái và ranh giới với tác vụ thực hiện.
2. [HL7 FHIR R4 Provenance](https://hl7.org/fhir/R4/provenance.html): nguồn, tác nhân và hoạt động liên quan đến một phiên bản dữ liệu.
3. [HL7 FHIR R4 AuditEvent](https://hl7.org/fhir/R4/auditevent.html): nhật ký sự kiện và các cân nhắc bảo vệ truy cập nhật ký.

Các khóa thao tác, trạng thái giữ, điều kiện khóa/giải phóng và cách phân bổ tiền trong bài là thiết kế nghiệp vụ minh họa. Khi triển khai cần thống nhất với người chịu trách nhiệm của cơ sở và đặc tả tích hợp, không coi đó là yêu cầu bắt buộc của HL7 FHIR.
