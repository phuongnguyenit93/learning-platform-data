# Ghi nhận ca chưa làm, đang làm, đã làm và chưa có báo cáo

> **Trọng tâm bài học:** Theo dõi một ca bằng năm trục độc lập: thực hiện, dữ liệu đầu ra, báo cáo, chuyển giao và tài chính, để biết chính xác phần nào đã được xác nhận và phần nào còn mở. **Nguyên tắc cốt lõi:** Mọi kết luận phải gắn với đúng việc/lần, nguồn có quyền, phiên bản và mốc dữ liệu; hoàn thành thực hiện không tự chứng minh có báo cáo, đã bàn giao hoặc đã tất toán.

## Mục tiêu học tập

- Phân biệt chưa bắt đầu, đang thực hiện, tạm dừng, hoàn thành và hủy trên đúng mã việc/lần.
- Giải thích vì sao hoàn thành hoạt động khác có bản báo cáo, được phép phát hành, đã chuyển giao và đã thanh toán.
- Lập dòng thời gian có nguồn, phiên bản, thời điểm xảy ra và thời điểm hệ thống biết sự kiện.
- Đưa thiếu báo cáo hoặc mâu thuẫn trạng thái thành công việc có chủ, thay vì sửa trạng thái cho đẹp.
- Đối soát nghĩa vụ và tiền theo từng bên mà không tính thêm vì bản tin đến lại hoặc báo cáo có phiên bản mới.

## 1. Phạm vi: ghi đúng điều đã biết, không làm thay hoạt động thực tế

Trong luồng hình ảnh, một dòng công việc có thể đã được tiếp nhận nhưng chưa bắt đầu; nguồn phụ trách đã xác nhận hoàn thành nhưng hệ thống trung tâm chưa nhận bản báo cáo; một tài liệu đã tồn tại nhưng chưa được phép phát hành. Nếu màn hình dùng chung một nhãn “xong”, người tiếp nhận dễ hứa đã có báo cáo, đơn vị phụ trách dễ mất việc còn chờ và viện phí có thể tính thêm theo một bản sửa tài liệu.

Bài thuộc `BUSINESS_DOMAIN_HEALTHCARE`, vận dụng kiến thức BA đã có trong `BUSINESS_ANALYSIS` vào chuỗi hồ sơ → lịch → lượt → chỉ định → ca/công việc → bản ghi đầu ra → báo cáo → viện phí và bảo hiểm. Trọng tâm là **trạng thái bản ghi, bằng chứng, thời điểm, thẩm quyền và trách nhiệm theo dõi**; không trình bày lại phương pháp BA tổng quát.

> **Ranh giới bắt buộc:** Mọi người, đơn vị, mã, thời điểm, mức tiền và quy tắc trong bài đều giả lập. Dịch vụ A/B/C/D là mã trừu tượng. Xác nhận thuộc chuyên môn chỉ là đầu vào đã có từ nguồn có thẩm quyền. Bài không đưa quy tắc tiến hành ca thực tế, không hướng dẫn vận hành thiết bị, thông số, lựa chọn chỉ định, giải thích ảnh, chẩn đoán hoặc điều trị. Báo cáo chỉ được xem xét ở mức mã, trạng thái phát hành, phiên bản và tham chiếu, không mở nội dung chuyên môn. Không dùng bài để cập nhật hồ sơ hoặc giao dịch thật.

## 2. Một ca hiển thị có nhiều đối tượng khác nhau

“Ca” trên màn hình cần được định nghĩa. Trong bài, đó là **bản ghi theo dõi một phạm vi thực hiện được giao**, không phải hồ sơ người bệnh, không phải toàn bộ lượt và không phải tài liệu báo cáo. Một chỉ định có thể có nhiều phần việc theo thiết kế của cơ sở; ví dụ chính chọn một phần việc cho mỗi chỉ định để kiểm chứng rõ ranh giới.

| Đối tượng | Câu hỏi được trả lời | Mã giả lập | Không được suy ra từ riêng đối tượng |
|---|---|---|---|
| Hồ sơ đại diện người bệnh | Dữ liệu đang nói về chủ thể nào? | `HS-IM05` | Tất cả lịch cùng tên là của cùng người |
| Lịch hẹn | Cam kết bố trí thời gian nào? | `LH-IM05` | Đã có hoạt động thực hiện |
| Lượt dịch vụ | Ngữ cảnh tiếp nhận và phục vụ nào? | `LK-IM05` | Mọi việc thuộc lượt đã kết thúc |
| Chỉ định/yêu cầu | Phạm vi đã được nguồn có quyền xác nhận là gì? | `CD-A` | Đã có người nhận việc hoặc đã bắt đầu |
| Công việc/ca | Phần được giao nào đang ở bước nào? | `CV-A`, lần `LAN-A1` | Đã có báo cáo được phép phát hành |
| Bản ghi đầu ra | Tham chiếu đầu ra nào đã được ghi nhận? | `OUT-A` | Nội dung đã được duyệt hoặc người nhận có quyền xem |
| Báo cáo | Tài liệu nào, phiên bản nào, trạng thái phát hành nào? | `BC-A/v1` | Đã gửi, đã đọc hoặc đã thu đủ tiền |
| Dòng phí và giao dịch | Căn cứ nghĩa vụ và dòng tiền nào? | `PHI-A`, `THU-IM05` | Đã làm dịch vụ chỉ vì có khoản thu |

Một dòng màn hình có thể gom dữ liệu của những đối tượng này để tiện theo dõi. Việc gom để hiển thị không cho phép dùng một trường trạng thái thay thế toàn bộ các nguồn.

