# Đối chiếu mã người bệnh, mã chỉ định và mã mẫu khi nhận kết quả LIS

> **Trọng tâm bài học:** Đối chiếu mã hồ sơ, mã chỉ định và mã bản ghi thẻ bằng đúng loại mã, nguồn cấp, quan hệ và phiên bản trước khi xác nhận liên kết. **Nguyên tắc cốt lõi:** Nhận thông điệp không chứng minh đúng liên kết, bản sửa không tạo dịch vụ mới, và mọi xác nhận hay đính chính đều phải giữ nguồn, quyền cùng lịch sử.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt mã thông điệp, mã bản kết quả, phiên bản kết quả và ba loại mã cần đối chiếu.
- Lập bảng ánh xạ định danh có nguồn cấp mã, phạm vi tổ chức, thời điểm hiệu lực và căn cứ phê duyệt.
- Đối chiếu quan hệ người bệnh – chỉ định – bản ghi mã mẫu thay vì chỉ kiểm tra từng mã có tồn tại.
- Thiết kế hàng đợi bất đồng, quyền xử lý, cách đính chính và bằng chứng đóng việc.
- Đếm đúng số lần nhận, số kết quả, số phiên bản và nghĩa vụ phí sau gửi lặp hoặc sửa tham chiếu.

## 1. Phạm vi: đúng bản ghi trước khi xác nhận liên kết

Một bản tin từ LIS có thể đến đúng hệ thống nhưng vẫn tham chiếu sai hồ sơ, sai chỉ định hoặc sai bản ghi mã mẫu. Việc cổng tích hợp nhận được thông điệp chỉ chứng minh một sự kiện tiếp nhận dữ liệu. Nó chưa chứng minh dữ liệu đã được gắn đúng đối tượng và càng không phải bằng chứng người dùng được phép xem đầu ra.

Bài thuộc chương **Luồng xét nghiệm** của BUSINESS_DOMAIN_HEALTHCARE. Kiến thức BA nền tảng đã có trong BUSINESS_ANALYSIS; ở đây tập trung vào vận hành dữ liệu từ hồ sơ, lịch, lượt, chỉ định và bản kết quả đến viện phí/bảo hiểm. Mục tiêu là đặc tả bộ đối chiếu có nguồn, có phiên bản và có người chịu trách nhiệm khi bất đồng, không học lại phương pháp BA tổng quát.

> **Giới hạn bắt buộc:** Mọi mã, người dùng, sự kiện và số tiền dưới đây đều giả lập. “Mã mẫu” chỉ là định danh của **bản ghi thẻ giấy phi sinh học** trong bài tập. Nội dung kết quả được biểu diễn bằng tham chiếu trừu tượng, không mở hoặc diễn giải nội dung chuyên môn. Bài không đề cập tác nhân hay vật liệu thật; không hướng dẫn lấy, xử lý, lưu giữ hoặc vận chuyển mẫu, không có thông số, kỹ thuật xét nghiệm, chẩn đoán hay điều trị. Những xác nhận chuyên môn, nếu có, là đầu vào do nguồn có thẩm quyền cung cấp sẵn.

Các trạng thái viết hoa, điều kiện bắt buộc và thời hạn trong bài là **thiết kế của tình huống mô phỏng**, không phải bộ mã hay quy tắc bắt buộc của FHIR hoặc một cơ sở thực tế.

## 2. Một thông điệp, nhiều đối tượng nghiệp vụ

LIS được hiểu ở đây là hệ thống nguồn phát bản tin kết quả. Hệ thống tiếp nhận có thể quản lý hồ sơ, lượt và viện phí bằng những mã khác với LIS. BA phải xác định mỗi mã trả lời câu hỏi nào trước khi mô tả nút “nhận kết quả”.

| Đối tượng | Ý nghĩa trong bài | Ví dụ giả lập | Không được suy ra |
|---|---|---|---|
| Chủ thể quy ước | Người hư cấu được các hồ sơ đại diện | `SUB-10` | Hai mã giống chữ là cùng người |
| Hồ sơ tại một hệ thống | Bản ghi hành chính do một nơi quản lý | `HIS-A:NB-010` | Mã LIS luôn có cùng giá trị |
| Lịch hẹn | Cam kết bố trí thời gian | `HIS-A:LH-010` | Đã có lượt thực tế hoặc kết quả |
| Lượt | Ngữ cảnh tiếp nhận, phục vụ | `HIS-A:LK-010` | Mọi bản tin của NB-010 đều thuộc lượt này |
| Chỉ định/yêu cầu | Một yêu cầu được nguồn có quyền xác nhận | `HIS-A:CD-101` | Bản kết quả nào cùng người cũng đáp ứng yêu cầu |
| Bản ghi mã mẫu | Thẻ phi sinh học và các quan hệ hành chính được cung cấp sẵn | `LIS-X:SP-0101` | Có mã là đã đúng chỉ định hoặc đã có sự kiện thực tế |
| Bản kết quả | Danh tính của một đầu ra từ nguồn | `LIS-X:REP-101` | Một lần gửi là một kết quả mới |
| Phiên bản kết quả | Một trạng thái dữ liệu của danh tính đầu ra | `REP-101/v1` | Phiên bản mới là một lần dịch vụ mới |
| Thông điệp | Một đơn vị trao đổi dữ liệu | `LIS-X:MSG-101-A` | Mã thông điệp có thể dùng thay mã kết quả |
| Quyết định liên kết | Căn cứ gắn một phiên bản vào bộ tham chiếu đã xác minh | `LINK-101/v1` | Có quyền nhận bản tin là có quyền phê duyệt liên kết |
| Công việc bất đồng | Phần cần xác minh có chủ và hạn theo dõi | `DQ-102` | Đã đưa vào hàng đợi nghĩa là đã xử lý xong |
| Dòng viện phí | Nghĩa vụ và chứng từ theo phạm vi tài chính | `PG-101` | Mỗi phiên bản hoặc bản in làm tăng phí |

Một đầu ra có thể tham chiếu nhiều yêu cầu hoặc nhiều bản ghi theo hợp đồng tích hợp được phê duyệt. Bài không áp quy tắc một-một cho mọi nơi. Nếu hợp đồng cho nhiều tham chiếu, hệ thống phải đối chiếu **tập liên kết và phạm vi từng phần**, không chọn phần tử đầu tiên để thay cho cả tập.

FHIR R4 mô tả bản báo cáo riêng với các tham chiếu tới chủ thể và yêu cầu. Đây là cơ sở tham khảo để tách danh tính đầu ra khỏi yêu cầu, không phải quy định cho toàn bộ cổng kiểm tra mô phỏng trong bài. [HL7 FHIR R4: DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html).

## 3. Hợp đồng định danh trước bảng ánh xạ

### 3.1. Một giá trị mã chưa đủ xác định đối tượng

Chuỗi `101` có thể là mã hồ sơ ở cơ sở A, mã chỉ định ở cơ sở B và mã bản tin trong LIS-X. Bộ định danh dùng để đối chiếu cần chỉ rõ:

- Loại đối tượng: hồ sơ, chỉ định, mã mẫu hay bản kết quả.
- Nguồn cấp hoặc không gian định danh.
- Giá trị gốc, giữ nguyên cách biểu diễn đã nhận.
- Tổ chức, hệ thống và phạm vi mà mã có ý nghĩa.
- Phiên bản hoặc khoảng hiệu lực của ánh xạ, khi quyết định phụ thuộc vào chúng.

Không tự bỏ số 0 đầu, đổi hoa/thường, cắt tiền tố hoặc đổi kiểu dữ liệu chỉ để hai mã trông giống nhau. Nếu có quy tắc chuẩn hóa được chủ dữ liệu xác nhận, lưu cả giá trị nguồn lẫn giá trị dùng tra cứu, phiên bản quy tắc và kết quả áp dụng. Chuẩn hóa cú pháp không chứng minh hai hồ sơ là cùng chủ thể.

### 3.2. Bảng ánh xạ là một đối tượng có vòng đời

| Thành phần | Ví dụ của ca | Câu hỏi cần trả lời |
|---|---|---|
| Mã nguồn | `LIS-X:PX-701` | Đây là mã hồ sơ của LIS-X, không phải mã tại HIS-A? |
| Mã đích | `HIS-A:NB-010` | Hồ sơ đích đang được cơ sở nào quản lý? |
| Loại ánh xạ | Hồ sơ đại diện cùng chủ thể trong phạm vi đã xác minh | Có phải chỉ là một đề xuất chưa duyệt? |
| Mã/phiên bản ánh xạ | `MAP-P701/v3` | Kết luận đối chiếu đã dùng bản nào? |
| Hiệu lực | Từ mốc T0; chưa bị thay thế tại mốc đối chiếu | Bản tin cũ có cần được đánh giá theo mốc khác không? |
| Căn cứ | `QD-MAP-701/v1` | Ai xác minh và cho phép ánh xạ? |
| Người phê duyệt | Vai trò quản trị định danh theo ca | Người lập đề nghị có được tự phê duyệt không? |
| Lịch sử | Bản trước, lý do thay, sự kiện phê duyệt | Có tái dựng được kết luận từng dùng không? |

