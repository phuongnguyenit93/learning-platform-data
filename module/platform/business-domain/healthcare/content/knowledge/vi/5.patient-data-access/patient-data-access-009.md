# Ghi nhận đồng ý chia sẻ theo người nhận, mục đích và phạm vi dữ liệu

> **Trọng tâm bài học:** Biến lựa chọn chia sẻ của người bệnh thành các điều kiện kiểm tra được về người nhận, mục đích, đối tượng dữ liệu và từng lần gửi. **Nguyên tắc cốt lõi:** Đồng ý không thay thế quyền của tài khoản; mọi lần phát hành phải khớp phạm vi, còn hiệu lực và truy được phiên bản cùng giao dịch thực tế.

## Mục tiêu học tập

- Phân biệt bản ghi đồng ý, quyền thực hiện chia sẻ và nhật ký dữ liệu đã giao.
- Thiết kế phạm vi theo người nhận, mục đích, kết quả cụ thể, phiên bản và danh sách trường được phép.
- Kiểm chứng thời hạn, hạn mức một lần gửi và thu hồi ngay trước khi xuất dữ liệu.
- Xử lý yêu cầu chờ khi gộp hồ sơ, điều chỉnh kết quả hoặc chưa rõ kết quả giao nhận mà không tự mở rộng quyền.
- Lập bộ tiêu chí nghiệm thu chứng minh dữ liệu viện phí và các đối tượng ngoài phạm vi không bị gửi kèm.

## Bối cảnh nghiệp vụ

Trong vận hành cơ sở y tế, câu “người bệnh đã đồng ý chia sẻ” chưa đủ để quyết định gửi dữ liệu. Cần trả lời ít nhất ba câu hỏi: **gửi cho ai, để làm gì và gửi những gì**. Một người bệnh đồng ý gửi kết quả của một lượt khám cho một đơn vị cụ thể không có nghĩa là đồng ý cho đơn vị đó xem toàn bộ hồ sơ, lịch hẹn tương lai hoặc thông tin viện phí.

Bài học này tập trung vào cách BA mô tả bản ghi đồng ý, quy tắc kiểm tra trước khi chia sẻ và dấu vết của từng lần thực hiện trong hệ thống y tế. Đây là mô hình nghiệp vụ và dữ liệu giả lập để thiết kế, kiểm thử. Các khoảng thời gian, trạng thái và quyền minh họa dưới đây là giả định của tình huống, không phải yêu cầu pháp lý hoặc hướng dẫn chẩn đoán, điều trị. Căn cứ xử lý dữ liệu, thẩm quyền người đại diện và yêu cầu lưu giữ phải được bên phụ trách của cơ sở xác nhận riêng.

### Tình huống xuyên suốt

Cơ sở giả lập `CS-DEMO-01` quản lý người bệnh `NB-DEMO-042`. Người bệnh yêu cầu gửi một kết quả đã phát hành cho đơn vị nhận `DVN-DEMO-07`, phục vụ đối chiếu quyền lợi của hồ sơ yêu cầu `HSQ-DEMO-018`.

Các đối tượng liên quan không được dùng thay thế nhau:

| Đối tượng | Mã giả lập | Ý nghĩa trong tình huống |
|---|---|---|
| Hồ sơ người bệnh | `NB-DEMO-042` | Định danh người có dữ liệu; liên kết được nhiều lịch hẹn và lượt khám |
| Lịch hẹn | `LH-DEMO-118` | Kế hoạch tiếp nhận; không phải bằng chứng đã có lượt khám hoặc kết quả |
| Lượt khám | `LK-DEMO-205` | Một lần thực hiện quy trình khám; là mốc thu hẹp phạm vi dữ liệu |
| Chỉ định dịch vụ | `CD-DEMO-310` | Yêu cầu thực hiện một dịch vụ trong lượt khám; có vòng đời riêng |
| Kết quả | `KQ-DEMO-620`, phiên bản `v1` | Đầu ra đã phát hành của chỉ định, không đồng nhất với chỉ định |
| Bản ghi đồng ý | `DY-DEMO-090` | Cho phép chia sẻ có điều kiện; không phải bản ghi đã gửi dữ liệu |
| Yêu cầu chia sẻ | `YC-DEMO-700` | Một lần xin thực hiện việc gửi theo bản ghi đồng ý |

Người bệnh chỉ đồng ý gửi mã kết quả, ngày phát hành và nội dung kết quả `KQ-DEMO-620 v1`. Không gửi ghi chú nội bộ, lịch hẹn, toàn bộ hồ sơ, đơn thuốc hoặc dữ liệu viện phí. Dù mục đích là đối chiếu quyền lợi, đội vận hành không được tự suy ra rằng cần gửi thêm hóa đơn.

## Ba trục phải ghi nhận riêng

### Người nhận: danh tính, vai trò và đích nhận

Người nhận phải được biểu diễn bằng định danh ổn định trong hệ thống, không chỉ bằng một tên nhập tay như “bảo hiểm”. Cần phân biệt:

- **Bên nhận được cho phép:** tổ chức, cá nhân hoặc bộ phận đã được xác minh trong phạm vi quy trình của cơ sở.
- **Người thao tác phía nhận:** tài khoản thực tế đăng nhập hoặc nhận dữ liệu, nếu kênh có tài khoản.
- **Đích giao dữ liệu:** cổng tích hợp, hộp thư được xác minh hoặc điểm giao nhận được chỉ định.
- **Bên trung gian chuyển dữ liệu:** nếu có, phải được mô tả riêng; không tự coi bên trung gian là người nhận cuối cùng.

Ví dụ, `DVN-DEMO-07` có thể có hai bộ phận nhận khác nhau. Đồng ý cho bộ phận xử lý hồ sơ quyền lợi không mặc nhiên bao gồm mọi nhân viên của tổ chức. Đích nhận đổi từ `END-DEMO-07-A` sang `END-DEMO-07-B` cũng không được coi là thay đổi thuần kỹ thuật nếu không còn chứng minh được đó là đích của cùng bên nhận và đúng phạm vi đã duyệt.

BA cần chốt với chủ quy trình: thay đổi nào chỉ cần xác minh lại điểm nhận, thay đổi nào bắt buộc lấy một phiên bản đồng ý mới. Khi chưa xác định được, yêu cầu bị giữ ở trạng thái chờ, không gửi thử để kiểm tra.

### Mục đích: mã nghiệp vụ có thể kiểm tra

Lưu cả mã mục đích và lời giải thích người bệnh đã nhìn thấy. Mã như `DOI_CHIEU_QUYEN_LOI` giúp hệ thống so sánh; phần diễn giải giúp hiểu chính xác người bệnh đã đồng ý điều gì.

| Nội dung ghi nhận | Ví dụ | Điều cần tránh |
|---|---|---|
| Mục đích đã đồng ý | Đối chiếu quyền lợi cho `HSQ-DEMO-018` | Chỉ ghi “phục vụ công việc” |
| Mục đích của yêu cầu gửi | `DOI_CHIEU_QUYEN_LOI`, gắn cùng mã hồ sơ yêu cầu | Chỉ kiểm tra người nhận, bỏ qua mục đích |
| Phạm vi công việc liên quan | Một hồ sơ yêu cầu cụ thể | Dùng bản đồng ý cho nhiều hồ sơ không liên quan |
| Điều kiện tái sử dụng | Một lần gửi thành công | Diễn giải thành truy cập liên tục |

Một yêu cầu dùng mã `CHAM_SOC_KHACH_HANG` không được đi qua bản đồng ý có mục đích `DOI_CHIEU_QUYEN_LOI`, dù người nhận không thay đổi. Trường văn bản tự do “mục đích khác” cần luồng làm rõ và phê duyệt theo quy trình, không được mặc định khớp với mọi mục đích.