Nguồn FHIR R4 phân biệt Task theo dõi công việc, ImagingStudy mô tả thông tin tập đầu ra hình ảnh và DiagnosticReport mô tả bản báo cáo. Bài chỉ sử dụng sự tách biệt đối tượng để tham khảo mô hình dữ liệu, không biến nó thành quy trình chuyên môn bắt buộc. [HL7 FHIR R4: Task](https://hl7.org/fhir/R4/task.html), [ImagingStudy](https://hl7.org/fhir/R4/imagingstudy.html), [DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html).

## 3. Năm trục trạng thái cần giữ riêng

### 3.1. Trục thực hiện

Trong mô hình học tập, trục thực hiện của một lần có các giá trị:

| Giá trị thiết kế | Ý nghĩa dữ liệu | Bằng chứng tối thiểu của ca học tập |
|---|---|---|
| `NOT_STARTED` | Nguồn có trách nhiệm xác nhận lần này chưa bắt đầu | Nguồn, mã việc/lần, phiên bản và xác nhận còn hiệu lực |
| `IN_PROGRESS` | Đã có xác nhận bắt đầu hợp lệ, chưa có kết luận kết thúc hiện hành | Sự kiện bắt đầu và kiểm tra không có bản đính chính thay thế |
| `ON_HOLD` | Nguồn có quyền xác nhận tạm dừng theo phạm vi được phép ghi | Mã sự kiện, lý do hành chính được phép hiển thị, chủ việc tiếp theo |
| `COMPLETED` | Nguồn có quyền xác nhận hoàn thành đúng phạm vi lần | Bằng chứng hoàn thành, mã phạm vi, người xác nhận và phiên bản |
| `CANCELLED` | Hủy đã có hiệu lực theo quyết định và xác nhận liên quan | Quyết định có quyền, phạm vi hủy và căn cứ xác minh phần chưa làm |
| `UNCONFIRMED` | Chưa đủ bằng chứng để xếp vào một giá trị khác | Dữ kiện còn thiếu, hàng đợi và người xác minh |

`UNCONFIRMED` không đồng nghĩa `NOT_STARTED`. Cổng tích hợp chưa nhận sự kiện không chứng minh sự kiện chưa xảy ra. Tương tự, “đã hủy trên lịch” không chứng minh một công việc đã được hủy hợp lệ tại nguồn thực hiện.

Các mã trên là **trạng thái thiết kế riêng của ví dụ**. Không công bố chúng là danh sách mã FHIR. Khi có trao đổi chuẩn, BA và nhóm tích hợp phải lập bảng ánh xạ theo đúng phiên bản và hồ sơ triển khai, xác định trường nào là trạng thái kỹ thuật và trường nào là trạng thái nghiệp vụ bổ sung.

### 3.2. Trục dữ liệu đầu ra

Trục này chỉ xét tham chiếu dữ liệu: chưa biết có bản ghi đầu ra, đã nhận tham chiếu, liên kết đang bất đồng, liên kết đã được xác nhận hoặc bản ghi đã được đính chính. Có một tham chiếu không đồng nghĩa có quyền mở nội dung hoặc đã hoàn thành mọi công việc.

### 3.3. Trục báo cáo

Không gộp các trường hợp sau vào “chưa có”:

| Trường hợp | Cách ghi rõ hơn | Người theo dõi trong mô hình |
|---|---|---|
| Chưa truy được nguồn báo cáo | Chưa đủ dữ liệu về báo cáo, đang xác minh | Điều phối dữ liệu |
| Nguồn xác nhận chưa tạo bản báo cáo | Chưa tạo theo xác nhận nguồn tại mốc đã ghi | Đầu mối đơn vị lập báo cáo |
| Có bản nháp | Có nháp, chưa phát hành | Chủ công việc lập/phát hành báo cáo theo phân quyền |
| Có bản được phép phát hành nhưng HIS chưa nhận | Chờ đối soát truyền/nhận phiên bản xác định | Đầu mối nguồn và đầu mối tích hợp |
| HIS có bản hiện hành nhưng vai trò đang xem không được mở | Có bản theo siêu dữ liệu được phép, nội dung hạn chế | Đầu mối quản lý quyền khi cần |
| Có bản cũ bị thay thế | Bản cũ là lịch sử; tham chiếu bản hiện hành nếu được quyền | Nguồn phát hành và điều phối thông báo |

“Không thấy” là mô tả góc nhìn; “nguồn xác nhận chưa tạo” là một dữ kiện có bằng chứng. Hai câu đó không thay cho nhau.

### 3.4. Trục chuyển giao

Một tài liệu có thể đã được phát hành tại nguồn nhưng chưa gửi, đang gửi, nhận kỹ thuật, chờ xác nhận nghiệp vụ hoặc đã được đầu mối nhận đúng phiên bản. Xác nhận chuyển giao chỉ chứng minh phạm vi được xác nhận; không mặc nhiên chứng minh người bệnh đã đọc hoặc đã được giải thích nội dung.

### 3.5. Trục tài chính

Giữ riêng nghĩa vụ đã được ghi nhận, số tiền thực nhận, công nợ, khoản đã duyệt hoàn và giao dịch hoàn thành công. Hoàn thành ca không tự làm bảo hiểm trả tiền; phát hành báo cáo mới không tự tạo khoản thu mới.

## 4. Bảng chuyển trạng thái cần có người, nguồn và phạm vi

Mô hình dưới đây là **kiểm soát việc ghi nhận thông tin**. Nó không hướng dẫn khi nào được thực hiện hoạt động chuyên môn. Mọi xác nhận đầu vào phải đến từ vai trò có thẩm quyền theo chính sách được phê duyệt ngoài bài học.

| Bản hiện hành | Sự kiện đầu vào | Điều kiện ghi nhận trong ca giả lập | Bản sau ghi nhận | Điều không tự đổi |
|---|---|---|---|---|
| `NOT_STARTED` | Xác nhận bắt đầu | Đúng `CV/LAN`, đúng phạm vi, nguồn có quyền, phiên bản không xung đột | `IN_PROGRESS` | Chưa tự tạo báo cáo hoặc tăng tiền thực nhận |
| `IN_PROGRESS` | Xác nhận tạm dừng | Có nguồn, mã sự kiện và người giữ trách nhiệm | `ON_HOLD` | Phần đã ghi nhận không bị xóa |
| `ON_HOLD` | Xác nhận tiếp tục | Đúng lần/phạm vi và không bị quyết định khác thay thế | `IN_PROGRESS` | Không tạo lần mới chỉ do tiếp tục |
| `IN_PROGRESS` | Xác nhận hoàn thành | Đủ bằng chứng hoàn thành phạm vi, không có mâu thuẫn chưa xử lý | `COMPLETED` | Báo cáo và tài chính giữ trục riêng |
| `NOT_STARTED` | Hủy có hiệu lực | Quyết định hợp lệ; nguồn xác minh phần chưa làm và phạm vi hủy | `CANCELLED` | Giảm phí và chi hoàn vẫn cần căn cứ riêng |
| Bất kỳ | Cùng mã sự kiện, cùng nội dung gửi lại | Nhận diện nguồn và mã tương quan trùng | Không thêm chuyển đổi thứ hai | Chỉ bổ sung dấu vết nhận lại |
| Bất kỳ | Bản đính chính hợp lệ | Đúng quyền, tham chiếu sự kiện bị sửa, lý do và phê duyệt | Dựng góc nhìn hiện hành mới | Giữ bản cũ và ảnh chụp từng biết nó |
| Bất kỳ | Dữ kiện mâu thuẫn/chưa rõ quyền | Không đủ căn cứ cam kết | Mở việc xác minh; giữ rõ dữ kiện đã chấp nhận và cờ bất đồng | Không tự quay về chưa làm để xóa xung đột |

Không cần “điền cho đủ” tất cả trạng thái trung gian khi bản tin đến thiếu. Nếu HIS lần đầu nhận bằng chứng hoàn thành hợp lệ, có thể ghi nhận rằng nguồn đã xác nhận hoàn thành và giữ mốc nguồn; đồng thời đánh dấu thiếu sự kiện bắt đầu nếu hợp đồng dữ liệu yêu cầu. Không tự tạo giờ bắt đầu giả chỉ để sơ đồ trở nên đẹp.

```mermaid
flowchart TD
    S[Nhận sự kiện trạng thái bản ghi] --> I[Đối chiếu nguồn và mã việc hoặc lần]
    I --> Q{Đủ quyền và đúng phiên bản?}
    Q -- Không --> X[Mở việc xác minh có chủ]
    Q -- Có --> D{Sự kiện đã được xử lý?}
    D -- Có --> L[Lưu lần nhận lại và giữ kết luận]
    D -- Chưa --> C{Có mâu thuẫn dữ kiện?}
    C -- Có --> X
    C -- Không --> U[Ghi sự kiện và dựng trạng thái hiện hành]
    U --> R[Đối chiếu riêng báo cáo và chuyển giao]
    R --> F[Đối chiếu riêng căn cứ phí và tiền]
    F --> B[Lưu ảnh chụp và việc còn mở]
    X --> B
    L --> B
```

Sơ đồ chỉ diễn tả dòng xử lý dữ liệu. “Không đủ quyền” ở đây chặn thao tác ghi nhận không được phép, không phải quyết định trì hoãn hoạt động chăm sóc.

## 5. Dữ liệu tối thiểu cho một lần xác nhận

### 5.1. Không chỉ lưu trạng thái mới nhất

Một bản ghi cần đủ thông tin để trả lời **ai đã xác nhận điều gì, tại nguồn nào, cho phạm vi nào và khi nào hệ thống biết điều đó**.

| Nhóm trường | Nội dung đề xuất | Tác dụng |
|---|---|---|
| Định danh | Tổ chức cấp mã, mã người bệnh nội bộ, lượt, chỉ định, việc, lần | Không ghép nhầm do giống tên hoặc cùng ngày |
| Phạm vi | Mã dòng/phần việc, số lượng theo đơn vị giả lập, phiên bản yêu cầu | Xác định “hoàn thành” đang nói về toàn bộ hay một phần |
| Sự kiện | Mã sự kiện nguồn, loại sự kiện, trạng thái trước/sau theo nguồn | Tách lần phát sinh khỏi lần nhận lại |
| Thời gian | Thời điểm nguồn xảy ra, nguồn ghi, HIS nhận, hệ thống chấp nhận | Phân biệt độ trễ với thời gian xử lý |
| Thẩm quyền | Người/đơn vị xác nhận, vai trò có hiệu lực, phạm vi được giao | Không biến người nhập hộ thành tác giả xác nhận |
| Phiên bản | Bản nguồn, bản yêu cầu đang được xác nhận, quan hệ thay thế/đính chính | Không ghi đè sự kiện mới bằng bản cũ đến muộn |
| Chứng cứ | Tham chiếu nguồn, dấu nội dung, căn cứ phê duyệt nếu cần | Có thể mở lại để đối soát theo quyền |
| Chất lượng | Đủ/thiếu/xung đột, trường thiếu, người xử lý, mốc rà soát | Không che việc chưa rõ dưới một màu trạng thái |
| Liên quan | Tham chiếu báo cáo/phiên bản và hồ sơ tài chính nếu có | Nối để tra cứu, không truyền trạng thái tự động sang nhau |

Ví dụ: `EV-A-DONE/v1` xác nhận `CV-A/LAN-A1` hoàn thành tại nguồn lúc 09:20. HIS nhận 09:22 và chấp nhận liên kết lúc 09:23. Báo cáo thống kê có thể tính hoạt động kết thúc 09:20, nhưng không được nói HIS đã hiển thị hoàn thành từ 09:20 nếu khi đó dữ liệu chưa đến.

### 5.2. Bốn mốc thời gian không thay cho nhau

1. **Thời điểm nghiệp vụ tại nguồn:** nguồn nói sự kiện có hiệu lực khi nào.
2. **Thời điểm ghi nhận tại nguồn:** nguồn lưu xác nhận khi nào.
3. **Thời điểm HIS tiếp nhận:** bản tin tới trung tâm khi nào.
4. **Thời điểm chấp nhận liên kết/đối soát:** hệ thống hoặc người có quyền xác nhận bản tin thuộc đúng việc khi nào.

Tất cả mốc trong bài dùng ngày giả lập D và múi giờ UTC+07:00. Nếu nguồn không cung cấp một mốc, để chưa biết cùng lý do; không dùng giờ nhận thay thế mà không có nhãn. Mốc rà soát hành chính minh họa không phải thời hạn chuyên môn.

## 6. “Đã làm nhưng chưa có báo cáo” phải trở thành một việc có chủ

Một trạng thái kết hợp nên được **tính từ nhiều trường**, không ghi như một sự thật nguyên khối mà không giải thích được.

| Thực hiện đã xác nhận | Báo cáo theo bằng chứng nguồn | Nhãn được phép hiển thị | Việc tiếp theo |
|---|---|---|---|
| Hoàn thành | Nguồn xác nhận chưa tạo | Đã hoàn thành; nguồn chưa tạo báo cáo tại mốc X | Chủ lập báo cáo theo dõi; có mốc rà soát hành chính |
| Hoàn thành | Có nháp | Đã hoàn thành; báo cáo chưa phát hành | Theo dõi công việc báo cáo theo vai trò được giao |
| Hoàn thành | Phát hành v1 tại nguồn, HIS chưa nhận | Đã hoàn thành; chờ đối soát nhận báo cáo v1 | Nguồn/tích hợp đối chiếu cùng mã tài liệu và phiên bản |
| Hoàn thành | HIS có v1, người dùng thiếu quyền nội dung | Đã hoàn thành; báo cáo có giới hạn truy cập | Không gửi bản sao để vượt quyền; xử lý yêu cầu quyền đúng luồng |
| Chưa đủ bằng chứng hoàn thành | HIS nhận báo cáo | Có báo cáo, trạng thái thực hiện đang xác minh | Không tự đánh dấu đã làm chỉ vì có tài liệu |
| Hủy đã có hiệu lực | Nhận tài liệu liên quan đến cùng mã | Có mâu thuẫn cần đối soát | Kiểm nguồn, phiên bản và phạm vi; không tự xóa hoặc phát hành |

Chủ việc báo cáo không nhất thiết là người cập nhật trạng thái thực hiện. Điều phối viên chỉ cần biết mã việc, đầu mối, phần còn thiếu và mốc theo dõi trong phạm vi được phép. Họ không mặc nhiên có quyền mở hoặc sửa toàn bộ tài liệu.

Khi bàn giao theo ca làm việc, bên cũ vẫn giữ trách nhiệm theo mô hình cho đến khi bên mới xác nhận đúng phạm vi và phiên bản. “Đã gửi danh sách tồn” không tự làm người mới trở thành chủ việc. Nếu quyền của chủ hiện tại hết hiệu lực, hệ thống đưa ngoại lệ tới đầu mối quản lý phân công; không bỏ trống hàng đợi hoặc cấp quyền rộng cho tiện.

## 7. Sản phẩm mẫu: bốn yêu cầu và hai mốc quan sát

Sản phẩm đầu-cuối của ca là bộ yêu cầu theo dõi hành chính gồm bảng định danh và sự kiện, hai ảnh chụp trạng thái bên dưới, sổ nghĩa vụ/thu/hoàn ở mục 8 và bộ tiêu chí nghiệm thu ở mục 12. Bộ này cho phép kiểm chứng từ đầu vào xác nhận đến màn hình, việc tồn và đối soát tiền, không cần truy cập nội dung ảnh hoặc nội dung báo cáo.

### 7.1. Dữ kiện đóng của ca học tập

Cơ sở giả lập `CS-IM05` có hồ sơ `HS-IM05`, lượt `LK-IM05` và bốn yêu cầu trừu tượng A/B/C/D. Mỗi yêu cầu có một việc và một lần đang được theo dõi. Các liên kết đã được xác minh đúng chủ thể từ đầu; không có dữ liệu người bệnh thật.

| Yêu cầu | Công việc/lần | Chủ trạng thái thực hiện | Chủ theo dõi báo cáo | Giá giả lập | Người bệnh chịu | Bảo hiểm chịu |
|---|---|---|---|---:|---:|---:|
| `CD-A` | `CV-A/LAN-A1` | Đơn vị A | Đầu mối báo cáo A | 500.000 | 200.000 | 300.000 |
| `CD-B` | `CV-B/LAN-B1` | Đơn vị B | Đầu mối báo cáo B | 300.000 | 120.000 | 180.000 |
| `CD-C` | `CV-C/LAN-C1` | Đơn vị C | Chưa mở việc lập báo cáo | 200.000 | 80.000 | 120.000 |
| `CD-D` | `CV-D/LAN-D1` | Đơn vị D | Đầu mối báo cáo D | 400.000 | 160.000 | 240.000 |
| **Tổng trước thay đổi** | | | | **1.400.000** | **560.000** | **840.000** |

Giả định riêng của ca:

- Các giá và phân bổ đã được nguồn có quyền chấp thuận; không phải quyền lợi BHYT hoặc biểu phí thực tế.
- C bị hủy toàn bộ trước thực hiện, có đủ quyết định và xác nhận; không phí hủy. Phần nghĩa vụ C được điều chỉnh về 0 bằng chứng từ riêng.
- A/B/D được nguồn có quyền xác nhận đủ phạm vi theo dõi trước mốc cuối. Không có dịch vụ thêm do tạm dừng, tiếp tục hoặc sửa tài liệu.
- Người bệnh đã nộp 560.000. Bảo hiểm đã trả 200.000, gồm A 100.000 và B 100.000. Không có khoản ứng trước ngoài phạm vi, giảm giá, thuế hoặc chi phí khác.
- Sau hủy C, hoàn 80.000 cho đúng người có quyền nhận theo chứng từ nguồn. Bảo hiểm chưa nộp phần C nên chỉ giảm phải thu 120.000, không hoàn tiền cho bảo hiểm.

### 7.2. Các sự kiện đã được nguồn cung cấp

Bảng không mô tả cách tạo ra hoạt động; chỉ liệt kê dữ liệu xác nhận giả lập.

| Mã sự kiện | Thời điểm nguồn | HIS nhận | Nội dung được cung cấp | Ghi nhận cần bảo toàn |
|---|---|---|---|---|
| `EV-A-START` | 09:05 | 09:06 | A bắt đầu đúng lần | Người xác nhận, phạm vi và phiên bản |
| `EV-B-START` | 09:10 | 09:11 | B bắt đầu đúng lần | Không đồng nhất với A vì cùng lượt |
| `EV-A-DONE` | 09:20 | 09:22 | A hoàn thành đúng phạm vi | Không tự tạo báo cáo A |
| `EV-B-HOLD` | 09:25 | 09:26 | B tạm dừng, lý do hành chính được phép hiển thị | Chủ B vẫn còn, không reset giờ bắt đầu |
| `REQ-C-CANCEL` | 09:40 | 09:41 | Có đề nghị hủy C | Mới là đề nghị, chưa ghi C đã hủy |
| `EV-C-CANCEL` | 10:00 | 10:02 | Hủy C có hiệu lực, xác nhận chưa bắt đầu | Lưu quyết định, nguồn xác nhận, liên kết điều chỉnh phí |
| `OBS-10` | 10:20 | 10:20 | Chốt ảnh chụp thứ nhất | Giữ riêng các việc báo cáo còn mở |
| `EV-B-RESUME` | 10:30 | 10:31 | B tiếp tục cùng lần | Không tạo `LAN-B2` hoặc phí mới |
| `PUB-A-1` | 10:40 | 10:42 | Báo cáo A/v1 đã được phép phát hành | Chỉ trạng thái tài liệu thay đổi |
| `EV-B-DONE` | 10:45 | 10:46 | B hoàn thành | Báo cáo B vẫn riêng |
| `DRAFT-B-1` | 10:50 | 10:51 | Có báo cáo B ở bản nháp | Không hiển thị đã phát hành |
| `EV-D-START` | 10:50 | 10:52 | D bắt đầu | Trước 10:50 D vẫn chưa bắt đầu theo xác nhận nguồn |
| `PUB-B-1` | 11:10 | 11:12 | Báo cáo B/v1 được phép phát hành | Không đếm nháp và bản phát hành thành hai dịch vụ |
| `PUB-A-2` | 11:10 | 11:12 | A/v2 sửa thông tin hành chính, thay A/v1 | Không mở nội dung; giữ A/v1 và quan hệ thay thế |
| `EV-D-DONE` | 11:40 | 11:42 | D hoàn thành | Mở/giữ việc theo dõi báo cáo D |
| `CONF-D-NOREPORT` | 11:55 | 11:56 | Nguồn D xác nhận chưa tạo báo cáo tại mốc này | Không biến thành kết luận đúng mãi về sau |
| `OBS-12` | 12:00 | 12:00 | Chốt ảnh chụp thứ hai | Không ghi đè ảnh 10:20 |

Ở mốc 10:20, nguồn A đã xác nhận chưa tạo bản báo cáo lúc 10:15, HIS nhận 10:16. Đó là căn cứ cho dòng A trong ảnh chụp thứ nhất. Đến 10:42, thông tin mới thay góc nhìn hiện hành, nhưng không biến ảnh chụp 10:20 thành đã biết A/v1.

### 7.3. Ảnh chụp 10:20

| Việc | Thực hiện theo bằng chứng đã nhận | Báo cáo theo dữ kiện tại mốc | Kết luận đúng phạm vi | Việc còn mở |
|---|---|---|---|---|
| A | Hoàn thành | Nguồn xác nhận chưa tạo lúc 10:15 | Đã làm; chưa có báo cáo theo xác nhận nguồn tại mốc nêu rõ | Đầu mối A rà soát lại lúc 11:00 theo mục tiêu hành chính giả lập |
| B | Tạm dừng | Chưa có bằng chứng bản báo cáo được phép phát hành | Chưa hoàn thành phạm vi B | Chủ B theo dõi trạng thái nguồn; không tự kết luận hủy |
| C | Hủy có hiệu lực | Không có việc lập báo cáo trong phạm vi ca | C không được đếm là hoàn thành dịch vụ | Viện phí theo dõi điều chỉnh/hoàn riêng |
| D | Chưa bắt đầu, có xác nhận nguồn còn hiệu lực | Chưa có báo cáo được ghi nhận | Chưa làm tại mốc quan sát | Chủ D giữ trách nhiệm |

Báo cáo tiến độ tại đây có **1 hoàn thành, 1 tạm dừng, 1 chưa bắt đầu, 1 hủy**. Nếu thống kê theo phạm vi còn hiệu lực sau hủy, có 3 việc A/B/D và mới 1/3 hoàn thành. Nếu thống kê lịch sử yêu cầu, có 4 việc và 1 việc bị hủy. Phải ghi mẫu số, không dùng “25%” hoặc “33,3%” đứng một mình.

### 7.4. Ảnh chụp 12:00

| Việc | Thực hiện hiện hành | Báo cáo hiện hành | Kết luận và trách nhiệm |
|---|---|---|---|
| A | Hoàn thành | A/v2 được phép phát hành, A/v1 là lịch sử | Chủ chuyển giao theo dõi xác nhận v2 nếu phạm vi yêu cầu có bước này |
| B | Hoàn thành | B/v1 được phép phát hành | Việc chuyển giao/nhận báo cáo chưa được giả định hoàn tất |
| C | Hủy có hiệu lực | Không phát sinh báo cáo trong ca | Giữ lịch sử yêu cầu/hủy và hồ sơ tài chính |
| D | Hoàn thành | Nguồn xác nhận chưa tạo lúc 11:55 | Đầu mối D giữ việc báo cáo, rà soát lúc 13:00 theo mục tiêu giả lập |

Ở ảnh này, **3/3 việc còn hiệu lực hoàn thành**, nhưng chỉ **2/3 việc có bản báo cáo được phép phát hành**. Có 2 danh tính báo cáo A/B, 3 phiên bản phát hành A/v1, A/v2, B/v1 và 2 bản hiện hành. Bản nháp B là một trạng thái trong lịch sử tài liệu B, không thêm một danh tính báo cáo hoặc dịch vụ.

Cả 4 việc đã có kết luận về tiến độ trong phạm vi ca, nhưng không được diễn đạt là “4 dịch vụ đã thực hiện”. Việc D chưa có báo cáo và các xác nhận chuyển giao vẫn có chủ; tài chính vẫn có công nợ bảo hiểm.

### 7.5. Vì sao chọn thiết kế này và giữ nhánh ngoại lệ

| Điểm thiết kế | Lý do chọn | Đầu ra kiểm chứng trong sản phẩm |
|---|---|---|
| Tách năm trục thay cho một nhãn “xong” | Mỗi trục có nguồn xác nhận và điều kiện đóng khác nhau | D hoàn thành nhưng việc báo cáo còn mở; chưa suy ra chuyển giao hoặc tất toán |
| Lưu sự kiện và hai ảnh chụp theo mốc biết dữ kiện | Bản báo cáo đến sau không thể trở thành dữ kiện đã biết trước đó | Ảnh 10:20 vẫn giữ A chưa tạo theo xác nhận 10:15, dù ảnh 12:00 có A/v2 |
| Giữ danh tính, phiên bản và nghĩa vụ ở các đối tượng riêng | Sửa tài liệu không tạo thêm việc thực hiện hoặc tăng phí | Hai danh tính báo cáo A/B, ba phiên bản phát hành, hai bản hiện hành; A chỉ có một dòng phí |
| Hủy có lịch sử, điều chỉnh phí và chi hoàn có chứng từ riêng | Quyết định hủy không chứng minh tiền đã chuyển | C không thuộc mẫu số còn hiệu lực; phần NB 80.000 chỉ được coi đã hoàn khi có xác nhận thành công |

Nhánh ngoại lệ khi C chỉ có **đề nghị hủy** giữ yêu cầu chờ xác minh, chưa chuyển sang hủy có hiệu lực hoặc chi hoàn. Nhánh nhận báo cáo nhưng bằng chứng thực hiện hoặc liên kết còn thiếu giữ dữ kiện gốc, mở hồ sơ có chủ, không tạo xác nhận hoàn thành để ép khớp. Nhánh khoản hoàn mất phản hồi giữ việc đối soát giao dịch gốc theo mục 8. Ở các nhánh này, hệ thống xuất danh sách việc còn mở theo quyền thay vì đóng toàn bộ lượt; tiêu chí AC-04, AC-09 và AC-12 ở mục 12 kiểm tra các ranh giới tương ứng.

## 8. Sổ tiền không đổi theo màu tiến độ

Tại mốc 12:00, A/B/D được xác nhận đủ căn cứ theo giả định tính phí của ca; C có điều chỉnh riêng. Các con số bên dưới không được áp ngược vào ảnh 10:20 như thể khi đó mọi hoạt động sau này đã được biết.

### 8.1. Nghĩa vụ sau hủy C

| Dòng | Phí gốc | Điều chỉnh | Phí ròng | Người bệnh chịu | Bảo hiểm chịu |
|---|---:|---:|---:|---:|---:|
| A | 500.000 | 0 | 500.000 | 200.000 | 300.000 |
| B | 300.000 | 0 | 300.000 | 120.000 | 180.000 |
| C | 200.000 | -200.000 | 0 | 0 | 0 |
| D | 400.000 | 0 | 400.000 | 160.000 | 240.000 |
| **Tổng** | **1.400.000** | **-200.000** | **1.200.000** | **480.000** | **720.000** |

Phân bổ nghĩa vụ giảm 80.000 ở người bệnh và 120.000 ở bảo hiểm. Giảm tổng phí 200.000 không có nghĩa phải chi hoàn 200.000: chỉ 80.000 thuộc phần C người bệnh đã nộp.

### 8.2. Hai thời điểm của khoản hoàn

| Bên | Nghĩa vụ hiện hành | Đã nhận lũy kế | Đã hoàn thành công | Tiền ròng | Phải thu | Phải hoàn còn lại |
|---|---:|---:|---:|---:|---:|---:|
| Người bệnh, trước chi hoàn | 480.000 | 560.000 | 0 | 560.000 | 0 | 80.000 |
| Bảo hiểm, trước chi hoàn | 720.000 | 200.000 | 0 | 200.000 | 520.000 | 0 |
| **Tổng trước chi** | **1.200.000** | **760.000** | **0** | **760.000** | **520.000** | **80.000** |
| Người bệnh, sau chi được xác nhận | 480.000 | 560.000 | 80.000 | 480.000 | 0 | 0 |
| Bảo hiểm, sau chi được xác nhận | 720.000 | 200.000 | 0 | 200.000 | 520.000 | 0 |
| **Tổng sau chi** | **1.200.000** | **760.000** | **80.000** | **680.000** | **520.000** | **0** |

Đối chiếu:

```text
Trước xác nhận chi: 1.200.000 = 760.000 + 520.000 - 80.000
Sau xác nhận chi:   1.200.000 = 680.000 + 520.000
Theo bên chịu:      1.200.000 = 480.000 NB + 720.000 BH
```

Khoản còn phải thu bảo hiểm 520.000 gồm A 200.000, B 80.000 và D 240.000. C không còn phải thu. Việc có A/v2 thay A/v1 không thêm dòng phí A; B tạm dừng rồi tiếp tục không làm tăng số lượng B; D chưa có báo cáo không cho phép BA tự giảm hoặc tăng phí ngoài chính sách và quyết định của ca.

Trong nhánh thành công của ca, khoản hoàn `HOAN-IM05` được nguồn thanh toán xác nhận lúc 11:50 và viện phí đối soát trước 12:00. Nếu thay dữ kiện bằng “mất phản hồi”, bảng sau chi không được dùng: giữ phần theo sổ hiện có, phải hoàn 80.000 và chủ việc tra giao dịch gốc; không khẳng định chắc tiền chưa ra, không gửi mã lệnh mới để vượt giao dịch chưa rõ.

ChargeItem của FHIR R4 là dữ liệu hành chính hỗ trợ tính phí, không phải bằng chứng tiền đã chuyển. Vì vậy mô hình bài giữ chứng từ thu/hoàn riêng khỏi sự kiện trạng thái và đề xuất tính phí. [HL7 FHIR R4: ChargeItem](https://hl7.org/fhir/R4/chargeitem.html).

## 9. Sự kiện đến muộn, gửi lặp và sửa sai

### 9.1. Hoàn thành đến trước bắt đầu

HIS nhận `DONE-X` lúc 10:10, nguồn ghi hoàn thành 10:00; đến 10:15 mới nhận `START-X` của cùng lần, nguồn ghi 09:30. Không chạy máy trạng thái theo giờ nhận rồi làm `COMPLETED` quay về `IN_PROGRESS`. Đối chiếu thứ tự nguồn, phiên bản và phạm vi; bổ sung lịch sử đến muộn, dựng lại góc nhìn hiện hành khi đủ căn cứ. Ảnh HIS lúc 10:10 vẫn ghi rằng khi đó chưa có sự kiện bắt đầu trong dữ liệu đã nhận.

Nếu nguồn không có giờ bắt đầu, không tự lấy 09:30 từ một lịch hẹn để thay. Có thể biết hoàn thành nhưng chưa tính được thời gian đang làm; hai kết luận không mâu thuẫn.

### 9.2. Nhận lại sự kiện hoàn thành

Cùng nguồn/mã/phiên bản/nội dung được nhận lại thì chỉ thêm lần nhận. Không tăng số ca hoàn thành, số báo cáo, số dịch vụ hoặc số tiền. Cùng mã nhưng khác nội dung là xung đột, không phải bản sửa được phép tự động ghi đè. Bản đính chính phải có quan hệ thay thế và quyền phù hợp.

### 9.3. Đã báo hủy nhưng nguồn gửi hoàn thành

Không chọn trạng thái “mới đến sau” để làm sự thật. Mở vụ việc có mã, giữ cả quyết định hủy và xác nhận hoàn thành, đối chiếu thời điểm nguồn/phạm vi/phiên bản, giao nguồn có thẩm quyền xác minh. Viện phí giữ việc đối soát liên quan; không tự chi hoàn hoặc thu lại bằng cùng một quy tắc giản đơn.

### 9.4. Báo cáo được sửa tham chiếu

Nguồn có quyền có thể phát hành bản mới sửa lỗi hành chính về liên kết, giữ bản cũ và lý do. Đầu mối xử lý phải rà phạm vi người đã được gửi bản cũ theo quyền, gửi thông báo thay thế khi được phép và theo dõi xác nhận phù hợp. Không xóa dấu vết bản cũ để tránh thống kê hai lần; thay vào đó báo cáo phải có khóa danh tính tài liệu, phiên bản và cờ hiện hành.

### 9.5. Người dùng không được xem báo cáo

Thông báo chỉ chứa mức siêu dữ liệu vai trò được phép. Nếu cả việc tồn tại báo cáo cũng nhạy cảm theo cấu hình, không công khai tình trạng đó. Không gửi ảnh chụp hoặc bản tải qua kênh khác để vượt quyền. Yêu cầu truy cập được chuyển đúng người quản lý quyền, trong khi công việc chuyên biệt vẫn có chủ được phân quyền.

## 10. Màn hình, bộ lọc và chỉ số phải nói đúng câu hỏi

Một dòng nên hiển thị được:

- Mã việc/lần và phạm vi; liên kết tới lượt/chỉ định trong quyền.
- Trạng thái thực hiện theo nguồn và thời điểm cập nhật cuối.
- Tình trạng chất lượng dữ liệu: đủ bằng chứng, thiếu nguồn, đang bất đồng.
- Trạng thái báo cáo, phiên bản hiện hành và thời điểm nguồn xác nhận gần nhất.
- Chủ việc báo cáo hoặc đầu mối xác minh, mốc rà soát hành chính.
- Tình trạng chuyển giao nếu nằm trong phạm vi vai trò.
- Tóm tắt tài chính được phép, không hiển thị nội dung báo cáo cho thu ngân chỉ vì có quan hệ cùng lượt.

| Chỉ số | Định nghĩa trong mô hình | Điều kiện tránh hiểu sai |
|---|---|---|
| Việc hoàn thành trong phạm vi còn hiệu lực | Số việc có xác nhận hoàn thành / tổng việc chưa bị hủy hợp lệ ở mốc chốt | Giữ số hủy riêng, không đổi mẫu số quá khứ |
| Đã làm, chưa có bản phát hành | Việc hoàn thành, nguồn chưa tạo hoặc còn nháp theo dữ liệu đủ căn cứ | Tách nhóm chưa biết do mất nguồn |
| Chờ đối soát nhận báo cáo | Nguồn có bản được phép phát hành nhưng HIS chưa xác nhận nhận đúng phiên bản | Không gọi là đơn vị chưa lập báo cáo |
| Thời gian chờ báo cáo theo dữ liệu | Khoảng giữa mốc hoàn thành và mốc phát hành được nguồn xác nhận | Thiếu một mốc thì không tính; không dùng làm kết luận chuyên môn |
| Việc chưa có chủ hợp lệ | Chưa có người/nhóm chịu trách nhiệm theo quy tắc phân công | Không coi đã gửi thông báo là đã bàn giao |
| Công nợ còn mở | Nghĩa vụ đã chấp nhận trừ phân bổ tiền theo từng bên và điều chỉnh hợp lệ | Không lấy tổng số ca xanh làm bằng chứng thu đủ |

Các mốc rà soát và chỉ số trong bài chỉ phục vụ điều phối hành chính giả lập. Việc đặt mục tiêu cho thực tế phải do cơ sở và người có thẩm quyền xác định; không suy ra ngưỡng chăm sóc từ ví dụ.

## 11. Phân quyền và dấu vết sửa trạng thái

| Vai trò giả lập | Được làm | Không tự được làm |
|---|---|---|
| Tiếp nhận | Xem tiến độ và thông tin hẹn trong phạm vi, mở yêu cầu xác minh | Xác nhận thực hiện hoàn thành hoặc mở nội dung báo cáo ngoài quyền |
| Đầu mối nguồn thực hiện | Cung cấp xác nhận đúng việc/lần/phạm vi được giao | Thay thế tài liệu đã phát hành hoặc quyết định viện phí |
| Đầu mối báo cáo | Cập nhật siêu dữ liệu tài liệu và bằng chứng phát hành theo phân quyền | Gán lại mọi ca là hoàn thành để khớp báo cáo |
| Điều phối dữ liệu | Đối soát tham chiếu, thời điểm và phiên bản, giao chủ việc | Diễn giải ảnh hoặc tự tạo sự kiện chuyên môn còn thiếu |
| Viện phí | Đối soát căn cứ phí, nghĩa vụ và chứng từ theo quyền | Dùng quyền tiền để sửa nguồn thực hiện hay nội dung tài liệu |
| Người duyệt đính chính | Quyết định sửa dữ liệu trong phạm vi thẩm quyền | Xóa sự kiện gốc, thay cả ảnh chụp lịch sử hoặc vượt quyền chuyên môn khác |

Mỗi lần sửa cần mã hồ sơ ngoại lệ, trường trước/sau, lý do, nguồn bằng chứng, người đề nghị/duyệt/ghi nhận, phạm vi và thời điểm hiệu lực. Nhật ký truy cập trả lời ai xem hoặc xuất dữ liệu; lịch sử nghiệp vụ trả lời trạng thái đổi vì sao; chứng từ tiền trả lời đã thu/hoàn bao nhiêu. Không dùng một log chung để giả rằng cả ba nghĩa vụ đã đủ.

Đối với thao tác bị từ chối, lưu tối thiểu dữ kiện cho kiểm tra đúng quyền, tránh chép nội dung nhạy cảm không cần thiết vào log. Đường từ chối vẫn cần trả người dùng thông tin có thể xử lý: mã việc theo quyền, loại vướng và đầu mối phù hợp, không chỉ một thông báo lỗi chung.

## 12. Tiêu chí nghiệm thu cho bộ yêu cầu

| Mã | Tình huống | Kết quả mong đợi quan sát được |
|---|---|---|
| AC-01 | HIS có lịch được xác nhận nhưng chưa nhận xác nhận bắt đầu | Không tự gán đang làm; hiển thị dữ liệu nguồn và độ mới phù hợp |
| AC-02 | A có bằng chứng hoàn thành, nguồn xác nhận chưa tạo báo cáo | Hiện riêng hoàn thành và chưa tạo tại mốc; việc báo cáo có chủ |
| AC-03 | B tạm dừng rồi tiếp tục cùng lần | Một lần thực hiện với lịch sử tạm dừng/tiếp tục, không thêm phí do chuyển trạng thái |
| AC-04 | C mới có đề nghị hủy | Chưa ghi hủy hiệu lực, chưa tự chi hoàn |
| AC-05 | C có quyết định và xác nhận hủy hợp lệ | Giữ lịch sử, tách việc điều chỉnh/hoàn cho viện phí, không đếm C là thực hiện hoàn thành |
| AC-06 | Nhận lại `EV-A-DONE` không đổi | Chỉ thêm lần nhận, số ca và tiền không tăng |
| AC-07 | Bản báo cáo A/v2 sửa hành chính thay v1 | Một danh tính A, hai phiên bản, một bản hiện hành; phí A không tăng |
| AC-08 | Bản hoàn thành đến trước bản bắt đầu nhưng thứ tự nguồn hợp lệ | Không làm trạng thái lùi chỉ vì giờ nhận; lưu lịch sử đến muộn và nguồn |
| AC-09 | Nhận báo cáo nhưng chưa đủ bằng chứng thực hiện | Mở việc xác minh, không tự tạo xác nhận đã làm |
| AC-10 | Chốt ảnh 10:20 rồi nhận A/v1 lúc 10:42 | Ảnh cũ không tự chứa dữ kiện tương lai; ảnh hiện hành dùng bản mới đúng thời điểm |
| AC-11 | Người chỉ có quyền thu ngân yêu cầu nội dung báo cáo | Không cung cấp nội dung ngoài quyền; tài chính vẫn xem được thông tin cần thiết |
| AC-12 | Khoản hoàn 80.000 chưa rõ kết quả | Theo sổ hiện có vẫn thể hiện nghĩa vụ hoàn và chủ đối soát, không gửi lệnh mới khác mã |
| AC-13 | Chốt ảnh 12:00 sau hoàn thành công | 3/3 việc còn hiệu lực hoàn thành, 2/3 có bản phát hành; tiền ròng 680.000 và phải thu BH 520.000 |

Các tiêu chí trên kiểm tra **phản ánh và quản lý bản ghi**, không kiểm chứng chất lượng hoặc tính đúng đắn của hoạt động chuyên môn.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả | Cách sửa mô hình |
|---|---|---|
| Có lịch là đang làm | Tính nhầm thời gian, giao việc tiếp theo quá sớm | Tách xác nhận lịch khỏi bằng chứng bắt đầu theo việc/lần |
| Không thấy bản tin là chưa làm | Xóa hoặc đặt lại công việc đã có xác nhận tại nguồn | Tách chưa biết với xác nhận chưa bắt đầu; theo dõi việc đối soát |
| Hoàn thành là có báo cáo | Hứa sai trạng thái và mất chủ việc báo cáo | Giữ hai trục với người chịu trách nhiệm riêng |
| Báo cáo nháp là đã phát hành | Lộ tài liệu hoặc báo cáo sẵn sàng quá sớm | Kiểm siêu dữ liệu phát hành, quyền và phiên bản |
| Mới nhất theo giờ nhận là đúng | Bản cũ đến muộn làm lùi trạng thái | Đối chiếu thời gian nguồn, phiên bản và quan hệ đính chính |
| Có v2 là thêm ca hoặc thêm phí | Báo cáo sản lượng và công nợ bị nhân đôi | Đếm danh tính, phiên bản và sự kiện phí ở ba sổ khác nhau |
| Hủy là xóa bản ghi | Mất bằng chứng việc từng được yêu cầu và tiền đã nhận | Giữ sự kiện hủy, quyết định và chứng từ điều chỉnh liên kết |
| Tất cả ca xanh là tất toán | Bỏ sót khoản bảo hiểm còn nợ | Đối soát nghĩa vụ và dòng tiền từng bên |
| Đã giao danh sách tồn là đã có người nhận | Việc không còn chủ trong lúc đổi ca làm | Chỉ chuyển trách nhiệm khi có xác nhận hợp lệ |
| Thay ảnh chụp cũ bằng hiện trạng | Không giải thích được báo cáo quá khứ | Giữ mốc chốt, bản nguồn và phiên bản báo cáo quản trị |

## Bài thực hành

Các bài sau là nhánh riêng, không cộng dữ kiện vào ca A/B/C/D.

### Bài A — Hoàn thành chưa có bản phát hành

`CV-X/LAN-X1` có xác nhận bắt đầu tại nguồn 08:10, hoàn thành 08:25; HIS nhận hoàn thành 08:30. Nguồn tài liệu xác nhận có nháp `BC-X/v0` lúc 08:35, HIS nhận 08:36. Chốt báo cáo quản trị lúc 08:40. Chưa có sự kiện cho phép phát hành. Người xem chỉ có quyền theo dõi tiến độ, không có quyền mở nội dung.

Yêu cầu: lập một dòng màn hình đủ trạng thái thực hiện, trạng thái báo cáo, bằng chứng, mốc và chủ việc tiếp. Nêu hai kết luận không được đưa ra. Nếu lúc 08:50 nhận bản phát hành, ảnh 08:40 được xử lý như thế nào?

### Bài B — Thứ tự nhận trái thứ tự nguồn

Cùng `CV-Y/LAN-Y1`, HIS nhận `DONE-Y/v1` lúc 09:12, nguồn xác nhận kết thúc 09:10. Đến 09:15 mới nhận `START-Y/v1`, nguồn xác nhận bắt đầu 08:45. Đến 09:20 nhận lại nguyên `DONE-Y/v1`. Chưa có đính chính, cùng phạm vi và nguồn có quyền; không có dữ kiện báo cáo.

Yêu cầu: lập bảng sự kiện theo hai loại thời điểm, xác định số lần nhận, số sự kiện duy nhất, trạng thái hiện hành và điều chưa thể kết luận. Viết hai tiêu chí nghiệm thu để bản bắt đầu tới muộn không làm mất trạng thái hoàn thành và lần gửi lại không tăng số ca.

### Bài C — Hoàn khác giảm phí

Một tài khoản độc lập có dịch vụ P 400.000 và Q 200.000. P có xác nhận hoàn thành, Q hủy trước thực hiện đã hợp lệ; ca quy định không phí hủy. Trước hủy, NB chịu 40% từng dòng, BH chịu 60%; phân bổ đã được nguồn có quyền chấp thuận. NB đã nộp 240.000, BH đã trả 100.000 cho P, chưa trả Q. Viện phí đã ghi giảm toàn bộ Q và duyệt hoàn phần NB của Q; nguồn chi chưa xác nhận kết quả. Không có khoản khác.

Yêu cầu: tính nghĩa vụ từng bên sau hủy, tiền theo sổ, phải thu, phải hoàn; tính lại sau chi hoàn thành công. Nêu vì sao không hoàn 200.000, không hoàn cho BH và không được báo đã hoàn khi mới có phê duyệt.

### Bài D — Báo cáo có nhưng liên kết đang bất đồng

`BC-Z/v1` đã được nguồn báo cáo phát hành nhưng tham chiếu `CD-Z` thuộc lượt `LK-Z2`; công việc `CV-Z` đang liên kết `CD-Z` với `LK-Z1`. Nguồn yêu cầu chưa xác nhận lượt nào đúng. Điều phối dữ liệu được quyền xem siêu dữ liệu, không sửa nguồn yêu cầu hoặc nội dung báo cáo. Thu ngân chỉ có tóm tắt tài chính; chưa phát sinh khoản phí mới. Một nhân viên đề nghị đổi trực tiếp lượt trên bảng trung tâm cho hết cảnh báo.

Yêu cầu: thiết kế hồ sơ bất đồng, chủ việc và đường phê duyệt. Giữ những dữ kiện nào trước khi sửa? Có thể gán hoàn thành hoặc phát hành lại từ bảng trung tâm không? Viết bốn tiêu chí về đúng quyền, nguồn, lịch sử và kiểm tra lại không sinh thêm ca/phí.

<details>
<summary>Đáp án gợi ý cho bài thực hành A–D</summary>

**Bài A — Hoàn thành chưa có bản phát hành**

| Mục hiển thị tại 08:40 | Giá trị gợi ý |
|---|---|
| Việc/lần | `CV-X/LAN-X1` |
| Thực hiện | Hoàn thành theo xác nhận nguồn 08:25, HIS nhận 08:30 |
| Báo cáo | Nháp `BC-X/v0`, nguồn xác nhận 08:35, HIS nhận 08:36; chưa có bằng chứng phát hành |
| Bằng chứng và mốc | Tham chiếu xác nhận hoàn thành và xác nhận nháp; ảnh chụp 08:40; không tự điền mốc nguồn ghi/chấp nhận liên kết còn thiếu |
| Việc tiếp | Theo dõi phát hành bởi đầu mối báo cáo có quyền; đề chưa nêu người được giao nên phải xác nhận chủ cụ thể và mốc rà soát hành chính |
| Quyền | Chỉ siêu dữ liệu theo quyền theo dõi, không mở nội dung |

Không được kết luận “báo cáo đã được phép phát hành” hoặc “người nhận đã đọc”, vì nháp và hoàn thành không chứng minh hai việc đó. Khi HIS nhận bản phát hành lúc 08:50, tạo góc nhìn hiện hành theo bằng chứng mới, giữ nguyên ảnh 08:40 và lưu thời điểm nguồn phát hành nếu nguồn cung cấp. Không tự coi 08:50 là thời điểm nguồn phát hành.

**Bài B — Thứ tự nhận trái thứ tự nguồn**

| Lần HIS nhận | Sự kiện nguồn | Thời điểm sự kiện tại nguồn | HIS nhận |
|---|---|---|---|
| 1 | `DONE-Y/v1` | 09:10 | 09:12 |
| 2 | `START-Y/v1` | 08:45 | 09:15 |
| 3 | Nhận lại `DONE-Y/v1` không đổi | 09:10, không phải sự kiện mới | 09:20 |

Có **3 lần nhận, 2 sự kiện duy nhất, 1 việc hoàn thành**. Từ 09:12 đã có bằng chứng hoàn thành; trước 09:15 còn thiếu dữ kiện bắt đầu. Sau khi nhận bản bắt đầu, bổ sung lịch sử đúng thứ tự nguồn, không làm trạng thái hiện hành lùi. Chưa thể kết luận có báo cáo, đã chuyển giao hoặc đã thanh toán vì đề không cung cấp dữ kiện các trục đó. Hai mốc còn lại của mô hình bốn mốc chưa được đề cung cấp, phải giữ chưa biết.

- **AC-B1:** Given `DONE-Y/v1` đã được chấp nhận đúng nguồn/phạm vi, When `START-Y/v1` tới muộn nhưng có thời điểm nguồn trước hoàn thành, Then bổ sung lịch sử bắt đầu và giữ kết luận hoàn thành; ảnh đã chốt trước lần nhận sau không bị ghi lại.
- **AC-B2:** Given `DONE-Y/v1` đã được xử lý, When nhận lại cùng nguồn/mã/phiên bản/nội dung, Then thêm dấu vết nhận thứ ba, giữ 2 sự kiện duy nhất và 1 việc hoàn thành; không thêm dòng phí. Khóa nguồn/mã/phiên bản phân biệt gửi lại với phát sinh nghiệp vụ mới.

**Bài C — Hoàn khác giảm phí**

Sau giảm Q, chỉ còn P 400.000: NB chịu 160.000, BH chịu 240.000. Nghĩa vụ giảm do Q là NB 80.000 và BH 120.000; đây là giảm phí, chưa phải chi tiền.

| Bên | Nghĩa vụ sau hủy | Đã nhận | Hoàn thành công trước/sau xác nhận | Tiền ròng trước/sau | Phải thu | Phải hoàn trước/sau |
|---|---:|---:|---:|---:|---:|---:|
| NB | 160.000 | 240.000 | 0 / 80.000 | 240.000 / 160.000 | 0 | 80.000 / 0 |
| BH | 240.000 | 100.000 | 0 / 0 | 100.000 / 100.000 | 140.000 | 0 / 0 |
| **Tổng** | **400.000** | **340.000** | **0 / 80.000** | **340.000 / 260.000** | **140.000** | **80.000 / 0** |

Đối chiếu trước xác nhận: **400.000 = 340.000 + 140.000 − 80.000**. Sau khi có xác nhận chi thành công: **400.000 = 260.000 + 140.000**. Chỉ hoàn 80.000 vì đó là phần Q mà NB đã nộp; không hoàn toàn bộ Q 200.000 và không hoàn BH vì BH chưa trả Q. Phê duyệt mới xác lập quyền chi, không chứng minh tiền đã ra. Khi kết quả giao dịch chưa rõ, theo dõi khoản hoàn và đối soát giao dịch gốc, không khẳng định chắc chắn tiền chưa chuyển hoặc gửi lệnh khác mã để vượt trạng thái chưa rõ.

**Bài D — Báo cáo có nhưng liên kết đang bất đồng**

Hồ sơ ngoại lệ cần mã vụ việc, hai giá trị liên kết `CD-Z → LK-Z1` và `CD-Z → LK-Z2`, nguồn/phiên bản của mỗi bản, mốc nguồn/nhận đã có, trường còn thiếu, mã tài liệu `BC-Z/v1`, phạm vi quyền, bằng chứng, người giữ việc và mốc rà soát hành chính. Không tự bổ sung người bệnh, nội dung ảnh hoặc nội dung báo cáo vào hồ sơ để giải quyết bất đồng định danh hành chính.

Điều phối dữ liệu giữ việc đối soát siêu dữ liệu; đầu mối nguồn yêu cầu xác minh liên kết đúng, đầu mối nguồn báo cáo kiểm tra tham chiếu của tài liệu. Người có thẩm quyền theo từng nguồn duyệt sửa sau khi có căn cứ; nếu phải sửa tham chiếu tài liệu, nguồn báo cáo quản lý bản thay thế theo quyền. Giữ nguyên bản cũ, giá trị trước/sau, lý do, người đề nghị/duyệt/ghi và quan hệ thay thế. Bảng trung tâm không có thẩm quyền tự gán hoàn thành, sửa nguồn yêu cầu hoặc phát hành lại. Sự tồn tại của `BC-Z/v1` chưa giải quyết được bất đồng về liên kết.

- **AC-D1, quyền:** Given điều phối chỉ có quyền siêu dữ liệu, When yêu cầu đổi trực tiếp lượt hoặc thu ngân yêu cầu nội dung, Then từ chối phần ngoài quyền, lưu dấu vết tối thiểu và chuyển đúng đầu mối.
- **AC-D2, nguồn:** Given hai liên kết chưa thống nhất, When chưa nhận xác minh có thẩm quyền từ nguồn, Then giữ cờ bất đồng và chủ xử lý; không chọn lượt theo bản tin đến cuối.
- **AC-D3, lịch sử:** Given có sửa được duyệt, When tiếp nhận bản sửa từ nguồn có quyền, Then giữ bản trước/sau, căn cứ, người duyệt, phiên bản và ảnh chụp cũ; không ghi đè để mất dấu vết.
- **AC-D4, không đếm trùng:** Given cùng việc và cùng danh tính báo cáo có bản sửa hành chính, When dựng lại góc nhìn hiện hành, Then không thêm việc, lần, dịch vụ hoặc phí; đối soát lại các liên kết và việc chuyển giao theo quyền.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `UNCONFIRMED` và `NOT_STARTED` phải hiển thị khác nhau dù cả hai chưa có xác nhận bắt đầu trên màn hình?
2. Kể tên bốn mốc của một lần xác nhận. Vì sao không tự dùng giờ HIS nhận để lấp mọi mốc còn thiếu?
3. Một tham chiếu bản ghi đầu ra đã có chứng minh được những gì về báo cáo và quyền xem?
4. Vì sao một báo cáo có bản đính chính cần đếm danh tính tài liệu và phiên bản riêng, thay vì chỉ đếm số hàng?
5. “Đã nhận kỹ thuật” khác “đã nhận bàn giao nghiệp vụ” ở điểm nào? Thông báo gửi thành công có đủ để đổi chủ việc không?
6. Trong ca mẫu lúc 12:00, có thể đóng cả lượt chỉ vì 3/3 việc còn hiệu lực hoàn thành không? Nêu các phần còn phải theo dõi.

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra 1–6</summary>

1. `UNCONFIRMED` thể hiện chưa đủ bằng chứng; `NOT_STARTED` đòi hỏi nguồn có trách nhiệm xác nhận chưa bắt đầu còn hiệu lực. Gộp hai trạng thái sẽ biến thiếu dữ liệu thành khẳng định không có hoạt động, dẫn đến điều phối hoặc thống kê sai.
2. Bốn mốc là nghiệp vụ có hiệu lực tại nguồn, nguồn ghi nhận, HIS tiếp nhận, chấp nhận liên kết/đối soát. Chúng trả lời bốn câu hỏi khác nhau; thay bằng giờ nhận sẽ che độ trễ và làm sai ảnh chụp “hệ thống đã biết gì”. Mốc thiếu phải ghi chưa biết và nêu nguồn cần xác minh.
3. Chỉ kết luận hệ thống đang có tham chiếu được ghi nhận; độ tin cậy và liên kết vẫn cần kiểm chứng theo nguồn/phạm vi. Tham chiếu không tự chứng minh có báo cáo được phép phát hành, nội dung đã được duyệt, việc đã hoàn thành hoặc người đang xem có quyền mở. Vì vậy trục đầu ra, báo cáo và quyền truy cập được kiểm tra riêng.
4. Danh tính giúp đếm số báo cáo, phiên bản giúp giữ lịch sử và bản hiện hành. Ca mẫu A có v1/v2 nhưng vẫn là một danh tính, nên không nhân số dịch vụ hoặc phí theo số phiên bản.
5. Nhận kỹ thuật chỉ xác nhận thông điệp hoặc dữ liệu đã tới theo mức cam kết kỹ thuật; nhận bàn giao nghiệp vụ xác nhận đầu mối nhận đúng việc/phạm vi/phiên bản theo quy tắc phân công. Gửi thông báo chưa chứng minh đã chấp nhận trách nhiệm, nên không tự đổi chủ việc hoặc bỏ chủ cũ.
6. Không. Báo cáo mới 2/3 có bản được phép phát hành, D còn chủ theo dõi báo cáo; chuyển giao chưa được giả định hoàn tất, bảo hiểm còn phải trả 520.000. C vẫn giữ lịch sử hủy và chứng từ hoàn 80.000; từng phần chỉ đóng khi thỏa điều kiện riêng, không tạo kết luận chuyên môn từ việc các cột tiến độ đã hoàn thành.

</details>

## Checklist trước khi xuất bản

- [ ] Định nghĩa được một ca/việc/lần và phạm vi hoàn thành; không dùng mã lượt thay cho mọi việc.
- [ ] Tách đủ năm trục thực hiện, đầu ra, báo cáo, chuyển giao và tài chính trong dữ liệu và nhãn hiển thị.
- [ ] Mỗi xác nhận truy được nguồn có quyền, mã sự kiện, phạm vi và phiên bản; thiếu bằng chứng có cờ và người xác minh.
- [ ] Lưu bốn mốc độc lập, ghi rõ mốc chưa biết; không gán giờ lịch hoặc giờ nhận làm thời điểm nghiệp vụ khi chưa có căn cứ.
- [ ] Phân biệt chưa biết, nguồn xác nhận chưa bắt đầu, nguồn xác nhận chưa tạo báo cáo và có nháp chưa phát hành.
- [ ] Kiểm thử bản tin đến lại không tăng số việc/phí, bản đến muộn không làm lùi trạng thái chỉ theo thứ tự nhận.
- [ ] Đếm riêng danh tính báo cáo, phiên bản lịch sử và bản hiện hành; lưu quan hệ thay thế, không mở thêm phí khi sửa hành chính.
- [ ] Giữ hai ảnh 10:20 và 12:00 đúng dữ kiện từng biết; mẫu số 3 việc còn hiệu lực tách khỏi 4 yêu cầu lịch sử.
- [ ] Mỗi việc báo cáo, liên kết bất đồng hoặc bàn giao chưa xong có chủ và mốc rà soát; thông báo gửi đi không được tính là đã nhận trách nhiệm.
- [ ] Đối chiếu sau hoàn thành công: phí 1.200.000 = tiền ròng 680.000 + phải thu BH 520.000; hoàn NB 80.000 có xác nhận, không hoàn BH phần C chưa nộp.
- [ ] Kiểm thử từ chối truy cập, giữ lịch sử trước/sau và nguồn phê duyệt; log truy cập, lịch sử nghiệp vụ và chứng từ tiền không thay cho nhau.
- [ ] Toàn bộ tình huống chỉ dùng dữ liệu hành chính giả lập; không chứa quy tắc tiến hành ca thật, thông số thiết bị hoặc diễn giải ảnh/chẩn đoán/điều trị.

## Những câu hỏi BA cần chốt trước khi bàn giao

- “Ca” là một yêu cầu, một phần việc hay một lần? Phạm vi nào được công nhận hoàn thành?
- Nguồn nào được quyền xác nhận từng trạng thái; ai được nhập hộ và căn cứ nào phải lưu?
- Thiếu sự kiện khác với xác nhận không có sự kiện như thế nào trên màn hình?
- Báo cáo có các mức nháp/phát hành/đính chính nào; bằng chứng nào quyết định bản hiện hành?
- Ai theo dõi trường hợp đã làm nhưng chưa có bản được phép phát hành, và chuyển chủ khi hết ca làm ra sao?
- Ảnh chụp quản trị dùng mốc nguồn hay mốc HIS biết; cần thể hiện dữ liệu đến muộn như thế nào?
- Bản bắt đầu/hoàn thành/báo cáo mâu thuẫn được đưa tới hàng đợi nào? Có người chịu trách nhiệm và mốc rà soát không?
- Chính sách tính phí lấy căn cứ nào; ai duyệt giảm phí; ai đối soát và ai được chi hoàn?
- Báo cáo quyền hạn có cần che cả sự tồn tại của tài liệu đối với một số vai trò không?
- Việc gì cho phép đóng riêng tiến độ, báo cáo, chuyển giao, ngoại lệ dữ liệu và tài chính?

## Kết luận

Một bảng theo dõi tốt không cố làm mọi cột xanh cùng lúc. Nó cho biết đúng việc nào đã được nguồn có quyền xác nhận, thông tin nào còn thiếu, báo cáo đang ở phiên bản nào, ai giữ phần còn mở và tiền đã được đối soát tới đâu.

Trong ca giả lập, ba việc còn hiệu lực đều hoàn thành nhưng chỉ hai việc có bản báo cáo được phép phát hành; một yêu cầu bị hủy được giữ lịch sử; tiền ròng 680.000 vẫn đi cùng công nợ bảo hiểm 520.000. Tách những kết luận đó giúp hệ thống phản ánh đúng vận hành mà không tự tạo xác nhận chuyên môn, tài liệu hoặc giao dịch mới.

## Tài liệu tham khảo

Bốn trang chính thức dưới đây đã được mở để đối chiếu sự tách biệt đối tượng trong FHIR R4 v4.0.1. Các trạng thái riêng, quy tắc, mốc và số tiền trong bài là mô hình học tập, không phải yêu cầu mặc định của chuẩn hoặc quy định cho cơ sở thực tế. Việc áp dụng năm trục là quyết định thiết kế của ca giả lập, không phải một quy trình chuyên môn do FHIR quy định.

1. [HL7 FHIR R4 — Task](https://hl7.org/fhir/R4/task.html): tra mục Scope and Usage, Boundaries and Relationships, cùng các trường `status`, `businessStatus`, `focus`, `owner` để phân biệt việc theo dõi công việc với đối tượng được xử lý.
2. [HL7 FHIR R4 — ImagingStudy](https://hl7.org/fhir/R4/imagingstudy.html): tra Scope and Usage và các tham chiếu `subject`, `encounter`, `basedOn` để đối chiếu định danh/liên kết bản ghi đầu ra; sự tồn tại của bản ghi không thay bằng chứng phát hành báo cáo.
3. [HL7 FHIR R4 — DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html): tra Boundaries and Relationships cùng `status`, `basedOn`, `imagingStudy` để phân biệt siêu dữ liệu bản báo cáo với yêu cầu và dữ liệu đầu ra; không dùng tài liệu này để diễn giải nội dung chuyên môn.
4. [HL7 FHIR R4 — ChargeItem](https://hl7.org/fhir/R4/chargeitem.html): tra Scope and Usage và Boundaries and Relationships để phân biệt dữ liệu hành chính làm căn cứ tính phí với giao dịch tài chính thực tế; không lấy ChargeItem làm bằng chứng đã thu hoặc hoàn tiền.