Trong ca này, chỉ ánh xạ đã có hiệu lực mới được dùng để xác nhận liên kết chính thức. Đề xuất chưa duyệt vẫn có thể xuất hiện trong màn hình xác minh theo quyền nhưng phải có nhãn rõ, không âm thầm trở thành ánh xạ vận hành.

Một bảng ánh xạ không được vừa trỏ một mã nguồn tới hai hồ sơ đích hiệu lực cho cùng phạm vi mà không mở bất đồng. Nếu một mô hình thực tế cho phép nhiều quan hệ, cần biểu diễn loại quan hệ đó riêng; không dùng nó như kết luận “cùng người” mặc định.

### 3.3. Không nhầm ánh xạ mã với gộp hồ sơ

Ánh xạ giữa mã HIS-A và LIS-X không tự hợp nhất hai hồ sơ đang nghi trùng trong HIS-A. Khi phát hiện `NB-010` và `NB-010B` có dữ kiện giống nhau:

1. Tạo việc xác minh định danh, lưu nguồn phát hiện và phạm vi ảnh hưởng.
2. Giữ nguyên các mã nguồn của bản tin, chỉ định, lượt và chứng từ.
3. Chỉ dùng quan hệ hồ sơ chuẩn khi có quyết định đúng thẩm quyền và hiệu lực rõ.
4. Đối soát lại các liên kết bị ảnh hưởng, có phiên bản kết luận mới.
5. Xác minh quyền truy cập và tác động tài chính theo các quy trình riêng.