### Phạm vi dữ liệu: đối tượng, thuộc tính và giới hạn

Phạm vi không chỉ là tên nhóm “kết quả”. Một cấu hình có thể thi hành cần chỉ ra:

1. Dữ liệu thuộc người bệnh nào.
2. Thuộc lượt khám, chỉ định hoặc kết quả nào.
3. Những thuộc tính nào được đưa ra ngoài.
4. Phiên bản và trạng thái phát hành nào được phép.
5. Khoảng thời gian của dữ liệu, nếu phạm vi dùng khoảng thời gian.
6. Những dữ liệu phải loại trừ.

Đặc biệt, cần tách **thời kỳ dữ liệu** khỏi **thời hạn hiệu lực của đồng ý**. Cho phép gửi kết quả phát hành trong tháng 4 không có nghĩa là được gửi bất kỳ lúc nào; ngược lại, bản đồng ý có hiệu lực đến tháng 5 không mở rộng phạm vi sang toàn bộ dữ liệu phát sinh tháng 5.

Với bản ghi minh họa, lựa chọn là một danh sách đóng: `KQ-DEMO-620 v1`, không phải “mọi kết quả của `NB-DEMO-042`”. Nếu người bệnh chọn cả một lượt khám, BA vẫn phải làm rõ lựa chọn đó có bao gồm kết quả phát sinh sau thời điểm đồng ý hay chỉ những kết quả đã tồn tại. Không mặc định bao gồm dữ liệu tương lai.

## Mô hình bản ghi đồng ý

Một mô hình đủ vận hành cần giữ được lời đồng ý ở thời điểm ghi nhận, không chỉ lưu một cờ `consent = true` trong hồ sơ người bệnh.

| Nhóm trường | Trường gợi ý | Quy tắc nghiệp vụ |
|---|---|---|
| Định danh | `consent_id`, `consent_version` | Mỗi phiên bản có mã riêng, truy ngược được phiên bản trước |
| Chủ thể dữ liệu | `patient_id` | Dùng định danh nội bộ; kiểm tra liên kết với mọi đối tượng được chọn |
| Người đưa ra đồng ý | `grantor_ref`, `grantor_role`, `verification_ref` | Phân biệt chính người bệnh và người đại diện; lưu tham chiếu xác minh, không gom thêm giấy tờ không cần thiết |
| Người nhận | `recipient_id`, `recipient_unit`, `endpoint_ref` | Chỉ chấp nhận bên nhận và điểm nhận đã qua bước xác minh tương ứng |
| Mục đích | `purpose_code`, `purpose_text`, `case_ref` | Mã phục vụ kiểm tra, diễn giải phục vụ minh bạch và đối chiếu bằng chứng |
| Phạm vi | `entity_refs`, `allowed_fields`, `excluded_fields`, `data_period` | Xác định được tập dữ liệu đầu ra; trường chưa được cho phép không tự xuất hiện |
| Hành động | `allowed_actions`, `release_limit` | Phân biệt xem, tải, gửi bản sao; một lần hay nhiều lần phải được chỉ rõ |
| Hiệu lực | `valid_from`, `valid_until`, `time_zone` | Kiểm tra bằng thời gian hệ thống thống nhất; quy định rõ biên bắt đầu và kết thúc |
| Bằng chứng | `captured_at`, `capture_channel`, `notice_version`, `evidence_ref` | Chứng minh nội dung đã được trình bày và lựa chọn được ghi nhận |
| Vòng đời | `status`, `revoked_at`, `superseded_by` | Không xóa trạng thái lịch sử khi có thay đổi |
| Người thao tác | `recorded_by`, `recorded_at`, `change_reason` | Người nhập hộ không đương nhiên là người đã đưa ra đồng ý |

`evidence_ref` có thể trỏ đến biên nhận điện tử hoặc bản quét theo quy trình của cơ sở. Chỉ lưu đủ thông tin để đối chiếu; không nhét nội dung kết quả, hình ảnh giấy tờ hoặc toàn bộ hồ sơ vào nhật ký kỹ thuật.

### Ví dụ bản ghi đã chuẩn hóa

Các mã và thời điểm sau hoàn toàn giả lập. Khoảng hiệu lực được quy ước là bao gồm thời điểm bắt đầu và không bao gồm thời điểm kết thúc.

```yaml
consent_id: DY-DEMO-090
consent_version: 1
patient_id: NB-DEMO-042
grantor:
  ref: NDDY-DEMO-042
  role: PATIENT
  verification_ref: XM-DEMO-031
recipient:
  id: DVN-DEMO-07
  unit: QUYEN_LOI_DEMO
  endpoint_ref: END-DEMO-07-A
purpose:
  code: DOI_CHIEU_QUYEN_LOI
  case_ref: HSQ-DEMO-018
  text: Gui mot ket qua cho ho so yeu cau quyen loi HSQ-DEMO-018
scope:
  encounter_id: LK-DEMO-205
  result_refs:
    - result_id: KQ-DEMO-620
      version: 1
      required_status: RELEASED
  allowed_fields:
    - result_id
    - released_at
    - result_content
  excluded_groups:
    - INTERNAL_NOTES
    - APPOINTMENTS
    - MEDICATION_RECORDS
    - BILLING
  future_data_included: false
allowed_actions:
  - SEND_COPY
release_limit:
  mode: SINGLE_SUCCESSFUL_RELEASE
valid_from: '2027-04-12T08:00:00+07:00'
valid_until: '2027-04-15T18:00:00+07:00'
status: ACTIVE
notice_version: TB-DEMO-03
evidence_ref: BC-DY-DEMO-090
captured_at: '2027-04-12T08:00:00+07:00'
recorded_by: NV-DEMO-014
```

Trong ví dụ này, thông tin định danh dùng để định tuyến nội bộ không tự động là thành phần được gửi cho người nhận. Nếu kênh yêu cầu thêm định danh người bệnh để bên nhận đối sánh, phải xác định rõ các trường cần bổ sung và ghi nhận phạm vi tương ứng trước khi gửi. Không âm thầm thêm cả hồ sơ nhân khẩu học vào gói dữ liệu.

## Phân tách đồng ý, quyền truy cập và việc đã chia sẻ

Ba lớp sau trả lời những câu hỏi khác nhau:

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Đồng ý | Người có thẩm quyền đã cho phép chia sẻ trong điều kiện nào? | Cho `DVN-DEMO-07` nhận đúng một kết quả vì một mục đích |
| Quyền của người thao tác | Tài khoản hiện tại được thực hiện bước nào? | Nhân viên tiếp nhận được ghi nhận yêu cầu nhưng không được xuất mọi kết quả |
| Nhật ký thực hiện | Thực tế đã gửi gì, khi nào, cho ai, thành công đến đâu? | Gói `GOI-DEMO-700` chứa `KQ-DEMO-620 v1` đã được cổng nhận xác nhận |

Có đồng ý không làm tài khoản vượt quyền. Có quyền xem dữ liệu nội bộ cũng không có nghĩa là được chia sẻ ra ngoài. Một bước kiểm tra vận hành có thể diễn đạt như sau:

```text
CHO_PHEP_GUI khi đồng thời thỏa:
  tài khoản có quyền thực hiện SEND_COPY trong ngữ cảnh này
  VÀ danh tính người bệnh và người đưa ra đồng ý đã được xác minh phù hợp
  VÀ bên nhận, bộ phận nhận, điểm nhận đều khớp cấu hình đã chấp thuận
  VÀ mục đích và hồ sơ công việc khớp bản đồng ý
  VÀ bản đồng ý còn hiệu lực, chưa bị thu hồi hoặc thay thế
  VÀ hạn mức sử dụng còn khả dụng
  VÀ dữ liệu yêu cầu nằm hoàn toàn trong phạm vi được cho phép
  VÀ phiên bản kết quả đang đủ điều kiện phát hành
  VÀ không có điều kiện chặn khác theo quy trình cơ sở đã xác nhận
```

Không được suy ngược rằng mọi hoạt động xử lý y tế đều bắt buộc dựa trên loại đồng ý này. Nếu một luồng có căn cứ xử lý hoặc thẩm quyền khác, cần mô hình riêng, được bên có trách nhiệm xác nhận và có dấu vết tương ứng. Không tạo “đồng ý giả” để hợp thức hóa một lần truy cập.

### Ma trận quyền thao tác minh họa

| Vai trò nghiệp vụ | Được làm trong tình huống | Không được mặc định làm |
|---|---|---|
| Nhân viên tiếp nhận | Tạo bản nháp, ghi nhận lựa chọn, kiểm tra danh tính theo quy trình | Tự thay người nhận hoặc mở rộng phạm vi để thuận tiện |
| Nhân viên phụ trách chia sẻ | Kiểm tra yêu cầu, tạo gói đúng phạm vi và gửi nếu có quyền | Bỏ qua bản đồng ý vì đã nhận chỉ đạo qua điện thoại |
| Người quản lý danh mục người nhận | Xác minh và cập nhật điểm nhận theo phân quyền | Sửa nội dung đồng ý của người bệnh |
| Người kiểm tra được phân quyền | Xem trạng thái, bằng chứng và nhật ký cần thiết | Tải toàn bộ dữ liệu y tế chỉ để kiểm tra việc gửi |
| Tài khoản của bên nhận | Nhận hoặc xem phần được cấp qua kênh được duyệt | Duyệt các lượt khám khác bằng cách đổi mã trên đường dẫn |

## Quy trình từ ghi nhận đến gửi dữ liệu

```mermaid
flowchart TD
    A["Xác minh người bệnh và người đưa ra đồng ý"] --> B["Ghi nhận người nhận, mục đích, phạm vi và bằng chứng"]
    B --> C["Kích hoạt phiên bản đồng ý và tạo yêu cầu gửi"]
    C --> D{"Tài khoản có quyền và yêu cầu khớp điều kiện?"}
    D -->|Không| X["Chặn yêu cầu và ghi mã lý do"]
    D -->|Có| E["Dựng gói đúng trường và giữ chỗ hạn mức"]
    E --> F{"Ngay trước xuất: còn hiệu lực và đúng phiên bản?"}
    F -->|Không| X
    F -->|Có| G["Giao gói bằng mã giao dịch chống trùng"]
    G --> H{"Kết quả giao đã xác định?"}
    H -->|Đã xác nhận giao| I["Kết toán lượt sử dụng và lưu dấu vết"]
    H -->|Chắc chắn chưa giao| J["Ghi thất bại và xử lý giữ chỗ theo bằng chứng"]
    H -->|Chưa rõ| K["Giữ hạn mức chờ đối soát, không tạo lần gửi mới"]
```

Sơ đồ mô tả quy tắc nghiệp vụ, không quy định công nghệ triển khai. Việc giữ chỗ phải loại trừ hai yêu cầu cạnh tranh cùng một hạn mức; kiểm tra lần cuối phải phối hợp với cập nhật thu hồi và thay thế kết quả. Nếu yêu cầu bị chặn sau khi đã giữ chỗ nhưng chưa xuất dữ liệu, giải phóng giữ chỗ của giao dịch đó theo bằng chứng; không đổi một bản đồng ý đã thu hồi thành còn hiệu lực.

### Bước 1: Tiếp nhận nhu cầu và xác định đúng hồ sơ

Xác định chủ thể dữ liệu, người đề nghị và tư cách của người đưa ra đồng ý. Không dựa duy nhất vào tên giống nhau. Nếu chưa đủ xác minh hoặc có nghi vấn trùng hồ sơ, dừng việc kích hoạt bản đồng ý và chuyển đúng đầu mối xử lý.

Hiển thị riêng các đối tượng để lựa chọn: lượt khám, chỉ định và kết quả. Không dùng nút “chọn lịch hẹn” để ngầm cấp quyền cho toàn bộ kết quả có thể phát sinh trong tương lai.

### Bước 2: Trình bày nội dung và ghi nhận lựa chọn

Màn hình xác nhận cần hiển thị được người nhận, mục đích, dữ liệu, hành động được phép, thời hạn và số lần sử dụng. Những lựa chọn không có hiệu lực trong tình huống không nên được đánh dấu sẵn.

Người ghi nhận cần có thể đọc lại một bản tóm tắt cụ thể, ví dụ:

> Gửi bản sao kết quả KQ-DEMO-620, phiên bản 1, cho đơn vị DVN-DEMO-07 để đối chiếu hồ sơ HSQ-DEMO-018. Không gửi viện phí hoặc lịch hẹn. Áp dụng cho một lần gửi trong khoảng thời gian đã nêu.

Nếu người bệnh sửa phạm vi trước khi xác nhận, lưu lựa chọn cuối cùng cùng phiên bản nội dung thông báo. Không coi thao tác lưu bản nháp là đồng ý có hiệu lực.

### Bước 3: Kích hoạt và tạo yêu cầu gửi

Sau các bước xác minh và ghi nhận bằng chứng, bản ghi chuyển sang `ACTIVE`. Tạo `YC-DEMO-700` tham chiếu đúng `DY-DEMO-090 v1`, không chỉ tham chiếu “bản đồng ý hiện tại” có thể thay đổi về sau.

Một yêu cầu cần ghi: người yêu cầu, mục đích, bên nhận, dữ liệu đề nghị, thời điểm, kênh và mã chống gửi trùng. Nếu không khớp, ghi lý do từ chối hoặc chờ bổ sung. Không tự mở rộng bản đồng ý để làm cho yêu cầu hợp lệ.

### Bước 4: Dựng gói và kiểm tra ngay trước khi dữ liệu rời hệ thống

Dùng danh sách trường được phép để dựng gói đầu ra. Sau đó kiểm tra cả tệp đính kèm, trang phụ, siêu dữ liệu và liên kết tải. Một PDF có trang kết quả đúng nhưng kèm trang viện phí vẫn là vượt phạm vi. Một liên kết mở ra toàn bộ hồ sơ cũng không tương đương việc gửi một kết quả.

Kiểm tra lại hiệu lực và trạng thái ngay trước thời điểm phát hành. Kết quả kiểm tra lúc tạo yêu cầu không đủ để gửi một tác vụ đã nằm trong hàng đợi nhiều giờ.

### Bước 5: Giao dữ liệu và đối soát trạng thái

Tách ít nhất các trạng thái: chờ gửi, đang gửi, đã xác nhận giao, thất bại chắc chắn và chưa xác định kết quả giao. Định nghĩa rõ “gửi thành công” theo từng kênh. Cổng trung gian nhận một tác vụ có thể chưa có nghĩa là bên nhận cuối cùng đã nhận dữ liệu.

Với quy ước một lần gửi, hệ thống cần giữ chỗ hạn mức cho yêu cầu đang xử lý để hai nhân viên không cùng gửi. Chỉ kết toán lượt sử dụng theo mốc thành công đã định nghĩa. Tuy nhiên, nếu dữ liệu đã có thể rời hệ thống mà trạng thái xác nhận bị mất, không giải phóng hạn mức rồi gửi lại như một yêu cầu mới. Chuyển đối soát bằng mã giao dịch và mã chống trùng.

Mọi lần thử gửi lại đều phải kiểm tra lại điều kiện trước khi xuất dữ liệu. Cơ chế chống gửi trùng giúp nhận diện cùng giao dịch; nó không cho phép bỏ qua một lệnh thu hồi vừa có hiệu lực.

## Vòng đời và thay đổi bản ghi