Họ tên giống nhau, cùng ngày hoặc cùng lịch hẹn chỉ là dữ kiện hỗ trợ một hồ sơ xác minh, không đủ cho phần mềm tự gộp. FHIR R4 Patient cho thấy hồ sơ hành chính có thể được duy trì ở nhiều tổ chức; bài chỉ dùng điểm này để nhắc phải tôn trọng phạm vi định danh. [HL7 FHIR R4: Patient](https://hl7.org/fhir/R4/patient.html).

## 4. Bộ dữ liệu tiếp nhận tối thiểu của ca học tập

Hợp đồng tích hợp phải nói rõ trường bắt buộc cho từng loại thông điệp, dữ liệu được phép lưu và cách phản hồi khi thiếu trường. Không suy ra nghĩa vụ của cơ sở chỉ từ ví dụ JSON.

| Nhóm dữ liệu | Trường nghiệp vụ cần làm rõ | Mục đích |
|---|---|---|
| Nguồn gửi | Hệ thống, tổ chức, danh tính kênh đã được chấp nhận | Xác định bản tin được tiếp nhận từ đâu |
| Dấu vết truyền | Mã thông điệp, mã tương quan, lần nhận và thời điểm nhận | Phát hiện truyền lại và truy vết |
| Danh tính đầu ra | Nguồn cấp mã kết quả, mã, phiên bản, trạng thái do nguồn cung cấp | Nhận diện cùng đầu ra qua nhiều lần gửi |
| Bộ tham chiếu | Hồ sơ, lượt, chỉ định, bản ghi mã mẫu theo hợp đồng | Kiểm tra các quan hệ, không chỉ sự tồn tại |
| Hiệu lực và nguồn | Thời điểm sự kiện nguồn, thời điểm ghi nhận, bản ánh xạ | Tái dựng kết luận theo mốc |
| Quan hệ thay thế | Phiên bản được thay, căn cứ sửa từ nguồn | Không coi bản sửa là kết quả không liên quan |
| Nội dung trừu tượng | Tham chiếu tới phần dữ liệu bị giới hạn quyền | Không phát tán nội dung trong log hay hàng đợi |
| Kết luận tiếp nhận | Mã kết luận, lý do, phiên bản bộ quy tắc, chủ việc | Giải thích vì sao được liên kết hoặc còn chờ |

Ví dụ dưới đây là **phong bì dữ liệu tự thiết kế cho lớp học**, không phải tài nguyên JSON FHIR hoặc định dạng thông điệp LIS chuẩn. `contentRef` chỉ trỏ tới một ký hiệu trừu tượng trong bộ dữ liệu giả lập; không có nội dung chuyên môn để diễn giải.

```json
{
  "sourceSystem": "LIS-X",
  "sourceOrganization": "ORG-X",
  "messageId": "MSG-102-A",
  "reportKey": "LIS-X:REP-102",
  "reportVersion": "v1",
  "patientRef": "LIS-X:PX-701",
  "encounterRef": "HIS-A:LK-010",
  "orderRef": "LIS-X:LX-802",
  "sampleRecordRef": "LIS-X:SP-0101",
  "sourceEventAt": "D 09:02 UTC+07:00",
  "receivedAt": "D 09:03 UTC+07:00",
  "contentRef": "OPAQUE-REP102-V1"
}
```

Chữ D là ngày giả lập, không phải thời gian máy hợp lệ để dùng nguyên dạng trong triển khai. Trong ca này, phong bì có đủ trường nhưng `sampleRecordRef` sai quan hệ với chỉ định. “Đủ trường” và “đúng liên kết” phải cho ra hai kết luận khác nhau.

## 5. Đối chiếu ba mã bằng cả quan hệ lẫn nguồn

### 5.1. Lớp thứ nhất: xác định đúng loại và không gian mã

Kiểm tra hồ sơ được tra theo không gian hồ sơ, chỉ định theo không gian chỉ định và mã mẫu theo không gian bản ghi tương ứng. Mã đúng định dạng nhưng không tìm thấy phải tạo kết luận thiếu tham chiếu; không tự tạo hồ sơ hoặc chỉ định mới để hợp thức hóa bản tin.

Nếu một chỉ định được cấp ở HIS-A nhưng LIS-X chỉ gửi mã nội bộ của mình, cần tra ánh xạ chỉ định đã được xác nhận. Không dùng ánh xạ hồ sơ thay cho ánh xạ chỉ định, dù hai giá trị tình cờ giống nhau.

### 5.2. Lớp thứ hai: cùng chủ thể và đúng lượt

Sau ánh xạ, cần đối chiếu:

- Chủ thể hiện hành của hồ sơ nguồn và hồ sơ đích theo căn cứ được chấp nhận.
- Hồ sơ của chỉ định so với hồ sơ được bản tin tham chiếu.
- Lượt của chỉ định so với lượt được bản tin khai báo, nếu hợp đồng yêu cầu.
- Phạm vi cơ sở và tổ chức có cho phép bộ liên kết đó không.

Cùng người không đồng nghĩa cùng lượt. Một người có thể có hai lượt lịch sử; phần mềm không được lấy lượt mở gần nhất hoặc lịch hẹn gần giờ nhận bản tin nhất để tự gắn kết quả.

### 5.3. Lớp thứ ba: bản ghi mã mẫu có đúng quan hệ với yêu cầu?

Một mã mẫu tồn tại và cùng hồ sơ vẫn có thể không thuộc yêu cầu đang được kết quả tham chiếu. Cần đọc bản quan hệ đã có hiệu lực, gồm chỉ định, mã mẫu, phạm vi được xác nhận và phiên bản.

Trong ca học tập:

| Chỉ định đã ánh xạ | Hồ sơ/lượt | Bản ghi được liên kết đúng | Căn cứ |
|---|---|---|---|
| `HIS-A:CD-101` | `NB-010` / `LK-010` | `LIS-X:SP-0101` | `REL-101/v2` |
| `HIS-A:CD-102` | `NB-010` / `LK-010` | `LIS-X:SP-0102` | `REL-102/v1` |

Bản tin cho `CD-102` nhưng nêu `SP-0101` chưa được chấp nhận chỉ vì cùng `NB-010`. Việc đó phải mở bất đồng liên kết, giữ nguyên bản tin nguồn và chờ đúng nơi xác minh. Bài không đánh giá quan hệ nào phù hợp về chuyên môn; các quan hệ trên là dữ kiện đã được cung cấp sẵn.

### 5.4. Lớp thứ tư: phiên bản và tình trạng hiệu lực

Ngay cả bộ tham chiếu đúng cũng có thể dựa trên quyết định đã bị thay. Tại điểm chấp nhận liên kết, cần kiểm lại các phiên bản quan trọng của ca: ánh xạ hồ sơ, ánh xạ chỉ định, quan hệ chỉ định–mã mẫu và quyền người xác nhận.

Không gọi một bản tin là sai chỉ vì nó được tạo trước khi bản quan hệ mới xuất hiện. Trước hết phân biệt: dữ kiện sai tại nguồn; bản tin đúng theo bản nguồn cũ nhưng đã bị thay; hoặc trung tâm chưa nhận được bản mới. Kết luận phải lưu mốc nghiệp vụ và thời điểm hệ thống biết dữ kiện, không viết lại lịch sử.

## 6. Bốn chiều trạng thái phải được giữ riêng

| Chiều | Trạng thái minh họa | Điều kiện chuyển trong ca |
|---|---|---|
| Tiếp nhận thông điệp | `RECEIVED`, `FORMAT_REVIEW`, `SOURCE_REJECTED` | Chỉ nói về kênh, cấu trúc và nguồn được tiếp nhận |
| Đối chiếu liên kết | `PENDING_MATCH`, `MISMATCH`, `MATCH_APPROVED`, `SUPERSEDED` | Dựa trên bộ mã, quan hệ, phiên bản và thẩm quyền |
| Khả dụng theo quyền | `NOT_AVAILABLE`, `AVAILABLE_TO_AUTHORIZED_ROLE`, `ACCESS_REVOKED` | Cần cả kết luận liên kết và chính sách truy cập có hiệu lực |
| Theo dõi công việc | `OPEN`, `ASSIGNED`, `WAITING_SOURCE`, `VERIFIED_CLOSED` | Có chủ việc, bằng chứng xử lý và kiểm tra lại |

Trạng thái bản kết quả do LIS-X cung cấp là một dữ kiện nguồn khác. Hệ thống tiếp nhận không tự đổi một bản thành “đã phát hành hợp lệ” chỉ vì nó đã qua cổng cú pháp. Tương tự, trạng thái viện phí được quản lý ở sổ riêng.

Một phản hồi nhận bản tin cần nêu rõ nó xác nhận cấp nào. Ví dụ:

- “Đã nhận `MSG-102-A`; liên kết chưa được xác minh; việc `DQ-102` đang mở.”
- “Liên kết `REP-102/v2` đã được xác nhận theo `LINK-102/v1`; quyền sử dụng còn được kiểm theo vai trò.”

Không dùng cùng nhãn “thành công” cho cả hai. Đã cấp khả dụng cho vai trò đúng quyền cũng chưa chứng minh một người đã đọc hoặc xác nhận nhận thông báo. Nếu có nghĩa vụ thông báo, nó phải có chủ việc và bằng chứng riêng.

## 7. Luồng từ tiếp nhận đến xác nhận lại

```mermaid
flowchart TD
    A["Nhận phong bì từ nguồn được phép"] --> B["Lưu bản nguồn và lần nhận theo quyền"]
    B --> C{"Đã thấy cùng thông điệp và nội dung?"}
    C -- Có --> D["Liên kết lần nhận lại với xử lý cũ"]
    C -- Không --> E["Nhận diện mã kết quả và phiên bản"]
    E --> F{"Cùng phiên bản nhưng nội dung mâu thuẫn?"}
    F -- Có --> G["Mở bất đồng có chủ việc"]
    F -- Không --> H["Tra ánh xạ và quan hệ có hiệu lực"]
    H --> I{"Đủ căn cứ đúng bộ tham chiếu?"}
    I -- Chưa --> G
    I -- Đủ --> J["Kiểm lại quyền và phiên bản tại điểm xác nhận"]
    J --> K{"Đủ điều kiện ghi liên kết?"}
    K -- Không --> G
    K -- Có --> L["Ghi kết luận có nguồn và lịch sử"]
    L --> M["Áp quyền sử dụng và theo dõi thông báo riêng"]
    G --> N["Đúng đầu mối xác minh hoặc nguồn gửi bản sửa"]
    N --> H
    D --> O["Giữ lịch sử và không nhân đối tượng hoặc phí"]
    M --> O
```

Sơ đồ chỉ mô tả quản trị dữ liệu. Không có bước thực hiện nghiệp vụ chuyên môn trong luồng này. Khi thiếu căn cứ, hệ thống giữ việc đối chiếu mở, không suy ra quyết định dừng chăm sóc thực tế.

### Các điểm kiểm soát BA cần chốt

1. **Bản nguồn:** người xử lý phải biết dữ liệu đã nhận ban đầu, tránh chỉ nhìn bản liên kết đã sửa.
2. **Điểm cam kết:** cùng lúc ghi kết luận, phải bảo đảm quyền và các phiên bản tham chiếu còn phù hợp; nếu thay đổi thì đánh giá lại thay vì ghi đè.
3. **Điểm khả dụng:** chỉ những vai trò còn được cấp quyền mới nhìn thấy phần cần thiết của kết quả đã liên kết.
4. **Điểm đóng việc:** không đóng chỉ vì đã gửi đề nghị sửa; cần bản sửa, căn cứ, kết luận chạy lại và việc theo dõi còn mở được phân công rõ.

Nếu nguồn tham chiếu chưa đồng bộ tới, có thể giữ trạng thái chờ nguồn theo hợp đồng và giao người theo dõi. Không thử ghép vào một đối tượng gần giống để làm hết hàng đợi.

## 8. Hàng đợi bất đồng cần có chủ và ranh giới quyền

| Loại bất đồng | Điều đang biết | Chủ việc chính của ca | Đầu ra cần thu thập |
|---|---|---|---|
| Không tìm thấy mã hồ sơ nguồn | Bản tin đã có, ánh xạ chưa có | Quản trị định danh | Kết luận/ánh xạ có căn cứ hoặc từ chối có lý do |
| Hồ sơ của chỉ định khác chủ thể khai báo | Hai nguồn đang bất đồng | Quản trị định danh cùng chủ chỉ định | Xác minh nguồn sai và đường sửa đúng quyền |
| Chỉ định và mã mẫu không có quan hệ hợp lệ | Các mã có thể đều tồn tại | Chủ dữ liệu liên kết và đầu mối LIS | Bản quan hệ đúng hoặc bản tin nguồn đính chính |
| Cùng mã kết quả/phiên bản, hai nội dung khác | Không thể coi là gửi lại bình thường | Đầu mối LIS, nội bộ theo dõi | Phiên bản nguồn được xác nhận và căn cứ xử lý |
| Quyền xác nhận hết hiệu lực | Bộ mã có thể đã đúng | Quản lý quyền/chủ quy trình | Người có quyền nhận lại việc, không mượn tài khoản |
| Bản sửa đã nhận nhưng người sử dụng chưa xác nhận | Liên kết có thể đã hoàn tất | Chủ việc thông báo | Bằng chứng nhận đúng phiên bản/phạm vi hoặc ngoại lệ quyền |

Một dòng hàng đợi tối thiểu nên có: mã vụ việc, loại bất đồng, phạm vi ảnh hưởng, mã thông điệp/kết quả/phiên bản, dấu thời gian, chủ theo dõi, người đang được đề nghị phối hợp, bước tiếp theo, hạn rà soát giả lập và căn cứ đóng.

Hạn rà soát là mục tiêu hành chính của ca, không phải thời hạn chuyên môn hoặc pháp lý. Hết hạn chỉ làm phát sinh nhắc việc hoặc chuyển đầu mối theo chính sách đã chốt, không biến dữ liệu chưa được xác minh thành đúng.

Không đưa toàn bộ nội dung kết quả vào tiêu đề hàng đợi hoặc tin nhắn cảnh báo. Màn hình của người xử lý định danh chỉ cần thấy tham chiếu, phiên bản và dữ kiện hành chính được phép; quyền sửa liên kết không tự cấp quyền đọc mọi nội dung.

## 9. Sản phẩm mẫu: ba chỉ định, hai kết quả và một bản sửa tham chiếu

### 9.1. Dữ kiện đóng của ca

Tất cả thời điểm dùng ngày giả lập D, UTC+07:00. Mốc chốt đối chiếu là 09:30. Không có tiền, dịch vụ hoặc nguồn dữ liệu ngoài những điều nêu trong ca.

- Hồ sơ chuẩn là `HIS-A:NB-010`, lượt `HIS-A:LK-010`; lịch tiếp nhận đã có nhưng không được dùng làm khóa ghép kết quả.
- `MAP-P701/v3` đã được duyệt, ánh xạ `LIS-X:PX-701` về `HIS-A:NB-010` và có hiệu lực suốt ca.
- `LIS-X:LX-801` ánh xạ về `HIS-A:CD-101`; `LIS-X:LX-802` ánh xạ về `HIS-A:CD-102`. Cả hai quan hệ đã được duyệt, không thay đổi trong ca.
- `CD-101` liên kết `SP-0101` theo `REL-101/v2`; `CD-102` liên kết `SP-0102` theo `REL-102/v1`.
- `CD-103` là một bản nhập lặp nghiệp vụ đã được người có thẩm quyền xác minh, không có lần thực hiện, không có bản kết quả. Quyết định hủy và tài chính được nêu riêng bên dưới; không suy từ việc cùng mã dịch vụ mà tự kết luận trùng.
- Nguồn có thẩm quyền đã xác nhận các sự kiện làm căn cứ cho hai dịch vụ A/B của `CD-101/102`. Bài không diễn giải sự kiện hoặc nội dung đầu ra.
- `REP-102/v1` khai báo sai tham chiếu hành chính. Đầu mối LIS được quyền phát hành bản đính chính dữ liệu nguồn `REP-102/v2`, thay v1 theo `QD-SRC-102/v1`; không phát sinh hoạt động dịch vụ mới.
- Vai trò nội bộ `DATA-01` được xác nhận liên kết trong phạm vi ca nhưng không được sửa bản nguồn LIS, duyệt hoàn hoặc tự gộp hồ sơ.

### 9.2. Nhật ký tiếp nhận và xử lý

| Mốc | Sự kiện | Kết luận được ghi | Điều không được làm |
|---|---|---|---|
| 09:00 | Nhận `MSG-101-A`, `REP-101/v1`, PX-701/LX-801/SP-0101 | Bộ mã và quan hệ đúng; DATA-01 xác nhận `LINK-101/v1` theo phiên bản đã nêu | Dùng nhận bản tin để kết luận đã thu đủ tiền |
| 09:01 | Nhận lại chính `MSG-101-A`, cùng nội dung | Thêm lần nhận vào lịch sử của xử lý cũ | Tạo `REP-101/v2`, kết quả thứ hai hoặc khoản phí mới |
| 09:03 | Nhận `MSG-102-A`, `REP-102/v1`, PX-701/LX-802/SP-0101 | Mở `DQ-102`, lý do chỉ định–mã mẫu không khớp; DATA-01 theo dõi, đầu mối LIS xác minh | Sửa SP-0101 thành SP-0102 ngay trong bản tin để cho qua |
| 09:05 | Nhận `MSG-101-B`, mã truyền mới nhưng vẫn REP-101/v1 và cùng dữ liệu | Lưu thông điệp mới tham chiếu cùng phiên bản kết quả đã biết | Đếm thêm một bản kết quả vì mã thông điệp khác |
| 09:15 | Nhận `MSG-102-B`, REP-102/v2, PX-701/LX-802/SP-0102, thay v1 | Lưu bản nguồn mới, tham chiếu QD-SRC-102/v1 và quan hệ thay thế | Xóa v1 hoặc coi v2 là đã khả dụng ngay khi vừa nhận |
| 09:18 | DATA-01 kiểm lại quyền, phiên bản và bộ mã | Ghi `LINK-102/v1` cho REP-102/v2; v1 còn lịch sử nhưng không là bản hiện hành được sử dụng | Suy ra mọi người từng thấy v1 đều đã nhận biết v2 |
| 09:20 | Vai trò được phép xác nhận nhận thông báo v2 | Đóng phần theo dõi thông báo thuộc ca; giữ bằng chứng đúng người, đúng v2 | Gán bằng chứng này cho một vai trò khác chưa xác nhận |
| 09:22 | Quyết định hủy CD-103 đã hợp lệ; viện phí ghi giảm đúng phần | Giảm phí theo ca tài chính, không thay bộ đếm kết quả | Xóa CD-103, phiếu thu hoặc tự hoàn toàn bộ phí nguồn |
| 09:25 | Nguồn chi xác nhận giao dịch hoàn NB 50.000 thành công | Đối soát giao dịch theo người nhận và khoản thu gốc | Dùng riêng quyết định duyệt hoàn để ghi tiền đã ra sớm hơn |
| 09:30 | Chốt đợt `DS-L10/v1` | Hai danh tính kết quả, ba phiên bản nguồn, hai bản hiện hành được liên kết; tài chính còn phải thu BH | Ghi mọi nghĩa vụ đã tất toán vì DQ-102 đã đóng |

Trong ca, kết luận `DQ-102` được đóng ở phần liên kết sau khi bản sửa đã được kiểm lại. Nếu nghĩa vụ thông báo chưa có bằng chứng lúc 09:20 thì phần theo dõi ấy vẫn mở. Cơ sở có thể tách hai công việc hoặc giữ một hồ sơ với hai tiêu chí đóng; cần ghi rõ thay vì một nút đóng che cả hai.

### 9.3. Bảng đối chiếu cuối ca

| Danh tính/phiên bản | Tham chiếu nguồn được giữ | Kết luận tại 09:30 | Bằng chứng |
|---|---|---|---|
| REP-101/v1 | PX-701 / LX-801 / SP-0101 | Hiện hành, liên kết CD-101/LK-010/NB-010 | MAP-P701/v3, REL-101/v2, LINK-101/v1 |
| REP-102/v1 | PX-701 / LX-802 / SP-0101 | Bản lịch sử có bất đồng, đã được nguồn đính chính | DQ-102, quan hệ thay thế từ v2, nguyên bản v1 |
| REP-102/v2 | PX-701 / LX-802 / SP-0102 | Hiện hành, liên kết CD-102/LK-010/NB-010 | QD-SRC-102/v1, REL-102/v1, LINK-102/v1 |
| CD-103 | Bản nhập lặp đã có quyết định xử lý | Còn lịch sử yêu cầu; không có kết quả trong ca | Quyết định hủy riêng và chứng từ viện phí |

Đối chiếu số đếm:

- **5 lần nhận dữ liệu:** bốn mã thông điệp khác nhau, trong đó MSG-101-A có hai lần nhận.
- **4 thông điệp nguồn phân biệt:** MSG-101-A, MSG-102-A, MSG-101-B, MSG-102-B.
- **2 danh tính kết quả:** REP-101 và REP-102.
- **3 phiên bản kết quả được giữ:** REP-101/v1, REP-102/v1, REP-102/v2.
- **2 phiên bản hiện hành đã được liên kết:** REP-101/v1 và REP-102/v2.
- **3 chỉ định lịch sử**, trong đó CD-103 đã hủy theo căn cứ; số chỉ định không được suy từ số thông điệp.

Sổ lịch sử nhận thông điệp, sổ phiên bản kết quả và bảng liên kết hiện hành có hạt dữ liệu khác nhau. Ghép chúng rồi cộng trực tiếp phí sẽ có nguy cơ nhân tiền. Báo cáo cần tổng hợp mỗi sổ về đúng khóa trước khi nối và phải kiểm tra tổng kiểm soát.

### 9.4. Bộ đầu ra bàn giao của DS-L10/v1

Bảng cuối ca ở mục 9.3, sổ nhận ở mục 9.2 và sổ tiền ở mục 10 được bàn giao cùng bản kiểm soát dưới đây. Đây là sản phẩm kiểm thử trên dữ liệu mô phỏng, không phải thao tác với LIS hoặc hồ sơ thật. Người nhận từng phần chỉ được xem các trường thuộc nhiệm vụ đã được cấp.

| Thành phần đầu ra | Kết luận tại 09:30 | Nguồn và phần việc tiếp theo |
|---|---|---|
| Sổ tiếp nhận | 5 lần nhận, 4 mã thông điệp; MSG-101-A có hai lần nhận | Giữ từng thời điểm và liên kết lần nhận về thông điệp nguồn; không gộp mất dấu vết truyền |
| Sổ phiên bản | REP-101/v1, REP-102/v1 và REP-102/v2; hai danh tính | Giữ nguyên v1 sai tham chiếu như lịch sử; QD-SRC-102/v1 giải thích v2 |
| Liên kết hiện hành | REP-101/v1 → CD-101/SP-0101; REP-102/v2 → CD-102/SP-0102; cùng NB-010/LK-010 | LINK-101/v1 và LINK-102/v1, ánh xạ/quan hệ nêu trong ca, quyền DATA-01 tại điểm xác nhận |
| Bất đồng và thông báo | DQ-102 đã được kiểm lại; phần thông báo của ca có bằng chứng đúng vai trò, đúng v2 lúc 09:20 | Không suy ra các vai trò khác đã xem; nếu thiếu xác nhận này thì giữ phần theo dõi tương ứng mở |
| Lịch sử chỉ định | CD-103 vẫn có dấu vết nhập lặp và quyết định hủy; không có kết quả | QD-HUY-103/v1 và căn cứ tài chính riêng, không xóa chỉ định để giảm bộ đếm |
| Tài chính sau xác nhận 09:25 | Phí ròng 500.000, NB 200.000, BH 300.000; đã chi hoàn cho NB 50.000, thu ròng 200.000, phải thu BH 300.000 | THU-L10, DC-103, QD-HOAN-103 và HOAN-L10 thành công; viện phí tiếp tục theo dõi công nợ BH |

Bốn lựa chọn thiết kế giúp bộ đầu ra dùng được:

1. **Tách hạt dữ liệu của ba sổ:** sổ truyền có 5 dòng nhận, sổ thông điệp có 4 mã, sổ phiên bản có 3 bản. Tổng hợp độc lập trước khi nối bảo vệ phí 500.000 khỏi bị nhân theo lịch sử truyền; loại dòng trùng bằng số tiền không thay được kiểm soát khóa.
2. **Xác nhận quan hệ thay vì chỉ tồn tại mã:** SP-0101 và SP-0102 đều cùng NB-010, nhưng chỉ REL-102/v1 cho biết tham chiếu phù hợp của CD-102. Vì vậy DQ-102 không được đóng chỉ bằng kiểm tra đủ ba chuỗi mã.
3. **Bản sửa có nguồn, kết luận có quyền:** LIS tạo REP-102/v2 theo quyết định nguồn; DATA-01 chỉ xác nhận liên kết sau kiểm lại. Việc tách vai trò này giữ được chỗ sai ban đầu và không biến quyền tiếp nhận thành quyền sửa dữ liệu nguồn.
4. **Đóng đúng phạm vi bằng đúng bằng chứng:** liên kết, thông báo và tiền có mốc riêng. Xác nhận v2 lúc 09:18 chưa thay chứng cứ nhận lúc 09:20; chứng từ hoàn lúc 09:25 chưa xóa khoản BH 300.000 còn phải thu.

| Mã | Given — Dữ kiện | When — Thao tác mô phỏng | Then — Đầu ra nghiệm thu |
|---|---|---|---|
| SP-01 | MSG-101-A đã có cùng dữ liệu, cùng REP-101/v1 | Nhận lại lúc 09:01 | Thêm một lần nhận, vẫn một mã thông điệp và một phiên bản; không thêm phí |
| SP-02 | MSG-102-A có đủ mã nhưng SP-0101 không thuộc quan hệ CD-102 | Chạy đối chiếu | Giữ v1 và DQ-102 có chủ/bước xác minh; chưa có liên kết chính thức cho v1, không tự sửa payload |
| SP-03 | REP-102/v2 có quyết định nguồn và đúng quan hệ; quyền DATA-01 còn hiệu lực | Kiểm lại và cam kết lúc 09:18 | Ghi LINK-102/v1 cho v2, giữ v1 lịch sử, chưa coi thông báo đã nhận trước 09:20 |
| SP-04 | Đã giảm CD-103 và duyệt hoàn nhưng chưa có xác nhận chi | Chốt ảnh chụp 09:22 | Phí 500.000 = tiền giữ 250.000 + phải thu BH 300.000 − phải hoàn NB 50.000; chưa ghi thực hoàn |
| SP-05 | Có chứng cứ hoàn thành công HOAN-L10 lúc 09:25 | Chốt DS-L10/v1 lúc 09:30 | Thu ròng NB 200.000, BH còn nợ 300.000, giữ đủ 5/4/2/3/2; không báo tài khoản đã tất toán |

**Nhánh biên độc lập:** nếu ngay trước 09:18, REL-102/v1 bị thay bằng một bản quan hệ có hiệu lực khác, không dùng màn hình cũ để hoàn tất LINK-102/v1. Giữ bản nguồn REP-102/v2 và phiên bản người dùng đã thấy, chuyển DQ-102 về chờ đánh giá lại với chủ DATA-01 hoặc người thay được phân quyền, rồi chỉ kết luận sau khi nguồn quan hệ và quyền được kiểm lại. Số lần nhận không tăng nếu không có thông điệp mới; chưa có quyết định tài chính thì không tự sửa sổ tiền. Nếu chỉ thiếu chứng cứ nhận thông báo 09:20, phần liên kết có thể đã đạt nhưng phần theo dõi thông báo vẫn mở.

## 10. Đối soát viện phí: bản sửa không phải dịch vụ mới

Tài chính trong ca chỉ nhằm kiểm chứng ranh giới dữ liệu. Các giá và bên chịu là giả định đã được xác nhận cho lớp học, không phải biểu phí hay chính sách bảo hiểm thực tế.

### 10.1. Phí trước quyết định hủy CD-103

| Chỉ định/dịch vụ trừu tượng | Phí gốc | NB chịu | BH giả lập chịu | NB đã nộp và phân bổ | BH thực trả |
|---|---:|---:|---:|---:|---:|
| CD-101 / A | 300.000 | 120.000 | 180.000 | 120.000 | 0 |
| CD-102 / B | 200.000 | 80.000 | 120.000 | 80.000 | 0 |
| CD-103 / C nhập lặp đã xác minh | 100.000 | 50.000 | 50.000 | 50.000 | 0 |
| **Tổng** | **600.000** | **250.000** | **350.000** | **250.000** | **0** |

Tiền NB 250.000 đã được xác nhận bởi chứng từ nguồn `THU-L10`, không có ứng trước ngoài phạm vi hoặc người nộp khác trong ca. BH đã xác nhận nghĩa vụ theo giả định nhưng chưa trả tiền. Bản sửa REP-102/v2 chỉ sửa tham chiếu hành chính, không làm thay đổi giá A/B.

### 10.2. Giảm nghĩa vụ khác với hoàn tiền

Quyết định `QD-HUY-103/v1` xác nhận hủy CD-103 chưa có thực hiện. Chính sách giả lập cho giảm toàn bộ 100.000, không có phí hủy. Viện phí ghi `DC-103 = -100.000` tham chiếu dòng gốc, giảm nghĩa vụ NB 50.000 và BH 50.000. Dòng phí gốc và lịch sử nhập lặp vẫn giữ.

Tại 09:22, trước bằng chứng hoàn:

| Thành phần | Giá trị | Ý nghĩa |
|---|---:|---|
| Phí ròng | 500.000 | 600.000 − 100.000 |
| Nghĩa vụ NB hiện hành | 200.000 | 250.000 − 50.000 |
| Nghĩa vụ BH hiện hành | 300.000 | 350.000 − 50.000 |
| Tiền cơ sở đang ghi nhận giữ từ NB | 250.000 | Chưa có xác nhận chi hoàn |
| Phải hoàn NB đã được duyệt | 50.000 | Liên kết THU-L10 và QD-HOAN-103 |
| Phải thu BH | 300.000 | BH chưa trả, không tạo hoàn BH |

Kiểm tra trước hoàn: **500.000 = 250.000 + 300.000 − 50.000**.

Sau 09:25, giao dịch `HOAN-L10 = 50.000` được nguồn chi xác nhận thành công và đã đối soát:

- Tiền NB thuần = 250.000 − 50.000 = **200.000**.
- Phải thu BH vẫn **300.000**; phải hoàn NB còn **0**.
- Đối chiếu: **500.000 = 200.000 + 300.000**.
- Giảm phần BH 50.000 là giảm nghĩa vụ chưa thu, không phải tiền chi trả cho BH.
- Năm lần nhận dữ liệu và ba phiên bản kết quả không làm phát sinh phí thêm.

Nếu nguồn chi chưa rõ kết quả, số đang ghi nhận vẫn theo bảng trước hoàn và hồ sơ phải có chủ tra giao dịch gốc. Không khẳng định tiền chắc chắn chưa ra ngoài, không phát lệnh khác để vượt hồ sơ cũ và không ghi thực hoàn trước bằng chứng.

Đóng bất đồng liên kết, hoàn thành thông báo bản sửa và tất toán viện phí là ba kết luận độc lập. Sau 09:30, dữ liệu đã khớp theo ca nhưng tài khoản vẫn còn phải thu BH 300.000.

## 11. Gửi lặp, sửa nguồn và dữ liệu đến không đúng thứ tự

### 11.1. Cùng thông điệp, cùng nội dung

Ghi thêm dấu vết nhận lại, trả kết luận phù hợp với xử lý cũ và không tạo thêm danh tính kết quả. Nếu xử lý cũ còn bất đồng, lần gửi lại không được tự chuyển nó sang thành công. Nếu đã có bản thay thế, phản hồi cần nói rõ thông điệp gốc đang là lịch sử trong phạm vi được phép.

### 11.2. Mã thông điệp mới, cùng bản kết quả và phiên bản

Đối chiếu theo danh tính kết quả nguồn, phiên bản và nội dung đã được hợp đồng xác định, không chỉ theo mã truyền. Cùng dữ liệu thì giữ một phiên bản kết quả và nhiều dấu vết truyền. Nếu nội dung khác trong cùng phiên bản, mở mâu thuẫn, không dùng bản nhận sau để tự ghi đè bản trước.

### 11.3. Bản sửa đến trước bản được thay

Giả sử REP-Z/v2 tới trước v1 và có tham chiếu thay thế. Hệ thống lưu thông điệp, đánh dấu phần chuỗi chưa có và xử lý theo hợp đồng: chờ nguồn cung cấp hoặc đối chiếu xác nhận có thẩm quyền. Không tự tạo nội dung v1; không suy ra dữ kiện của v1 từ v2.

Nếu sau đó nhận v1, phải đưa v1 vào lịch sử theo quan hệ đã xác minh, không biến v1 thành bản hiện hành chỉ vì nó đến muộn hơn. Số thứ tự hoặc nhãn `v2` trong ca là quy ước nguồn đã có hợp đồng, không phải quy tắc sắp xếp tự đoán cho mọi LIS.

### 11.4. Quan hệ nguồn đổi trong lúc người dùng xác nhận

Màn hình đang hiển thị REL-102/v1 nhưng trước khi cam kết đã có bản thay thế có hiệu lực. Yêu cầu xác nhận cũ cần được đánh giá lại trên dữ liệu mới, có dấu vết người dùng đã nhìn thấy bản nào. Không giữ kết luận “khớp” trên một phiên bản khác với phiên bản thực sự được dùng để ghi.

### 11.5. Nguồn mất kết nối

Đã có bằng chứng hợp lệ được giữ thì mất kết nối không làm bằng chứng ấy biến mất. Tuy nhiên, nếu quyết định cần biết một phiên bản hiện hành chưa xác minh được, phải ghi rõ thiếu dữ kiện và giao theo dõi. Không dùng lỗi kết nối như căn cứ gộp mã, kết luận bản sửa hợp lệ hoặc đóng việc.

## 12. Sửa sai đúng nguồn và không xóa lịch sử

BA cần phân biệt ba kiểu sửa:

| Vấn đề | Chủ thể sửa theo ca | Bằng chứng và lịch sử phải có |
|---|---|---|
| Bản tin LIS khai báo sai tham chiếu | Chủ dữ liệu nguồn LIS | Bản sửa mới, mã quyết định, quan hệ thay thế và bản gốc |
| Ánh xạ mã của hệ thống tiếp nhận sai | Quản trị định danh/ánh xạ theo quyền | Bản ánh xạ mới, phê duyệt, phạm vi hiệu lực, danh sách liên kết cần đánh giá lại |
| Kết luận liên kết nội bộ được ghi sai dù nguồn đúng | Vai trò được phân quyền sửa liên kết | Quyết định đính chính, bản trước/sau, lý do, ảnh hưởng tới quyền và thông báo |

Không cho nhân viên tiếp nhận sửa trực tiếp `patientRef`, `orderRef` hoặc `sampleRecordRef` trong bản nguồn để làm cho phép đối chiếu đạt. Cách sửa đó che mất nơi sai và có thể khiến lần gửi lại phục hồi dữ liệu cũ vào hệ thống.

Khi một kết luận đã được dùng trước lúc phát hiện sai, việc khắc phục cần xác định phạm vi sử dụng trong khả năng quan sát được, chặn truy cập mới không còn hợp lệ theo quyền, thông báo qua đúng đầu mối được phép và theo dõi bằng chứng. Không báo đã thu hồi hoàn toàn chỉ vì đã khóa một liên kết nếu chưa biết các bản đã xuất hoặc các hệ thống đã nhận.

Lịch sử nguồn, lịch sử ánh xạ và lịch sử kết luận phải có thể dựng lại theo mốc. Nếu bản ánh xạ v4 sửa sai cho giai đoạn trước, báo cáo chạy lại phải có phiên bản mới và nói rõ căn cứ mới; không sửa ảnh chụp v3 thành dữ liệu mà nó chưa từng thấy.

## 13. Quyền truy cập và ba lớp bằng chứng

| Vai trò giả lập | Được làm | Không tự có quyền |
|---|---|---|
| Tài khoản tiếp nhận tích hợp | Nhận thông điệp từ nguồn đã cấu hình, ghi dấu vết tiếp nhận | Sửa hồ sơ chuẩn, phê duyệt ánh xạ hoặc mở kết quả cho mọi người |
| Quản trị định danh | Xác minh mã và đề nghị/duyệt ánh xạ theo phân nhiệm | Thay đổi nội dung kết quả nguồn hoặc quyết định phí |
| Chủ chỉ định/quan hệ hành chính | Xác nhận phạm vi liên kết được giao | Xóa các tham chiếu lịch sử hoặc suy diễn quyết định chuyên môn |
| DATA-01 | Đối chiếu và xác nhận liên kết đúng phạm vi ca | Sửa bản nguồn LIS, tự gộp hồ sơ, duyệt hoàn |
| Đầu mối LIS | Cung cấp bản sửa nguồn có căn cứ theo quyền | Sửa sổ viện phí HIS-A hoặc cấp quyền người dùng HIS-A |
| Viện phí | Đối chiếu nghĩa vụ, chứng từ và đề nghị tài chính theo vai trò | Đọc toàn bộ nội dung kết quả để tự quyết định liên kết |
| Người kiểm tra nhật ký | Xem dấu vết được phân công | Có quyền dùng dữ liệu cho mục đích khác chỉ vì thấy trong log |

Ba lớp bằng chứng phục vụ ba câu hỏi khác nhau:

1. **Lịch sử nghiệp vụ:** DQ-102 được mở vì điều gì, ai giữ việc, phiên bản nào được chấp nhận, việc nào còn mở?
2. **Nguồn gốc phiên bản:** REP-102/v2 được hình thành từ đâu, theo quyết định nào, thay bản nào và dùng bản quan hệ nào?
3. **Nhật ký truy cập:** Ai đã tra cứu, xác nhận, xuất hoặc bị từ chối; trên phạm vi nào, lúc nào và kết quả gì?

FHIR R4 Provenance hỗ trợ ghi nhận nguồn gốc và hoạt động tạo/sửa phiên bản; AuditEvent dùng cho dấu vết sự kiện phục vụ kiểm toán an toàn thông tin. Hai nguồn này là tham khảo mô hình, không thay thế chứng từ viện phí hay tự chứng minh nội dung đầu ra đúng. [Provenance](https://hl7.org/fhir/R4/provenance.html), [AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

Chỉ lưu dữ liệu cần thiết cho mục đích kiểm tra. Tham chiếu tới nguồn có quyền kiểm soát thường phù hợp hơn sao chép toàn bộ payload vào log hiển thị rộng. Bản thân log và bảng ánh xạ cũng cần phân quyền, vì các mã có thể làm lộ quan hệ giữa hồ sơ.

## 14. Yêu cầu và tiêu chí nghiệm thu có thể kiểm chứng

| Mã | Dữ kiện/điều kiện | Kết quả quan sát được |
|---|---|---|
| AC-01 | Hai nguồn cùng gửi giá trị `101` nhưng khác không gian định danh | Không tự coi là cùng đối tượng; hiển thị nguồn và đúng loại mã |
| AC-02 | PX-701 ánh xạ NB-010 nhưng chỉ định thuộc một hồ sơ chưa được xác minh cùng người | Mở bất đồng có chủ; không dùng tên giống nhau để gộp |
| AC-03 | Ca MSG-102-A có đủ trường, mọi mã đều tồn tại nhưng SP-0101 không liên kết CD-102 | Lưu nguồn, mở DQ-102; bản v1 chưa được xác nhận liên kết |
| AC-04 | Gửi lại MSG-101-A cùng dữ liệu | Hai lần nhận, một thông điệp, một REP-101/v1; không tăng phí |
| AC-05 | MSG-101-B có mã truyền mới, cùng REP-101/v1 và dữ liệu | Thêm dấu vết truyền nhưng không thêm phiên bản kết quả |
| AC-06 | Cùng REP-101/v1 nhưng nội dung tham chiếu khác | Giữ cả dữ kiện, mở mâu thuẫn nguồn; không ghi đè theo thứ tự đến |
| AC-07 | DATA-01 xác nhận khi quyền hoặc quan hệ nguồn đã đổi | Không cam kết kết luận cũ; giao đánh giá lại, lưu bản đã xem |
| AC-08 | Nhận REP-102/v2 đúng căn cứ sửa | Sau kiểm lại mới liên kết; v1 vẫn tra được như lịch sử, không dùng đồng thời hai bản làm hiện hành |
| AC-09 | Bản mới đã liên kết nhưng chưa có bằng chứng thông báo cần thiết | Phần liên kết và phần thông báo thể hiện riêng; không báo người dùng đã nhận v2 |
| AC-10 | Vai trò viện phí xem vụ DQ-102 | Chỉ thấy tham chiếu/trạng thái cần thiết; không tự có quyền đọc payload |
| AC-11 | CD-103 hủy có phê duyệt, đã giảm phí và duyệt hoàn nhưng chưa có xác nhận chi | Phải hoàn 50.000, tiền đang ghi nhận giữ 250.000; không hiển thị đã hoàn |
| AC-12 | Chốt DS-L10 sau giao dịch hoàn thành công | Phí ròng 500.000, thu ròng 200.000, phải thu BH 300.000; hai danh tính/ba phiên bản/hai bản hiện hành |

Các kiểm tra này dùng bộ dữ liệu mô phỏng, không yêu cầu truy cập LIS thật, hồ sơ thật hoặc thực hiện bất kỳ hoạt động chuyên môn nào.

## Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách sửa yêu cầu |
|---|---|---|
| So ba chuỗi mã mà không có nguồn cấp | Mã giống nhau ở hai cơ sở bị ghép nhầm | Dùng loại mã, không gian định danh và căn cứ ánh xạ |
| Chỉ kiểm từng mã tồn tại | Người bệnh đúng nhưng chỉ định–mã mẫu sai vẫn qua | Kiểm quan hệ giữa các đối tượng theo phạm vi và phiên bản |
| Lấy lượt gần nhất để gắn đầu ra | Kết quả được đưa vào sai ngữ cảnh lịch sử | Dựa trên tham chiếu và quy tắc được cơ sở phê duyệt; thiếu thì mở việc |
| Dùng họ tên hoặc lịch trùng để tự gộp | Gắn dữ liệu và tiền vào sai hồ sơ | Xác minh định danh có thẩm quyền, giữ mã nguồn và lịch sử |
| Cùng mã thông điệp thì luôn bỏ qua | Bỏ sót mâu thuẫn nội dung trong cùng mã | Phân biệt nhận lặp hợp lệ và xung đột cần xác minh |
| Mã thông điệp mới là kết quả mới | Nhân phiên bản, số dịch vụ và phí | Tách khóa truyền, danh tính kết quả và phiên bản |
| Nhận v2 là xóa v1 | Mất bằng chứng về bản từng được sử dụng | Giữ bản nguồn và quan hệ thay thế, có góc nhìn hiện hành |
| Sửa payload tại trung tâm cho khớp | Không biết nguồn sai ở đâu; bản gửi lại làm tái xuất hiện lỗi | Đường sửa đúng nguồn hoặc đính chính liên kết nội bộ có phê duyệt |
| Đưa vào hàng đợi rồi coi là xong | Việc tồn không ai theo dõi | Có chủ, bước tiếp, hạn rà soát và bằng chứng đóng |
| Xác nhận liên kết là đã trả kết quả | Không theo dõi người nhận hay phạm vi quyền | Tách khả dụng, thông báo và xác nhận nhận |
| Hoàn phần phí đã giảm cho cả BH chưa nộp | Chi tiền không có khoản thu tương ứng | Tách giảm nghĩa vụ, thực thu, phải thu, phải hoàn và thực hoàn theo bên |
| Khóa liên kết là đã thu hồi mọi bản sao | Báo cáo vượt điều hệ thống biết | Ghi phạm vi kiểm soát thực tế và theo dõi nguồn sử dụng liên quan |

## Bài thực hành

Các bài sau là nhánh riêng, không cộng số vào ca DS-L10 hoặc vào nhau. Chỉ dùng thẻ và bản ghi giả lập.

### Bài A: đủ ba mã nhưng sai quan hệ

Hệ thống nhận `LIS-Q:MSG-A1`, kết quả `REP-A/v1`. Mã hồ sơ `LIS-Q:P-A` đã ánh xạ hợp lệ tới `HIS-Q:NB-A`; chỉ định `LIS-Q:O-A` đã ánh xạ tới `HIS-Q:CD-A`, thuộc NB-A/LK-A. Bản tin nêu mã thẻ `LIS-Q:S-B`; mã này tồn tại, cùng NB-A nhưng chỉ liên kết `CD-B` theo `REL-B/v1`. Quan hệ đúng cho CD-A là `S-A` theo `REL-A/v2`. Người tiếp nhận có quyền xem mã, không được sửa bản nguồn.

Yêu cầu: xác định kiểm tra nào đã đạt, kiểm tra nào chưa đạt; viết một dòng hàng đợi có chủ/bước tiếp; nêu bằng chứng cần trước khi liên kết và hai hành động bị cấm.

### Bài B: nhiều lần truyền, một phiên bản

Trong nhánh riêng, `MSG-B1` mang `REP-B/v1` đúng liên kết, đến hai lần giống hệt. Sau đó `MSG-B2` mang cùng REP-B/v1, cùng dữ liệu. Cuối cùng `MSG-B3` cũng ghi REP-B/v1 nhưng đổi tham chiếu chỉ định. Không có bản sửa phiên bản được nguồn xác nhận. Phí hợp lệ đã có một dòng 420.000 đồng, không có hoạt động dịch vụ mới.

Yêu cầu: đếm lần nhận và số mã thông điệp; mô tả cách giữ phiên bản và mâu thuẫn; nêu số phí không được tự phát sinh; viết một tiêu chí nghiệm thu cho MSG-B3.

### Bài C: ánh xạ được đính chính sau khi báo cáo đã chốt

Đợt `DS-C/v1` chốt 10:00 theo `MAP-C/v2`, khi đó một liên kết còn chờ nguồn xác minh. Lúc 10:12, người có thẩm quyền phê duyệt `MAP-C/v3` sửa ánh xạ với căn cứ cho giai đoạn bắt đầu 09:00. Báo cáo chạy lại lúc 10:20 vẫn giữ mốc nghiệp vụ 10:00. Người xử lý muốn sửa dòng của DS-C/v1 thành “đã khớp lúc 10:00” và xóa việc cũ.

Yêu cầu: tách mốc hiệu lực, mốc biết dữ kiện và thời điểm chạy lại; đề xuất bản báo cáo tiếp theo, lịch sử và cách kết luận công việc sau kiểm lại. Không suy ra quyết định chuyên môn từ thay đổi ánh xạ.

### Bài D: bản sửa kết quả và khoản hủy độc lập

Một tài khoản giả lập có phí A 400.000, NB chịu 160.000/BH chịu 240.000; phí C 200.000, NB chịu 80.000/BH chịu 120.000. NB đã nộp 240.000, BH đã nộp 100.000 được phân bổ toàn bộ cho A. Không có tiền hoặc khoản khác. C được hủy hợp lệ trước thực hiện, giảm toàn bộ phí và không có phí hủy. Hoàn NB được duyệt nhưng đang chờ nguồn chi xác nhận. Cùng lúc nhận bản sửa `REP-A/v2` chỉ đính chính tham chiếu hành chính, không có dịch vụ mới.

Yêu cầu: lập bảng phí ròng, nghĩa vụ từng bên, thu ròng, phải thu và phải hoàn trước chi; tính lại sau hoàn thành công; nêu vì sao không có hoàn BH cho C và không thêm phí cho v2. Viết các bằng chứng cần để đóng riêng việc liên kết và việc hoàn tiền.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành A–D</summary>

**Bài A:** Loại mã, ánh xạ hồ sơ và chỉ định có thể đã đạt, nhưng quan hệ CD-A–S-B không đạt. Vụ việc cần người theo dõi nội bộ cùng chủ dữ liệu nguồn xác minh; giữ bản tin nguyên gốc và phiên bản REL-A/v2. Không tự đổi S-B thành S-A trong payload, không tạo chỉ định mới cho S-B. Chỉ liên kết khi có dữ kiện nguồn hoặc đính chính nội bộ được đúng vai trò phê duyệt, kiểm lại quyền và các phiên bản liên quan.

Ví dụ dòng hàng đợi A: `DQ-A | sai quan hệ CD-A–S-B | REP-A/v1, MSG-A1 | chủ theo dõi nội bộ: vai trò đối chiếu dữ liệu | phối hợp: chủ dữ liệu LIS-Q | bước tiếp: xác minh và cung cấp bản sửa/căn cứ liên kết đúng REL-A/v2 | còn mở`. Mốc rà soát cần được người giữ việc đặt theo chính sách của ca trước khi bàn giao, không tự gán một hạn chuyên môn từ tên sự kiện. Giữ nguyên tham chiếu S-B đã nhận; dữ liệu S-A đúng quan hệ không cho phép người tiếp nhận tự sửa payload.

**Bài B:** Có bốn lần nhận, ba mã thông điệp. B1 lặp và B2 cùng dữ liệu tham chiếu một REP-B/v1 đã biết. B3 tạo mâu thuẫn về cùng danh tính/phiên bản, không phải bản thay thế được chấp nhận; cần giữ chứng cứ dữ liệu khác và mở xác minh. Phí vẫn chỉ có một dòng 420.000 theo căn cứ đã cho. Một tiêu chí phù hợp: khi nhận B3, bản đã liên kết không bị ghi đè, việc xung đột có chủ và không sinh phiên bản hoặc phí mới để che lỗi.

**Bài C:** Hiệu lực của MAP-C/v3 bắt đầu 09:00 theo quyết định, nhưng hệ thống chỉ có căn cứ phê duyệt lúc 10:12. Giữ DS-C/v1 như ảnh chụp đã biết ở 10:00. Chạy DS-C/v2 lúc 10:20, mốc nghiệp vụ vẫn 10:00, lưu rõ bản ánh xạ mới và lý do chạy lại. Chỉ đóng việc sau kiểm lại có bằng chứng; không xóa lịch sử chờ xác minh hoặc giả rằng v1 từng thấy v3.

**Bài D:** Phí ròng = 600.000 − 200.000 = 400.000; nghĩa vụ NB 160.000, BH 240.000. Trước hoàn, tiền đã nhận ròng đang ghi nhận 340.000 = NB 240.000 + BH 100.000; phải thu BH 140.000, phải hoàn NB 80.000. Đối chiếu **400.000 = 340.000 + 140.000 − 80.000**. Sau hoàn thành công, tiền ròng 260.000 = NB 160.000 + BH 100.000; phải thu vẫn 140.000, phải hoàn 0. Tiền BH 100.000 thuộc A, C chưa thu BH nên giảm nghĩa vụ C 120.000 không phải hoàn BH. Liên kết v2 cần căn cứ nguồn và xác nhận đúng mã/phiên bản; hoàn cần phê duyệt, giao dịch thành công và đối soát nguồn thu/người nhận. Hai bộ bằng chứng không thay thế nhau.

| Mốc bài D | Phí ròng | Nghĩa vụ NB/BH | Tiền NB/BH thuần | Phải thu BH | Phải hoàn NB |
|---|---:|---|---|---:|---:|
| Đã giảm C, chưa xác nhận chi hoàn | 400.000 | 160.000 / 240.000 | 240.000 / 100.000 | 140.000 | 80.000 |
| Đã xác nhận chi hoàn 80.000 | 400.000 | 160.000 / 240.000 | 160.000 / 100.000 | 140.000 | 0 |

Hai mốc là hai ảnh chụp của cùng nhánh, không cộng thành hai lần thu hoặc hai lần hoàn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng giá trị mã ở HIS-A và LIS-X chưa chứng minh cùng một đối tượng?
2. Ba mã đều tồn tại và cùng người bệnh đã đủ để gắn một phiên bản kết quả chưa? Còn cần kiểm tra gì?
3. Mã thông điệp mới mang cùng kết quả và phiên bản có mặc nhiên tạo thêm kết quả không? Nếu dữ liệu cùng phiên bản lại khác thì sao?
4. Vì sao người có quyền nhận bản tin không nên được tự sửa tham chiếu trong bản nguồn để hết cảnh báo?
5. Mất kết nối nguồn có làm bằng chứng hợp lệ đang lưu biến mất không? Khi chưa xác minh được bản quan hệ hiện hành cần kết luận thế nào?
6. Nếu DQ-102 đã đóng và v2 được liên kết, có thể báo đã thông báo cho mọi vai trò và đã tất toán viện phí không? Vì sao?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. Giá trị chỉ có nghĩa trong loại đối tượng, nguồn cấp và phạm vi. Cùng chuỗi 101 có thể là hồ sơ, chỉ định hoặc thông điệp; phải giữ định danh đầy đủ và ánh xạ có thẩm quyền thay vì so chuỗi.
2. Chưa đủ. Cần đúng lượt, tổ chức/phạm vi, quan hệ chỉ định–bản ghi thẻ có hiệu lực và phiên bản được chấp nhận, rồi kiểm quyền tại điểm cam kết. Ca REP-102/v1 cho thấy cùng NB-010 vẫn có thể sai quan hệ.
3. Không. Mã truyền và danh tính/phiên bản kết quả có hạt khác nhau; bản truyền mới cùng dữ liệu chỉ thêm dấu vết. Khác dữ liệu trong cùng phiên bản cần giữ chứng cứ và mở mâu thuẫn nguồn, không dùng thứ tự đến để ghi đè hoặc tự tạo bản sửa hợp lệ.
4. Sửa ngay tại trung tâm làm mất nơi phát sinh sai, che bằng chứng và có thể bị lần gửi lại đảo ngược. Đầu mối có quyền phải cung cấp bản nguồn sửa hoặc một quyết định đính chính liên kết nội bộ đúng phạm vi, có bản trước/sau và audit.
5. Không làm mất bằng chứng đã có. Nhưng nếu quyết định phụ thuộc phiên bản hiện hành chưa kiểm được, phải ghi thiếu căn cứ và có người theo dõi, không giả rằng bản lưu chắc chắn là hiện hành hoặc dùng lỗi kết nối để tự gộp mã.
6. Không. Đóng bất đồng chỉ chứng minh phạm vi kiểm lại đã đạt. Mỗi nghĩa vụ thông báo cần đúng người/phiên bản/phạm vi và bằng chứng nhận; tài chính cần chứng từ riêng. Sau ca chính, BH vẫn còn phải thu 300.000 dù hoàn NB 50.000 đã thành công.

</details>

## 15. Những câu hỏi cần chốt trước khi bàn giao đặc tả

Trước khi bàn giao đặc tả cho một cơ sở, BA còn cần chốt:

- Ai sở hữu từng bảng ánh xạ và ai duyệt thay đổi có hiệu lực quá khứ?
- Hợp đồng cho một kết quả tham chiếu một hay nhiều chỉ định, và phạm vi từng liên kết là gì?
- Phản hồi kỹ thuật xác nhận điều gì; thông báo nghiệp vụ có mã kết luận riêng không?
- Khi nguồn chưa tới hoặc mất kết nối, ai giữ việc, mốc rà soát và đường phối hợp nào được phép?
- Điểm xác nhận kiểm tra những phiên bản nào, ai có quyền tái đánh giá và ai có quyền mở khả dụng?
- Bản sửa phải được những nơi nào xác nhận, và hệ thống biết được đến đâu về các bản đã xuất?
- Báo cáo đếm theo thông điệp, kết quả, phiên bản hay dịch vụ; từng tổng có kiểm soát chống nhân dòng chưa?
- Điều chỉnh viện phí dùng căn cứ nào và có tách người lập, người duyệt, người chi, người đối soát không?

## Checklist trước khi xuất bản

- [ ] Định danh gồm loại mã, nguồn cấp, giá trị gốc và phạm vi; không tự cắt số 0 hoặc đổi mã cho khớp.
- [ ] Ánh xạ có căn cứ, phiên bản và hiệu lực; đề xuất chưa duyệt không dùng làm kết luận chính thức.
- [ ] Bộ mã được đối chiếu bằng cả quan hệ, lượt và tổ chức, không chỉ kiểm mã tồn tại hoặc cùng họ tên.
- [ ] Sổ lần nhận, thông điệp, danh tính kết quả và phiên bản được đếm riêng; ca giữ đúng 5/4/2/3/2.
- [ ] Gửi lặp hoặc mã thông điệp mới không tự sinh phiên bản, dịch vụ hay dòng phí.
- [ ] Mâu thuẫn cùng phiên bản giữ chứng cứ, chủ việc, bước tiếp và căn cứ đóng.
- [ ] Điểm cam kết kiểm lại quyền và các phiên bản quan hệ; màn hình cũ không đủ để xác nhận.
- [ ] Bản sửa có nguồn và quan hệ thay thế; bản cũ vẫn truy được, không được ghi đè theo thứ tự nhận.
- [ ] Khả dụng, thông báo và xác nhận nhận được tách; chỉ kết luận trong phạm vi bằng chứng.
- [ ] Phí, tiền thu, khoản phải thu và phải hoàn tách theo bên; trước hoàn 500.000 = 250.000 + 300.000 − 50.000.
- [ ] Sau xác nhận hoàn, ca có thu ròng 200.000 và phải thu BH 300.000; không ghi đã chi khi kết quả giao dịch còn mơ hồ.
- [ ] Toàn bộ ví dụ chỉ là bản ghi/thẻ phi sinh học; payload trừu tượng và log có giới hạn quyền, không hướng dẫn kỹ thuật hay diễn giải chuyên môn.

## Kết luận

Bộ mã chỉ có giá trị khi đi cùng đúng loại đối tượng, nguồn cấp, quan hệ, phiên bản và thẩm quyền. Khi dữ liệu bất đồng, giữ bằng chứng và trách nhiệm xử lý; khi có bản sửa, nối lịch sử đúng nguồn; khi đối soát tiền, dùng căn cứ dịch vụ và chứng từ riêng, không tính theo số lần nhận hoặc số phiên bản kết quả.

## Tài liệu tham khảo

Các trang sau được dùng để tham khảo cách phân biệt tài nguyên, quan hệ và bằng chứng dữ liệu. Những cổng kiểm tra, mã trạng thái, số tiền và chính sách của ca là giả định do bài học xác lập, không gán cho chuẩn FHIR.

1. [HL7 FHIR R4: DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html): mô hình bản báo cáo và tham chiếu tới ngữ cảnh, yêu cầu; không dùng phần nội dung chuyên môn trong bài thực hành.
2. [HL7 FHIR R4: ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html): phân biệt bản ghi yêu cầu dịch vụ với hoạt động và đầu ra đáp ứng yêu cầu.
3. [HL7 FHIR R4: Patient](https://hl7.org/fhir/R4/patient.html): phạm vi dữ liệu hành chính của hồ sơ tại các tổ chức; không suy ra quy tắc gộp hồ sơ từ một trường dữ liệu.
4. [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html): tham khảo nguồn gốc, hoạt động và phiên bản được tạo hoặc sửa.
5. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tham khảo sự kiện kiểm toán và quyền truy cập dấu vết, không thay thế hồ sơ quyết định nghiệp vụ.