Một tập trạng thái minh họa cho bản đồng ý:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_VERIFICATION: Hoàn tất nội dung đề nghị
    PENDING_VERIFICATION --> ACTIVE: Đủ xác minh và bằng chứng
    ACTIVE --> REVOKED: Thu hồi có hiệu lực
    ACTIVE --> EXPIRED: Đến biên kết thúc
    ACTIVE --> SUPERSEDED: Phiên bản mới thay thế
    ACTIVE --> EXHAUSTED: Đã giao đủ số lần cho phép
```

- `DRAFT`: đang soạn, chưa dùng làm căn cứ gửi.
- `PENDING_VERIFICATION`: đã có nội dung đề nghị nhưng còn bước xác minh.
- `ACTIVE`: đủ điều kiện để đưa vào kiểm tra; chưa bảo đảm mọi yêu cầu đều được chấp nhận.
- `REVOKED`: đã ghi nhận thu hồi có hiệu lực.
- `EXPIRED`: đã qua thời điểm kết thúc; bộ kiểm tra phải tự tính được điều này ngay cả khi tác vụ cập nhật trạng thái chưa chạy.
- `SUPERSEDED`: được thay thế bằng phiên bản mới; các lần gửi trước vẫn tham chiếu phiên bản cũ.
- `EXHAUSTED`: đã dùng hết số lần cho phép theo mốc được thống nhất.

Một bản đã bị thu hồi hoặc hết hạn không được “bật lại” bằng cách đổi trực tiếp về `ACTIVE`. Nếu cần đồng ý mới, tạo phiên bản hoặc bản ghi mới có bằng chứng mới và liên kết lịch sử. Nếu hạn mức đang được giữ chỗ cho một giao dịch chưa rõ kết quả, biểu diễn ở giao dịch/hạn mức, không giả mạo trạng thái đồng ý đã sử dụng xong.

### Thay người nhận, mục đích hoặc mở rộng phạm vi

Đây là thay đổi nội dung được cho phép. Không cập nhật đè các trường cũ rồi giữ nguyên bằng chứng. Cần một phiên bản mới, hiển thị phần thay đổi, ghi nhận theo quy trình phù hợp và đánh dấu quan hệ thay thế. Yêu cầu đang chờ phải được đánh giá lại; không tự chuyển nó sang phiên bản mới chỉ vì phiên bản mới rộng hơn.

Ngay cả thao tác thu hẹp phạm vi cũng phải lưu dấu vết. Một giao dịch chưa gửi không được tiếp tục dùng phạm vi rộng cũ sau khi quyết định thu hẹp có hiệu lực.

### Thu hồi khi đang có yêu cầu chờ

Ví dụ lúc `09:05` bản `DY-DEMO-090 v1` bị thu hồi, trong khi `YC-DEMO-700` mới ở trạng thái chờ gửi:

1. Ghi thời điểm tiếp nhận và thời điểm thu hồi có hiệu lực theo quy trình đã xác nhận.
2. Chặn các lần xuất dữ liệu mới từ thời điểm hiệu lực, bao gồm tác vụ nền và yêu cầu thử lại.
3. Hủy hoặc khóa gói đang chờ; vô hiệu hóa liên kết chưa được sử dụng nếu hệ thống kiểm soát được.
4. Đối soát các giao dịch đang gửi, ghi rõ dữ liệu đã rời hệ thống hay chưa xác định.
5. Ghi nhận kết quả cho người yêu cầu và luồng xử lý tiếp theo.

Không hứa rằng thu hồi sẽ xóa được bản sao bên nhận đã tải hoặc đảo ngược lần gửi đã xảy ra. Nếu quy trình có thông báo cho bên nhận, đó là một tác vụ riêng cần quyền và dấu vết riêng. Nếu hệ thống liên quan chưa cập nhật thu hồi, phải có trạng thái lỗi đồng bộ và chặn phát hành mới thay vì báo thu hồi thành công trên mọi kênh.

## Các ngoại lệ đặc thù trong vận hành y tế

### Gộp hồ sơ trùng

Giả sử `NB-DEMO-042` và `NB-DEMO-099` được xác minh là hồ sơ trùng. Việc gộp không làm bản đồng ý cho một kết quả trở thành đồng ý cho mọi dữ liệu của hồ sơ còn lại.

Bản ghi cần giữ định danh gốc tại thời điểm đồng ý, quan hệ ánh xạ sau gộp và các mã đối tượng cụ thể đã chọn. Luồng gộp phải đánh giá lại các yêu cầu chờ, nhất là trường hợp trước đó có dữ liệu gắn nhầm người. Nếu chưa chứng minh được tập dữ liệu được chia sẻ vẫn đúng, chuyển chờ xử lý. Không tự nhân bản đồng ý từ hồ sơ này sang hồ sơ kia.

### Điều chỉnh kết quả đã phát hành

Nếu `KQ-DEMO-620 v1` được thay thế bởi `v2`, không sửa nội dung `v1` rồi giữ nguyên lịch sử gửi. Nhật ký phải biết bản nào đã gửi và bản nào thay thế.

Trong tình huống này, bản đồng ý chỉ đích danh `v1`, nhưng quy trình của cơ sở chặn gửi mới phiên bản đã được thay thế. Vì vậy, một yêu cầu chưa gửi bị dừng; hệ thống không gửi bản cũ và cũng không tự gửi `v2`. Cần xử lý phạm vi đồng ý và yêu cầu mới theo quy trình đã được xác nhận.

Nếu `v1` đã gửi, việc có cần gửi thông tin điều chỉnh cho bên nhận phải được xác định qua một luồng riêng với căn cứ, quyền thực hiện và dấu vết phù hợp. Không coi bản đồng ý một lần đã sử dụng hết là quyền gửi tiếp vô hạn. Không đưa nội dung chuyên môn vào hướng dẫn vận hành này.

### Chỉ định bị hủy, dịch vụ đã thu tiền

Hủy chỉ định, hoàn tiền và chia sẻ dữ liệu là ba vòng đời khác nhau. Hủy dịch vụ đã thu tiền không tự động làm phát sinh quyền gửi hóa đơn, thông tin hoàn tiền hoặc kết quả cho một bên nhận. Ngược lại, có đồng ý chia sẻ kết quả không cho phép thay đổi khoản thu.

Nếu bên nhận cần đối chiếu phần người bệnh tự trả và phần bên chi trả chịu, phải bổ sung rõ phạm vi viện phí: khoản nào, bên chịu nào, thời điểm chốt nào, có hay không thông tin hoàn/hủy. Tránh gửi toàn bộ bảng viện phí chỉ vì mục đích có chữ “quyền lợi”. Chưa có phạm vi đó trong `DY-DEMO-090` thì yêu cầu gửi viện phí phải bị từ chối hoặc chờ đồng ý phù hợp.

### Lịch hẹn trùng hoặc lượt khám phát sinh thêm

Người bệnh có hai lịch hẹn trùng giờ không làm phát sinh hai lượt đồng ý. Nhân viên phải giải quyết lịch hẹn theo quy trình đặt lịch; bản ghi đồng ý vẫn gắn các đối tượng dữ liệu đã chọn. Một lượt khám mới tạo từ lịch hẹn được dời không tự đi vào phạm vi của lượt khám cũ.

## Nhật ký và bằng chứng để đối chiếu

Không chỉ ghi “đã gửi thành công”. Cần có chuỗi tham chiếu từ đồng ý đến yêu cầu, gói dữ liệu và giao dịch giao nhận.

| Thành phần | Thông tin cần đủ để trả lời |
|---|---|
| Sự kiện đồng ý | Ai đưa ra lựa chọn, qua kênh nào, nội dung thông báo nào, thời điểm nào |
| Quyết định cho phép/từ chối | Tài khoản, mục đích, bên nhận, phiên bản đồng ý, thời điểm kiểm tra, mã lý do |
| Bản kê gói dữ liệu | Mã các đối tượng, phiên bản kết quả, danh sách trường, định danh gói; không mặc định chép nội dung y tế vào log |
| Giao dịch giao nhận | Kênh, đích nhận đã xác minh, mã giao dịch, số lần thử, trạng thái và mức xác nhận thực tế |
| Thay đổi/thu hồi | Người thao tác, lý do, thời điểm hiệu lực, yêu cầu chờ bị tác động, kết quả cập nhật các kênh |

Nhật ký cần được bảo vệ khỏi sửa/xóa tùy tiện, có phân quyền đọc và quy tắc lưu giữ do cơ sở xác nhận. Nếu dùng dấu kiểm toàn vẹn của gói để đối chiếu, đó là bằng chứng hỗ trợ nhận diện gói, không thay thế bằng chứng danh tính, sự đồng ý hoặc xác nhận bên nhận.

Các mã lỗi nghiệp vụ nên diễn đạt đủ cụ thể nhưng không lộ dữ liệu cho bên không có quyền, ví dụ:

- `CONSENT_RECIPIENT_MISMATCH`: người nhận không khớp.
- `CONSENT_PURPOSE_MISMATCH`: mục đích không khớp.
- `CONSENT_SCOPE_EXCEEDED`: yêu cầu chứa dữ liệu ngoài phạm vi.
- `CONSENT_NOT_EFFECTIVE`: chưa có hiệu lực, hết hạn hoặc đã thu hồi; màn hình nội bộ được phân quyền có thể xem lý do chi tiết.
- `RESULT_VERSION_NOT_RELEASABLE`: phiên bản kết quả không còn đủ điều kiện gửi.
- `DELIVERY_RECONCILIATION_REQUIRED`: chưa rõ kết quả giao; không được gửi lại thành yêu cầu độc lập.

## Sản phẩm mẫu: đặc tả một lần gửi có đối soát

### Đầu vào và kết quả đầu-cuối

Sử dụng các mã và bản `DY-DEMO-090 v1` ở trên. Toàn bộ mốc dưới đây thuộc ngày 12/04/2027, múi giờ `+07:00`. Nhân viên `NV-DEMO-014` ghi nhận bằng chứng lúc 08:00; nhân viên chia sẻ `NV-DEMO-021` có quyền `SEND_COPY` trong ngữ cảnh này. `DVN-DEMO-07` và `END-DEMO-07-A` đã xác minh, `KQ-DEMO-620 v1` còn được phép phát hành và chưa có lượt sử dụng hay giữ chỗ nào. Kênh giả lập xác nhận được bên nhận cuối cùng; mốc đó mới tính là giao thành công trong tình huống này.

Sản phẩm bàn giao BA gồm bảng quy tắc, bản kê giao dịch và tiêu chí chấp nhận sau, không cần đưa nội dung y tế thật vào ví dụ.

| Mốc | Bản ghi và hành động | Đầu ra phải quan sát được |
|---|---|---|
| 08:00 | Xác minh người đưa ra đồng ý, lưu `TB-DEMO-03` và `BC-DY-DEMO-090` | `DY-DEMO-090 v1` chuyển `ACTIVE`; lưu nguyên phạm vi đã chọn |
| 09:00 | Tạo `YC-DEMO-700`, tham chiếu đúng phiên bản đồng ý | Bên nhận `DVN-DEMO-07`, mục đích `DOI_CHIEU_QUYEN_LOI`, hồ sơ `HSQ-DEMO-018`, hành động `SEND_COPY` |
| 09:00:30 | Kiểm tra quyền, dựng `GOI-DEMO-700`, giữ chỗ duy nhất | Bản kê ghi `KQ-DEMO-620 v1` và đúng ba trường `result_id`, `released_at`, `result_content`; không có trang viện phí hoặc liên kết mở toàn hồ sơ |
| 09:01 | Kiểm tra lại hiệu lực, thu hồi, phiên bản kết quả và đích nhận ngay trước xuất | Quyết định cho phép có thời điểm và mã lý do; xuất qua `END-DEMO-07-A` bằng giao dịch `GD-DEMO-700`, khóa chống trùng `KEY-DEMO-700` |
| 09:02 | Bên nhận xác nhận đã giao theo quy ước kênh | Yêu cầu `DELIVERED`; giữ chỗ chuyển thành một lượt đã dùng, đồng ý chuyển `EXHAUSTED` |
| Sau giao | Tra cứu chuỗi bằng chứng theo quyền kiểm tra | Nối được `BC-DY-DEMO-090` → `DY-DEMO-090 v1` → `YC-DEMO-700` → `GOI-DEMO-700` → `GD-DEMO-700`; không cần chép `result_content` vào log |

Định danh người bệnh, mã mục đích và các tham chiếu ở bản kê là dữ liệu kiểm soát nội bộ, không phải danh sách được tự động gửi kèm. Bên nhận trong tình huống này đã có cơ chế đối sánh được xác nhận mà không cần trường nhân khẩu học bổ sung. Nếu thực tế chưa có cơ chế đó, dừng để xác nhận định dạng và phạm vi phù hợp trước khi gửi.

### Bộ quy tắc quyết định và tiêu chí chấp nhận

Áp dụng từ trên xuống; một điều kiện chặn đủ để không phát hành. Các lỗi khác vẫn có thể được ghi phục vụ xử lý nội bộ nếu tài khoản có quyền xem.

| Quy tắc | Điều kiện | Quyết định / đầu ra |
|---|---|---|
| QT1 | Thiếu quyền `SEND_COPY` hoặc chưa xác minh đúng chủ thể/người nhận | Chặn; chuyển đầu mối xác minh, không dựng gói để gửi thử |
| QT2 | Khác bên nhận/bộ phận/đích nhận đã chấp thuận, mục đích, hồ sơ công việc hoặc hành động | Chặn và ghi yếu tố không khớp; không sửa bản đồng ý để khớp yêu cầu |
| QT3 | Có đối tượng, trường, trang đính kèm hoặc phiên bản ngoài phạm vi | `CONSENT_SCOPE_EXCEEDED`; không hoàn tất âm thầm một phần yêu cầu |
| QT4 | Chưa tới hạn, tới biên kết thúc, đã thu hồi/thay thế hoặc phiên bản kết quả bị chặn phát hành | Chặn tại lần kiểm tra trước xuất; giữ lịch sử phê duyệt trước đó nhưng không dùng nó để vượt chặn |
| QT5 | Hạn mức đã dùng hết, đang được giao dịch khác giữ chỗ hoặc đang cần đối soát | Không tạo thêm lượt xuất; trả trạng thái đã dùng, đang xử lý hoặc cần đối soát phù hợp |
| QT6 | Mọi điều kiện đạt, có giữ chỗ hợp lệ, gói và đích nhận không thay đổi | Phát hành một giao dịch; kết toán chỉ khi có xác nhận thành công đã định nghĩa |

| Mã | Given – điều kiện ban đầu | When – thao tác/sự kiện | Then – kết quả nghiệm thu |
|---|---|---|---|
| AC1 | `DY-DEMO-090 v1` còn hiệu lực, tài khoản có quyền và yêu cầu đúng phạm vi | Phát hành lúc 09:01 | Gói chỉ chứa ba trường được chọn, đúng `v1` và đúng đích; lưu chuỗi tham chiếu nêu trên |
| AC2 | Có đồng ý hợp lệ nhưng nhân viên chỉ có quyền tiếp nhận | Nhân viên yêu cầu xuất kết quả | Chặn xuất, ghi quyết định về quyền; bản đồng ý không được dùng để nâng quyền tài khoản |
| AC3 | Hai yêu cầu độc lập cùng tranh hạn mức một lần | Cùng thực hiện bước giữ chỗ | Tối đa một yêu cầu giữ được hạn mức; yêu cầu còn lại không có lần xuất dữ liệu thứ hai |
| AC4 | Gói đã dựng nhưng thu hồi có hiệu lực trước bước xuất | Tác vụ nền chạy | Không xuất; lưu thời điểm thu hồi, tác vụ bị chặn và kết quả xử lý gói chờ |
| AC5 | Giao dịch đã có thể rời hệ thống nhưng mất xác nhận | Nhân viên chọn thử lại | Chuyển `DELIVERY_RECONCILIATION_REQUIRED`; giữ mã giao dịch/chống trùng để đối soát, không giải phóng thành hạn mức trống |
| AC6 | `v2` thay thế `v1` trước lúc xuất | Yêu cầu vẫn tham chiếu `v1` | Chặn bản cũ theo quy tắc cơ sở, không tự đổi sang `v2`; ghi quan hệ thay thế để xử lý phạm vi mới |

### Phân tích thiết kế và nhánh ngoại lệ

1. **Đóng băng phiên bản tham chiếu:** Yêu cầu giữ `DY-DEMO-090 v1` và `KQ-DEMO-620 v1` vì cần giải thích được quyết định tại thời điểm gửi. Tham chiếu phiên bản không miễn kiểm tra thu hồi hoặc thay thế đang có hiệu lực.
2. **Dựng từ danh sách được phép:** Kiểm tra cả cấu trúc tệp và liên kết để một trang phụ hoặc đường dẫn tải không làm lộ dữ liệu ngoài ba trường đã chọn.
3. **Tách hạn mức khỏi trạng thái giao:** Giữ chỗ ngăn hai yêu cầu đồng thời; việc cổng chấp nhận tác vụ không tự tiêu thụ lượt thành công của bên nhận cuối cùng. Trạng thái chưa rõ phải chặn giao dịch mới để tránh gửi trùng.
4. **Kiểm tra muộn và có thể truy lại:** Thu hồi, hết hạn hoặc điều chỉnh kết quả có thể xảy ra sau khi duyệt. BA cần quy định mốc xuất và cơ chế xử lý cập nhật cạnh tranh, không chỉ thêm một cờ kiểm tra tại đầu luồng.

**Nhánh ngoại lệ độc lập với luồng thành công:** Nếu thu hồi có hiệu lực lúc 09:00:45, khi gói còn ở hàng đợi, bước 09:01 phải bị chặn. Ghi `CONSENT_NOT_EFFECTIVE`, khóa gói chưa gửi, xử lý giữ chỗ theo bằng chứng chưa xuất và giữ đồng ý ở trạng thái thu hồi; không ghi `DELIVERED` hay `EXHAUSTED`. Nếu thay vào đó dữ liệu có thể đã rời hệ thống và chỉ mất phản hồi, dùng AC5: giữ trạng thái chưa rõ để đối soát, không hứa rằng thu hồi lấy lại được bản sao đã giao.

Mô hình YAML, trạng thái, mã lỗi và hạn mức trong bài là quy ước nghiệp vụ giả lập, không phải tài nguyên FHIR hợp lệ sẵn. Khi cần liên thông, đối chiếu các khái niệm người nhận, mục đích, thời hạn và dữ liệu với [HL7 FHIR R4 Consent](https://hl7.org/fhir/R4/consent.html), rồi thống nhất ánh xạ cụ thể; không gán nguyên các trạng thái nội bộ vào trường `Consent.status`.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Lưu `consent = true` cho cả hồ sơ | Mất người nhận, mục đích và phạm vi; một lựa chọn hẹp biến thành quyền xem mọi lượt khám | Sai: gửi toàn `NB-DEMO-042`. Đúng: kiểm tra bản `DY-DEMO-090 v1` và chỉ xuất ba trường của `KQ-DEMO-620 v1` |
| Chọn người nhận bằng tên gần giống hoặc đổi hộp thư tùy tiện | Nhầm tổ chức/bộ phận; đúng tên hiển thị vẫn có thể gửi sai đích | Dùng mã bên nhận, bộ phận và điểm nhận đã xác minh; thay đổi chưa rõ phải chờ xác minh, không gửi thử |
| Có đồng ý thì mọi nhân viên đều được tải và gửi | Nhầm lựa chọn của người bệnh với quyền tài khoản; nhân viên tiếp nhận có thể vượt thẩm quyền | Kiểm tra quyền thực hiện độc lập; tài khoản chỉ ghi nhận phải bị chặn tại bước xuất dù bản đồng ý đang `ACTIVE` |
| Chỉ kiểm tra lúc duyệt, cho tác vụ chờ gửi sau hạn/thu hồi | Không đánh giá lại trạng thái đang thay đổi; dữ liệu rời hệ thống khi điều kiện đã mất | Kiểm tra ngay trước xuất, kể cả thử lại; tại `valid_until` không phát hành theo biên kết thúc của bài |
| Chọn tệp đúng nhưng đính kèm trang viện phí hoặc liên kết toàn hồ sơ | Chỉ lọc tên tệp, không kiểm tra nội dung và quyền của tài nguyên liên kết | Dựng gói theo trường, kiểm tra trang phụ và đích liên kết; gói vượt phạm vi bị chặn, không tự thêm quyền viện phí |
| Timeout thì tạo giao dịch mới và hoàn hạn mức | Coi không có phản hồi là chắc chắn chưa giao; gây hai bản gửi cho một lần đồng ý | Giữ giao dịch chưa rõ, đối soát bằng mã chống trùng; chỉ giải phóng giữ chỗ khi có bằng chứng chắc chắn chưa xuất và đúng quy trình |
| Gộp hồ sơ hoặc sửa kết quả rồi ghi đè bản cũ | Mở rộng phạm vi qua ánh xạ hoặc mất dấu bản đã gửi; không giải thích được giao dịch cũ | Giữ định danh gốc, ánh xạ và phiên bản; đánh giá lại yêu cầu chờ, không tự gửi kết quả mới hay nhân bản đồng ý sau gộp |

## Bài thực hành

Dùng đúng `DY-DEMO-090 v1` đã mô tả. Giả định chung: `DVN-DEMO-07` và `END-DEMO-07-A` đã xác minh; nhân viên gửi có quyền phù hợp; `KQ-DEMO-620 v1` còn được phát hành, chưa sử dụng hay giữ chỗ hạn mức, không có chặn khác trừ dữ kiện mới của từng ca. Mọi thời điểm dùng múi giờ `+07:00`. Năm bài và các nhánh bên trong độc lập, luôn khởi tạo lại giả định chung, không cộng dồn lượt dùng của bài hay ca trước.

### Bài 1. Quyết định gửi và lập bản kê tối thiểu

**Đầu vào (ca A):** Yêu cầu lúc 09:00 ngày 12/04/2027, đúng bên nhận, mục đích, hồ sơ quyền lợi và ba trường đã chọn. Kênh xác nhận bên nhận cuối cùng đã nhận sau khi gửi.

**Đầu ra:** Viết quyết định trước phát hành; liệt kê trường được xuất, ít nhất sáu tham chiếu cần giữ nội bộ và mốc kết toán hạn mức. Giải thích vì sao lưu yêu cầu không đồng nghĩa đã gửi thành công.

### Bài 2. Kiểm tra ba trục và từ chối có lý do

**Đầu vào:** Yêu cầu lúc 09:00 ngày 12/04/2027, ban đầu đúng bên nhận, mục đích, hồ sơ quyền lợi và ba trường đã chọn. Mỗi ca chỉ đổi một dữ kiện dưới đây, không kế thừa thay đổi của ca khác:

| Ca | Thay đổi độc lập |
|---|---|
| B | Thêm bảng viện phí của `LK-DEMO-205` vào gói yêu cầu |
| C | Người nhận là `DVN-DEMO-08`, tên hiển thị gần giống `DVN-DEMO-07` |
| D | Mục đích là `CHAM_SOC_KHACH_HANG` |

**Đầu ra:** Lập ba dòng gồm quyết định, mã lý do và bước tiếp theo. Với B, chốt rõ có được tự bỏ bảng viện phí rồi báo hoàn tất toàn bộ yêu cầu không; với C, nêu vì sao tên gần giống không đủ.

### Bài 3. Biên hiệu lực và thu hồi trong hàng đợi

**Đầu vào:** Hai ca độc lập, các điều kiện còn lại đều đạt:

| Ca | Dữ kiện thời gian |
|---|---|
| E | Duyệt lúc 17:59 ngày 15/04/2027, tới 18:00 mới định xuất dữ liệu |
| F | Thu hồi có hiệu lực 09:05 ngày 12/04/2027; gói đã dựng nhưng tác vụ chờ chạy lúc 09:06 cùng ngày, chắc chắn chưa xuất |

**Đầu ra:** Viết một tiêu chí Given–When–Then cho mỗi ca, chỉ ra thời điểm quyết định và trạng thái yêu cầu/gói cần cập nhật. Đừng coi thời điểm duyệt hoặc dựng gói là thời điểm dữ liệu rời hệ thống.

### Bài 4. Phiên bản thay thế và giao dịch chưa rõ kết quả

**Đầu vào:** Hai ca độc lập lúc 09:00 ngày 12/04/2027:

| Ca | Dữ kiện ngoại lệ |
|---|---|
| G | `KQ-DEMO-620 v2` thay thế `v1` trước lúc gửi; yêu cầu vẫn trỏ `v1`; cơ sở chặn phát hành mới bản bị thay thế |
| H | Cổng trả lỗi chờ quá lâu sau khi có thể đã nhận gói; chưa có bằng chứng chắc chắn dữ liệu chưa rời hệ thống |

**Đầu ra:** Cho mỗi ca, ghi hành động bị cấm, trạng thái xử lý và bằng chứng cần giữ. Với H, mô tả điều kiện được thử xuất lại, sử dụng mã chống trùng ra sao và có được giải phóng hạn mức ngay không.

### Bài 5. Kiểm chứng tích hợp mà không mở rộng đồng ý

**Đầu vào:** Ba nhánh độc lập, tất cả đều giữ phạm vi ban đầu của `DY-DEMO-090 v1`:

- **I – gộp hồ sơ:** `NB-DEMO-099` được gộp vào `NB-DEMO-042` sau xác minh; hồ sơ nguồn có thêm `KQ-DEMO-621`. Yêu cầu gửi đề nghị cả kết quả mới này.
- **J – trùng lịch:** `LH-DEMO-118` và `LH-DEMO-119` cùng thuộc `NB-DEMO-042`, trùng khung 08:30 ngày 11/04/2027. Xử lý dời một lịch làm phát sinh `LK-DEMO-206`. Nhân viên đề nghị nhân đôi hạn mức và thêm dữ liệu lượt khám mới.
- **K – hủy dịch vụ đã thu tiền:** Chỉ định khác `CD-DEMO-311` của `LK-DEMO-205` bị hủy trước thực hiện, chưa có kết quả. Phân bổ dự kiến 500.000 đồng gồm người bệnh chịu 200.000 đồng và bên chi trả chịu 300.000 đồng; thực thu người bệnh 200.000 đồng, bên chi trả chưa thanh toán. Quy ước giả lập đã được chủ quy trình xác nhận: hủy toàn bộ nghĩa vụ của dịch vụ này, hoàn đúng khoản đã thu, không có phí hủy. Nhân viên muốn gửi bảng hoàn/hủy cho `DVN-DEMO-07` bằng bản đồng ý đang có.

**Đầu ra:** Lập ba dòng kiểm thử nêu quyết định chia sẻ, dữ liệu cần giữ để đối chiếu và tiêu chí không mở rộng quyền. Ở K, tính số đề xuất hoàn cho người bệnh, số khoản phải thu bên chi trả cần hủy, rồi giải thích vì sao quyền chia sẻ vẫn phải kiểm tra riêng. Chỉ thiết kế xử lý vận hành, không tự thực hiện hoàn tiền hay gửi dữ liệu.

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–5</summary>

1. **Bài 1 – A:** Có thể gửi sau lần kiểm tra ngay trước phát hành. Chỉ xuất `result_id`, `released_at`, `result_content` của `KQ-DEMO-620 v1`. Giữ nội bộ phiên bản `DY-DEMO-090 v1`, `BC-DY-DEMO-090`, `YC-DEMO-700`, tài khoản thực hiện, bên nhận/đích nhận, kết quả/phiên bản, bản kê gói, quyết định kiểm tra và mã giao dịch/chống trùng. Chỉ ghi nhận dùng hết hạn mức ở mốc bên nhận cuối cùng xác nhận theo quy ước kênh; lưu hoặc xếp hàng một yêu cầu chưa chứng minh được lần giao.
2. **Bài 2:** **B** bị từ chối nguyên trạng với `CONSENT_SCOPE_EXCEEDED`; nếu muốn gửi phần hợp lệ, tạo yêu cầu được người phụ trách xác nhận lại. Không âm thầm bỏ một phần rồi báo hoàn tất toàn bộ và không tự mở rộng đồng ý sang viện phí. **C** bị chặn với `CONSENT_RECIPIENT_MISMATCH`; tên gần giống không thay thế định danh và xác minh, cần bản đồng ý phù hợp với người nhận thực tế nếu vẫn muốn gửi. **D** bị chặn với `CONSENT_PURPOSE_MISMATCH`; phải xử lý phạm vi mục đích phù hợp, vì cùng dữ liệu và người nhận không làm hai mục đích trở thành một.
3. **Bài 3:** **E:** Given đã duyệt lúc 17:59 nhưng khoảng hiệu lực kết thúc loại trừ 18:00, When chuẩn bị xuất lúc 18:00, Then chặn và ghi hết hiệu lực. Cập nhật yêu cầu bị chặn, khóa gói chưa gửi, không ghi giao thành công; việc duyệt trước không giữ hiệu lực qua hạn. **F:** Given thu hồi hiệu lực 09:05 và chưa xuất, When tác vụ chạy 09:06, Then chặn bằng `CONSENT_NOT_EFFECTIVE`, hủy/khóa gói chờ, giải phóng giữ chỗ theo bằng chứng chưa xuất và ghi tác động tới yêu cầu. Dựng gói không phải giao dữ liệu nên không được kết toán lượt dùng thành công.
4. **Bài 4:** **G:** Dừng yêu cầu bằng `RESULT_VERSION_NOT_RELEASABLE`, không gửi bản cũ và không tự đổi sang `v2`. Giữ quan hệ `v1` → `v2`, bản đồng ý đích danh `v1` và lịch sử yêu cầu; chuyển luồng điều chỉnh kết quả và xác nhận phạm vi phù hợp trước yêu cầu mới. **H:** Chuyển cần đối soát với `DELIVERY_RECONCILIATION_REQUIRED`, giữ hạn mức đang gắn giao dịch, mã giao dịch/chống trùng, số lần thử và bằng chứng phản hồi. Không tạo yêu cầu mới hay giải phóng ngay vì có thể đã giao. Nếu xác định đã thành công, kết toán một lần; nếu chắc chắn chưa xuất, xử lý giữ chỗ theo quy trình. Trước bất kỳ lần xuất lại nào phải kiểm tra lại quyền, hiệu lực, phạm vi, phiên bản và cơ chế chống trùng của kênh; thu hồi có hiệu lực vẫn chặn xuất mới.
5. **Bài 5:** **I:** Không gửi nguyên yêu cầu có `KQ-DEMO-621`; giữ định danh hồ sơ gốc, ánh xạ sau gộp và danh sách kết quả đã chọn. Ánh xạ phục vụ xác định đúng người, không mở rộng danh sách đã đồng ý. **J:** Xử lý trùng/dời lịch bằng luồng lịch hẹn; không nhân đôi hạn mức, không tự thêm `LK-DEMO-206`. Giữ quan hệ hai lịch và lượt khám thực tế để chứng minh lịch hẹn không phải quyền truy cập dữ liệu tương lai. **K:** Đề xuất hoàn người bệnh **200.000 đồng** đã thu và hủy khoản phải thu bên chi trả **300.000 đồng** chưa thanh toán; không hoàn 500.000 đồng như thể đã thu đủ. Giữ chỉ định hủy, phân bổ dự kiến, thực thu, đề xuất hoàn và điều chỉnh khoản phải thu theo từng bên. Không gửi bảng hoàn/hủy bằng `DY-DEMO-090 v1` vì phạm vi loại trừ viện phí; quy trình tài chính và căn cứ/phạm vi chia sẻ là hai kiểm tra khác nhau. K không làm thay đổi `KQ-DEMO-620` của chỉ định `CD-DEMO-310`.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không nên dùng một trường “đã đồng ý” trên hồ sơ người bệnh để quyết định mọi lần gửi?
2. Thời kỳ dữ liệu và thời hạn hiệu lực của đồng ý khác nhau ở điểm nào?
3. Tại sao có quyền xem nội bộ và có đồng ý chia sẻ vẫn chưa đủ nếu tài khoản không được thực hiện `SEND_COPY`?
4. Bằng chứng ghi nhận đồng ý và bằng chứng bên nhận đã nhận dữ liệu chứng minh hai sự kiện nào?
5. Vì sao kiểm tra tên tệp đúng chưa đủ để kết luận một gói chia sẻ đúng phạm vi?
6. Khi người bệnh thu hồi, vì sao không được hứa rằng mọi bản sao bên nhận đã có sẽ bị xóa?

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. Cờ chung không giữ người nhận, mục đích, dữ liệu, phiên bản và thời hạn. Mỗi yêu cầu cần so khớp các điều kiện cụ thể; một đồng ý hẹp không thể đại diện toàn bộ hồ sơ.
2. Thời kỳ dữ liệu chọn những bản ghi thuộc thời gian nào; thời hạn hiệu lực chọn lúc nào được thực hiện hành động. Kết quả nằm trong thời kỳ được chọn vẫn không được gửi sau hạn của đồng ý.
3. Quyền xem, quyền xuất và lựa chọn chia sẻ là những lớp khác nhau. Phải thỏa đồng thời, nếu không nhân viên chỉ tiếp nhận có thể xuất dữ liệu vượt thẩm quyền được giao.
4. Bằng chứng đồng ý cho biết ai chọn điều gì với nội dung thông báo nào; bằng chứng giao nhận cho biết gói nào thực tế đã được giao tới đâu. Có bằng chứng thứ nhất không chứng minh đã gửi, có bằng chứng thứ hai cũng không chứng minh lần gửi được cho phép.
5. Trang phụ, siêu dữ liệu, tệp đính kèm và liên kết có thể mở ra thông tin ngoài lựa chọn. Cần kiểm tra nội dung gói lẫn phạm vi truy cập của tài nguyên liên kết, không chỉ nhãn tệp.
6. Thu hồi chặn các lần xuất mới theo thời điểm hiệu lực trong phạm vi hệ thống kiểm soát; không đảo ngược dữ liệu đã rời hệ thống. Xử lý bản sao đã nhận hoặc thông báo tiếp phải là luồng riêng có căn cứ, quyền và dấu vết phù hợp.

</details>

## Checklist nghiệm thu

Chứng minh từng mục bằng các ca dữ liệu giả lập; đánh dấu đạt khi quan sát được kết quả và dấu vết tương ứng:

- [ ] Bản nháp hoặc bằng chứng chưa xác minh bị chặn gửi; không có gói rời hệ thống.
- [ ] Đổi riêng người nhận, mục đích hoặc phạm vi đều tạo quyết định đánh giá lại và lý do cụ thể.
- [ ] Tài khoản chỉ có quyền tiếp nhận bị chặn xuất dù đồng ý đang có hiệu lực; quyền tài khoản và đồng ý được kiểm tra độc lập.
- [ ] Gói chỉ có kết quả/phiên bản/trường đã chọn, không kèm trang viện phí, lịch hẹn, đơn thuốc hoặc liên kết mở toàn hồ sơ.
- [ ] Lần kiểm tra ngay trước phát hành chặn được ca đúng biên hết hạn, tác vụ nền và lần gửi lại sau thu hồi.
- [ ] Hai yêu cầu đồng thời không xuất vượt giới hạn một lần; mất phản hồi không giải phóng hạn mức để tạo giao dịch trùng.
- [ ] Thu hồi, hết hạn, thay thế và dùng hết hạn mức đều ngăn phát hành mới không hợp lệ, đồng thời giữ bằng chứng và thời điểm liên quan.
- [ ] Gộp hồ sơ/dời lịch không nới phạm vi; kết quả điều chỉnh giữ bản đã gửi và không bị tự động thay phiên bản trong yêu cầu cũ.
- [ ] Ca hủy dịch vụ phân biệt phần người bệnh đã nộp với phần bên chi trả chưa thanh toán; bảng hoàn/hủy ngoài phạm vi bị chặn gửi.
- [ ] Nhật ký truy được bằng chứng, phiên bản đồng ý, người thực hiện, bên nhận, gói và giao dịch mà không chép nội dung y tế không cần thiết.
- [ ] Nhân viên được phân quyền xem được lý do yêu cầu được phép, bị chặn hay cần đối soát; thông báo cho bên không có quyền không lộ thêm dữ liệu.

## Ghi nhớ

**Đồng ý là một quyết định có điều kiện và có lịch sử.** Hệ thống cần giữ đúng điều kiện đó cho từng lần chia sẻ, chứ không biến nó thành quyền truy cập toàn bộ hồ sơ người bệnh. Tách rõ lựa chọn của người bệnh, quyền của người thực hiện và bằng chứng giao nhận để xử lý ngoại lệ mà không mất dấu vết.

## Tài liệu tham khảo

Các nguồn dưới đây là đặc tả liên thông chính thức, dùng để đối chiếu khái niệm và thiết kế dữ liệu; không thay thế việc xác nhận căn cứ xử lý, thẩm quyền, thời hạn lưu giữ hay yêu cầu pháp lý tại nơi triển khai. Bài chủ động tham chiếu bản **FHIR R4 4.0.1** cố định, không trộn trường dữ liệu giữa các phiên bản. Quy tắc một lần gửi, biên thời gian và trạng thái minh họa là giả định của bài.

1. [HL7 FHIR R4 – Consent](https://hl7.org/fhir/R4/consent.html): Tra người nhận/vai trò, hành động, mục đích, thời hạn, thời kỳ dữ liệu và đối tượng được đề cập trong đồng ý; đối chiếu với mô hình bản ghi nghiệp vụ.
2. [HL7 FHIR R4 – Security](https://hl7.org/fhir/R4/security.html): Tra phân tách xác thực, quyết định quyền truy cập và nhật ký; FHIR không tự là giao thức bảo mật hay tự thay thế hệ thống thực thi quyền.
3. [HL7 FHIR R4 – AuditEvent](https://hl7.org/fhir/R4/auditevent.html): Tra ghi sự kiện truy cập/chia sẻ, người tham gia, thời gian, kết quả và bảo vệ toàn vẹn nhật ký; dùng khi thiết kế bằng chứng từng quyết định và lần giao.
4. [HL7 FHIR R4 – Provenance](https://hl7.org/fhir/R4/provenance.html): Tra tác nhân, hoạt động và tham chiếu phiên bản khi tạo hoặc sửa dữ liệu; dùng để phân biệt dấu vết hình thành/điều chỉnh kết quả với nhật ký sử dụng và chia sẻ.
