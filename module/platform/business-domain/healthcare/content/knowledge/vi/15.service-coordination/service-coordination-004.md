# Theo dõi bắt đầu, tạm dừng và hoàn thành dịch vụ

> **Trọng tâm bài học:** Theo dõi bắt đầu, tạm dừng, tiếp tục và hoàn thành ở đúng mã việc/lần, kèm nguồn xác nhận, quyền và mốc thời gian có thể kiểm chứng. **Nguyên tắc cốt lõi:** Chỉ áp dụng sự kiện hợp lệ, giữ lịch sử khi lặp/muộn hoặc làm một phần, và tách trạng thái thực hiện khỏi duyệt kết quả, tính phí và dòng tiền.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt hồ sơ, lịch, lượt, yêu cầu, việc/lần, kết quả và khoản phí khi đọc một bảng điều phối có nhiều lần hợp lệ.
2. Lập bảng chuyển trạng thái theo mã lần, chỉ rõ nguồn xác nhận, quyền cập nhật và bằng chứng của mỗi chuyển đổi.
3. Tính thời gian trôi qua, tạm dừng và đang làm được ghi nhận từ chuỗi sự kiện đã đối soát; nhận diện dữ liệu chưa đủ để tính.
4. Xử lý sự kiện lặp, đến muộn, mâu thuẫn và đóng một phần mà không phát sinh lần, phí hoặc xác nhận hoàn thành giả.
5. Viết tiêu chí nghiệm thu kiểm chứng độc lập trạng thái thực hiện, phiên bản kết quả, phần viện phí từng bên và nghĩa vụ hoàn so với giao dịch hoàn thực tế.

## 1. Phạm vi theo dõi trong điều phối dịch vụ

Một lịch hẹn có thể bao gồm nhiều dịch vụ. Một yêu cầu dịch vụ có thể được phân thành nhiều việc, giao cho nhiều đơn vị và thực hiện qua nhiều lần. Vì vậy, câu hỏi “dịch vụ đã xong chưa?” cần được làm rõ thành: **việc nào, thuộc yêu cầu nào, ở lần nào, theo xác nhận của ai và có hiệu lực từ lúc nào?**

Bài học thuộc phạm vi vận hành y tế: nối lịch, tiếp nhận, lượt, yêu cầu/chỉ định dịch vụ, công việc điều phối, kết quả và viện phí/bảo hiểm. Các kỹ thuật BA nền tảng như phân tích bên liên quan, mô hình trạng thái và viết tiêu chí nghiệm thu đã có trong BUSINESS_ANALYSIS. Ở đây, trọng tâm là cách áp dụng chúng để tránh gán nhầm trạng thái giữa các đối tượng nghiệp vụ.

**Giới hạn:** bài chỉ mô tả việc ghi nhận và kiểm soát thông tin vận hành. Không đặt ra tiêu chí lâm sàng để bắt đầu, tạm dừng, tiếp tục hay kết thúc một dịch vụ; không hướng dẫn thực hiện dịch vụ, chẩn đoán hoặc điều trị. Khi một xác nhận thuộc thẩm quyền chuyên môn, hệ thống điều phối chỉ tiếp nhận xác nhận từ nguồn có thẩm quyền theo quy chế của cơ sở. Quyền bấm nút trên hệ thống không thay thế thẩm quyền đó.

Toàn bộ mã, thời gian, số tiền và quy tắc phân bổ trong ví dụ là giả lập. Chúng không đại diện cho bảng giá, quyền lợi bảo hiểm hay quy định áp dụng tại một cơ sở thực tế.

## 2. Đặt trạng thái vào đúng đối tượng

### 2.1. Những đối tượng phải phân biệt

| Đối tượng | Câu hỏi đối tượng trả lời | Không được suy ra trực tiếp |
|---|---|---|
| Hồ sơ người bệnh | Đang nói đến danh tính/hồ sơ nào? | Hồ sơ tồn tại không chứng minh đã tiếp nhận hay thực hiện dịch vụ |
| Lịch hẹn | Dự kiến phục vụ lúc nào, tại đâu? | Đến giờ hẹn không đồng nghĩa bắt đầu |
| Tiếp nhận/lượt | Đợt phục vụ nào đã được mở và đang được quản lý? | Một lượt đang mở không có nghĩa mọi việc trong lượt đang làm |
| Yêu cầu/chỉ định dịch vụ | Phạm vi được yêu cầu là gì, bao nhiêu lần? | Yêu cầu có hiệu lực không chứng minh đã thực hiện |
| Việc/lần thực hiện | Ai nhận trách nhiệm theo dõi lần này và đang ở trạng thái nào? | Một lần hoàn thành không đóng tất cả lần còn lại |
| Hồ sơ kết quả | Bản nào đang được soạn, duyệt, phát hành hay đính chính? | Có bản nháp không chứng minh đã phát hành |
| Khoản phí, hóa đơn, thanh toán | Phần nào được tính, phân bổ và đã thu/trả bao nhiêu? | Đã thu tiền không chứng minh công việc đã hoàn thành |

Ví dụ, một lượt có ba việc: A-lần 1 đã hoàn thành, A-lần 2 đang tạm dừng, B-lần 1 chưa bắt đầu. Nhãn “lượt đang phục vụ” chỉ là nhãn tổng hợp. Màn hình chi tiết phải giữ cả ba trạng thái, không thay thế chúng bằng một nút “hoàn tất tất cả”.

### 2.2. Phân biệt việc, lần và lần thử

- **Việc:** một trách nhiệm điều phối có phạm vi được định danh, chẳng hạn một phần việc thuộc yêu cầu A.
- **Lần thực hiện:** một đơn vị xuất hiện đã được xác định trong phạm vi yêu cầu, ví dụ A-lần 1 và A-lần 2. Mỗi lần cần mã riêng dù cùng người bệnh, dịch vụ và ngày.
- **Lần thử/đợt xử lý:** dấu vết xử lý trong cùng một lần khi quy trình có ghi nhận thử lại hoặc chuyển giao. Không tự động tạo thêm một lần dịch vụ có thể tính phí.
- **Đoạn hoạt động:** khoảng giữa bắt đầu/tiếp tục và tạm dừng/kết thúc trong cùng lần. Tiếp tục sau tạm dừng tạo thêm đoạn, không tự tạo một lần dịch vụ mới.

Đây là mô hình phân rã đề xuất cho bài học. Dự án có thể đặt tên khác, nhưng phải thống nhất ý nghĩa và không dùng chung một mã cho những đối tượng khác nhau.

Khóa nhận diện không nên chỉ là `người_bệnh + mã_dịch_vụ + ngày`. Khóa đó sẽ gộp nhầm hai lần hợp lệ trong ngày. Một bộ liên kết rõ hơn là:

```text
hồ_sơ → lượt → dòng_yêu_cầu → việc → lần_thực_hiện
                                      ├─ các_đoạn_hoạt_động
                                      ├─ sự_kiện_trạng_thái
                                      ├─ tham_chiếu_kết_quả
                                      └─ tham_chiếu_đánh_giá_phí
```

Nếu phát hiện hai hồ sơ trùng danh tính, tạm giữ giao dịch có nguy cơ gắn nhầm và đưa vào quy trình xác minh/hợp nhất có người phê duyệt. Không đổi các mã lịch sử hoặc xóa một lần dịch vụ chỉ vì tên người bệnh giống nhau.

## 3. Thiết kế trạng thái vận hành đủ rõ

### 3.1. Bộ trạng thái minh họa

Bảng dưới là **bộ mã nội bộ giả lập**, không phải bảng mã chuẩn HL7 và không phải quy trình chuyên môn bắt buộc.

| Mã nội bộ | Ý nghĩa vận hành | Bằng chứng vận hành cần lưu |
|---|---|---|
| `CHO` | Lần đã được tạo nhưng chưa có xác nhận bắt đầu | Phạm vi yêu cầu, đơn vị chịu trách nhiệm, mã lần |
| `DANG_LAM` | Đã nhận xác nhận bắt đầu hoặc tiếp tục hợp lệ | Người/nguồn xác nhận, thời điểm hiệu lực, phiên bản |
| `TAM_DUNG` | Đã bắt đầu, hiện có khoảng gián đoạn được ghi nhận | Lý do hành chính phù hợp quyền, người tiếp nhận trách nhiệm tiếp theo |
| `HOAN_THANH` | Nguồn có thẩm quyền xác nhận hoàn thành phạm vi của lần | Phạm vi đã xác nhận, thời điểm, người xác nhận, tham chiếu bằng chứng |
| `HUY_CHUA_LAM` | Lần kết thúc mà chưa có hoạt động được xác nhận | Quyết định hủy, lý do và phạm vi hủy |
| `KET_THUC_MOT_PHAN` | Đã có phần việc được ghi nhận nhưng lần đóng mà không hoàn thành toàn bộ phạm vi | Phần đã ghi nhận, phần chưa hoàn tất, quyết định đóng và trách nhiệm xử lý tiếp |
| `GHI_NHAN_NHAM` | Bản ghi được xác định là không nên tồn tại theo quy trình sửa sai | Bản ghi gốc, lý do sửa, người đề nghị và người phê duyệt |

`GHI_NHAN_NHAM` không phải cách giấu một lần đã diễn ra nhưng có kết quả không như kỳ vọng. Một bản ghi được đánh dấu nhầm vẫn giữ lịch sử và liên kết để rà soát các ảnh hưởng về kết quả, phí và báo cáo.

Không dùng “tạm dừng” cho việc chưa bắt đầu. Nếu việc còn đang chờ bố trí ca, thể hiện `CHO` cùng lý do chờ, thay vì tạo một mốc bắt đầu không có thật.

### 3.2. Luồng chuyển trạng thái minh họa

```mermaid
stateDiagram-v2
    [*] --> CHO
    CHO --> DANG_LAM: Xác nhận bắt đầu
    CHO --> HUY_CHUA_LAM: Hủy được phê duyệt
    DANG_LAM --> TAM_DUNG: Ghi nhận tạm dừng
    TAM_DUNG --> DANG_LAM: Ghi nhận tiếp tục
    DANG_LAM --> HOAN_THANH: Xác nhận hoàn thành phạm vi
    DANG_LAM --> KET_THUC_MOT_PHAN: Đóng phần chưa hoàn tất có phê duyệt
    TAM_DUNG --> KET_THUC_MOT_PHAN: Đóng phần chưa hoàn tất có phê duyệt
    HOAN_THANH --> [*]
    HUY_CHUA_LAM --> [*]
    KET_THUC_MOT_PHAN --> [*]
```

Sơ đồ thể hiện luồng ghi nhận thông thường, không quyết định khi nào được dừng hay tiếp tục một hoạt động y tế. `GHI_NHAN_NHAM` được xử lý bằng luồng sửa sai riêng, không đưa thành lối tắt từ mọi trạng thái.

Quy tắc vận hành của ví dụ:

1. `CHO → DANG_LAM` cần xác nhận cho đúng mã lần. Check-in, có lịch hoặc đã thu tiền không tự tạo chuyển trạng thái này.
2. `DANG_LAM → TAM_DUNG` đóng đoạn hoạt động hiện tại nhưng chưa đóng lần.
3. `TAM_DUNG → DANG_LAM` mở đoạn mới cho cùng mã lần; không tăng số lượng được yêu cầu.
4. `HOAN_THANH`, `HUY_CHUA_LAM` và `KET_THUC_MOT_PHAN` là các trạng thái đóng trong luồng thông thường. Không âm thầm đưa về `CHO` để nhập lại lịch sử.
5. Một xác nhận hoàn thành bị nhập sai cần yêu cầu sửa sai có quyền, lý do, liên kết trước/sau và đánh giá ảnh hưởng. Trường hợp phát sinh một lần mới hợp lệ cần mã lần mới, không dùng sửa sai để tăng phạm vi yêu cầu.

### 3.3. Tham chiếu chuẩn khi tích hợp

HL7 FHIR R4 `Task` là tài nguyên theo dõi trạng thái một hoạt động; tài nguyên này có thể liên kết với yêu cầu và đầu ra. Bài dùng ý tưởng phân biệt trách nhiệm theo dõi công việc với các hồ sơ liên quan, không coi mô hình nội bộ là một tài nguyên FHIR hoàn chỉnh. Xem [FHIR R4 Task](https://hl7.org/fhir/R4/task.html).

Bộ mã FHIR R4 `TaskStatus` phân biệt `in-progress`, `on-hold`, `completed`, `cancelled`, `failed` và `entered-in-error`. Đặc biệt, `on-hold` mô tả việc đã bắt đầu rồi tạm dừng. Mã nội bộ `KET_THUC_MOT_PHAN` không có phép ánh xạ một-một mặc định; dự án phải thống nhất cách biểu diễn phần việc, lý do và trạng thái với bên nhận. Xem [FHIR R4 TaskStatus](https://hl7.org/fhir/R4/valueset-task-status.html).

Không tự sinh mã `partial-completed` trong trường chuẩn rồi tuyên bố tương thích. Với mỗi tích hợp, cần chốt phiên bản, hồ sơ triển khai, bảng ánh xạ và cách bảo toàn ý nghĩa khi hệ thống bên kia dùng bộ trạng thái ít chi tiết hơn.

## 4. Mốc thời gian và nguồn xác nhận

### 4.1. Các loại thời gian khác nhau

| Trường | Ý nghĩa | Ví dụ |
|---|---|---|
| `planned_at` | Thời điểm dự kiến từ lịch | Dự kiến 08:00 |
| `occurred_at` | Thời điểm sự kiện được xác nhận đã xảy ra | Bắt đầu lúc 08:03 |
| `recorded_at` | Thời điểm người dùng hoặc hệ thống nguồn ghi nhận | Nhập lúc 08:05 |
| `received_at` | Thời điểm hệ thống điều phối nhận được | Nhận lúc 08:07 |
| `applied_at` | Thời điểm sự kiện vượt kiểm soát và được áp dụng vào trạng thái chính thức | Áp dụng lúc 08:08 |
| `corrected_at` | Thời điểm bản sửa được chấp thuận, nếu có | Duyệt sửa ngày hôm sau |

Thời gian dự kiến không được chép sang thời gian thực tế để làm đẹp báo cáo. Nếu không có mốc thực tế đáng tin cậy, để trạng thái dữ liệu là “chưa có xác nhận mốc”, chỉ rõ khoảng thiếu và người chịu trách nhiệm bổ sung.

Lưu múi giờ hoặc độ lệch giờ cùng dấu thời gian. Ví dụ trong bài dùng `+07:00`. Khi trao đổi nhiều hệ thống, cùng một thời điểm cần được quy đổi nhất quán; không sắp xếp chuỗi ngày giờ theo hình thức hiển thị địa phương.

### 4.2. Mỗi sự kiện cần đủ ngữ cảnh

Một bản ghi vận hành có thể có cấu trúc sau. Đây là mô tả dữ liệu nội bộ để BA thảo luận, không phải mẫu JSON FHIR hay mã thực thi:

```text
event_id: EVT-GD-A1-02
source_system: DIEU_PHOI_GIA_LAP
source_event_version: 2
work_instance_id: CV-GD-A1
request_line_id: YC-GD-801
visit_id: LT-GD-031
actor_id: NV-GD-07
actor_role: XAC_NHAN_VAN_HANH_DON_VI_A
from_state: DANG_LAM
to_state: TAM_DUNG
reason_code: BAN_GIAO_CA_HANH_CHINH
occurred_at: 2026-06-12T08:10:00+07:00
recorded_at: 2026-06-12T08:10:10+07:00
received_at: 2026-06-12T08:40:00+07:00
expected_previous_version: 1
correlation_id: LUONG-GD-A1
approval_reference: null
```

`source_event_version` ở đây là số thứ tự sự kiện do nguồn chịu trách nhiệm phát hành cho **riêng lần CV-GD-A1**, không phải số phiên bản dùng chung cho mọi người bệnh. Mã sự kiện phải duy nhất trong phạm vi định danh nguồn đã thỏa thuận.

Lý do hành chính nên dùng danh mục có quản lý, chẳng hạn bàn giao ca, chờ xác minh thông tin hành chính, chờ bố trí vị trí phục vụ, hủy theo yêu cầu đã xác nhận hoặc lỗi ghi nhận. Không dùng ô lý do tự do để suy luận tình trạng chuyên môn. Khi cần tham chiếu một quyết định chuyên môn, chỉ lưu liên kết và thông tin tối thiểu đúng quyền; không sao chép nội dung nhạy cảm lên bảng điều phối rộng người xem.

### 4.3. Cách đọc thời lượng

Một lần có các mốc:

- Bắt đầu 08:00.
- Tạm dừng 08:10.
- Tiếp tục 08:20.
- Hoàn thành 08:35.

Khi lịch sử đã được xác nhận đầy đủ:

```text
Thời gian từ bắt đầu đến hoàn thành = 35 phút
Tổng khoảng tạm dừng được ghi nhận = 10 phút
Tổng khoảng đang làm được ghi nhận = 10 + 15 = 25 phút
```

“Đang làm được ghi nhận” là đại lượng vận hành từ lịch sử trạng thái. Nó không tự chứng minh nhân sự hoặc thiết bị được sử dụng liên tục trong từng phút, không đánh giá chất lượng chuyên môn, và không mặc nhiên là đơn vị tính phí.

Nếu thiếu mốc tiếp tục hoặc có hai khoảng chồng lấn, đánh dấu số liệu cần đối soát. Không thay mốc thiếu bằng giờ hiện tại rồi đưa số đó vào chỉ tiêu chính thức. Với dữ liệu đến muộn, báo cáo cần cho biết kỳ dữ liệu, thời điểm chốt và chính sách điều chỉnh kỳ đã chốt.

## 5. Phân quyền và trách nhiệm khi đổi trạng thái

Quyền cần gắn với vai trò, cơ sở, đơn vị được phân công, mã lần và loại hành động. Có quyền xem một lượt không đồng nghĩa có quyền hoàn thành tất cả dịch vụ trong lượt đó.

| Vai trò giả lập | Được làm trong phạm vi được cấp | Không được làm chỉ nhờ vai trò này |
|---|---|---|
| Tiếp nhận | Xác minh liên kết hồ sơ, lịch và lượt; gửi yêu cầu sửa liên kết | Xác nhận thay đơn vị rằng một lần đã hoàn thành |
| Điều phối | Giao/đổi đơn vị theo quyền, theo dõi chờ và cảnh báo, tiếp nhận đề nghị xử lý ngoại lệ | Tự đặt quyết định chuyên môn hoặc sửa giờ thực tế của đơn vị khác |
| Người xác nhận của đơn vị | Ghi nhận sự kiện được phép cho lần thuộc trách nhiệm; dẫn nguồn xác nhận cần thiết | Sửa bảng giá, tự duyệt hoàn tiền hoặc đóng toàn lượt |
| Người phê duyệt sửa sai/ngoại lệ | Duyệt trong đúng phạm vi và lưu quyết định trước/sau | Xóa lịch sử cũ hoặc duyệt vượt phạm vi đơn vị được giao |
| Bộ phận kết quả | Quản lý phiên bản, duyệt/phát hành theo quyền riêng | Tự chuyển mọi lần trong lượt sang hoàn thành |
| Viện phí/bảo hiểm | Đánh giá khoản phí, phân bổ, lập điều chỉnh và ghi nhận thu/trả theo quyền | Sửa lịch sử thực hiện để khớp một khoản đã thu |
| Tài khoản tích hợp | Gửi sự kiện từ nguồn đã đăng ký, theo phạm vi được ủy quyền | Có toàn quyền chỉ vì là tài khoản máy |

Khi đổi ca, cần ghi nhận ai bàn giao, ai nhận và thời điểm chuyển trách nhiệm. Một lần tạm dừng vẫn phải có đơn vị hoặc vai trò chịu trách nhiệm theo dõi; không để nó biến mất khỏi hàng đợi vì nhân viên cũ đã hết ca.

Mọi yêu cầu cập nhật phải được kiểm tra quyền tại thời điểm xử lý, không chỉ lúc mở màn hình. Nếu hai người cùng cập nhật trên phiên bản cũ, trả xung đột có hướng xử lý, không để lần ghi sau xóa quyết định vừa được người khác ghi nhận.

Sửa mốc, đổi hồ sơ liên kết, đóng một phần và đảo xác nhận hoàn thành là các hành động cần quy chế rõ về phê duyệt. Tùy rủi ro, cơ sở có thể yêu cầu người duyệt khác người đề nghị. Bài học không giả định mọi cập nhật thông thường đều cần hai người duyệt.

## 6. Làm một phần, tạm dừng và kết thúc là ba tình huống khác nhau

### 6.1. Làm một phần nhưng còn tiếp tục

Một lần có hai phần việc đã được xác định, mới ghi nhận xong một phần. Nếu nguồn có thẩm quyền chưa xác nhận đóng lần, lần vẫn đang làm hoặc tạm dừng tùy lịch sử. “Đã có tiến độ” là thông tin bổ sung, không tự biến thành `HOAN_THANH`.

Đơn vị tiến độ phải có nghĩa rõ ràng. Ví dụ, “đã đủ 1/2 hồ sơ bàn giao của lần” mô tả bộ giấy tờ điều phối, không phải đã thực hiện 50% dịch vụ y tế. Không lấy phần trăm giấy tờ để tính số lượng chuyên môn hay số tiền.

### 6.2. Đóng lần khi chỉ ghi nhận được một phần

Khi đã nhận quyết định hợp lệ đóng phần còn lại, bản ghi cần tách:

- Phạm vi dự kiến ban đầu.
- Phần đã được nguồn có thẩm quyền xác nhận.
- Phần chưa được xác nhận hoàn tất.
- Lý do hành chính được phép hiển thị và tham chiếu quyết định.
- Trách nhiệm xử lý tiếp: kết thúc phạm vi, chờ yêu cầu mới hay chuyển đối soát.
- Tình trạng kết quả và đánh giá phí riêng.

Không đổi trạng thái thành “hủy chưa làm” để xóa phần đã có thật. Cũng không ghi “hoàn thành” chỉ để hàng đợi trống. Cách ánh xạ phần hoàn tất sang báo cáo thống kê cần được định nghĩa riêng, tránh vừa đếm là một lần hoàn thành, vừa đếm toàn bộ là hủy.

### 6.3. Thêm lần và thử lại

Một lệnh gửi lại, thao tác tải lại màn hình hoặc tiếp tục sau tạm dừng không tạo thêm lần. Nếu có yêu cầu bổ sung một lần hợp lệ, phải có liên kết tới phạm vi yêu cầu đã được cho phép và mã lần riêng.

Nếu quy trình có thử lại, giữ quan hệ với lần gốc và lý do tạo đợt xử lý mới. Không cộng số lần thử vào số lượng tính phí khi chưa có quy tắc giá được duyệt. Cần phân biệt “hai lần theo yêu cầu” với “hai nỗ lực xử lý của một lần” ngay từ từ điển dữ liệu và màn hình.

## 7. Sự kiện lặp, đến muộn và mâu thuẫn

### 7.1. Gửi lại cùng một sự kiện

Đường truyền có thể làm nguồn không nhận được phản hồi dù sự kiện đã được xử lý. Khi nguồn gửi lại cùng `source_system + event_id` với cùng nội dung, hệ thống trả kết quả đã xử lý và không phát sinh tác động mới.

Các tác động phải được bảo vệ cùng nguyên tắc chống lặp: thêm lịch sử nghiệp vụ, cập nhật trạng thái, gửi thông báo và gửi tín hiệu sang viện phí. Không đủ nếu trạng thái chỉ đổi một lần nhưng khoản phí lại được tạo hai lần.

Nếu cùng khóa sự kiện nhưng nội dung khác, giữ bản nhận ban đầu và chuyển mâu thuẫn để xử lý. Không coi bản đến sau là bản sửa đã được chấp thuận. Bản sửa cần định danh, quyền và liên kết sửa sai riêng.

Nhật ký tiếp nhận có thể ghi từng lần nhận lại để truy vết, nhưng không nhân đôi **sự kiện nghiệp vụ đã áp dụng** hay tác động tài chính. Khi thiết kế nhật ký an toàn, [FHIR R4 AuditEvent](https://hl7.org/fhir/R4/auditevent.html) là nguồn tham khảo về sự kiện truy cập, chủ thể và kết quả xử lý; nhật ký an toàn không thay thế lịch sử tiến độ. Nhiều hệ thống cùng ghi một tương tác phục vụ kiểm toán cũng không có nghĩa dịch vụ đã được thực hiện nhiều lần.

### 7.2. Sự kiện đến sai thứ tự

Một sự kiện cũ không được kéo một lần đã đóng quay về “đang làm” chỉ vì được nhận sau. Tuy nhiên, cũng không nên bỏ mọi sự kiện đến muộn: sự kiện đó có thể bổ sung mốc còn thiếu và làm thay đổi báo cáo thời lượng.

Cần thỏa thuận với nguồn:

1. Nguồn nào chịu trách nhiệm chính cho từng loại xác nhận.
2. Có số thứ tự/phiên bản cho riêng lần hay không.
3. Khi thiếu sự kiện trước, giữ chờ bao lâu và giao ai đối soát.
4. Sự kiện nào được áp dụng, sự kiện nào chỉ lưu nhận, và sự kiện nào cần duyệt sửa.
5. Cách thông báo dữ liệu chưa đầy đủ cho người vận hành và hệ thống nhận sau.

Nếu nguồn có số thứ tự đáng tin cậy, có thể giữ sự kiện đến sớm trong vùng chờ cho tới khi đủ chuỗi. Nếu không có, dùng lịch sử, dấu thời gian, nguồn và đối soát theo quy trình đã thống nhất; không chỉ sắp xếp theo `received_at` hoặc thời gian trên một máy chưa được kiểm chứng.

### 7.3. Bảng xử lý ngoại lệ

| Tình huống | Xử lý vận hành mong muốn | Dấu vết cần giữ |
|---|---|---|
| Cùng mã sự kiện, cùng nội dung | Xác nhận đã xử lý, không tạo tác động lần hai | Lần nhận lại và kết quả xử lý trước |
| Cùng mã sự kiện, nội dung khác | Giữ mâu thuẫn, không tự ghi đè | Hai thông điệp, người xử lý, quyết định |
| Tiếp tục đến trước tạm dừng | Giữ chờ/đối soát theo hợp đồng tích hợp | Phiên bản đang có và phần bị thiếu |
| Hoàn thành cho sai mã lần | Không áp dụng vào mã gần giống; yêu cầu sửa có nguồn | Thông điệp gốc, lý do từ chối, tham chiếu sửa |
| Cập nhật bằng phiên bản cũ | Trả xung đột, yêu cầu đọc trạng thái mới | Phiên bản kỳ vọng và phiên bản hiện tại |
| Gửi mốc muộn sau khi chốt báo cáo | Kiểm tra và điều chỉnh theo chính sách kỳ đã chốt | Giá trị trước/sau và báo cáo bị ảnh hưởng |
| Tài khoản sai phạm vi đơn vị | Từ chối cập nhật | Chủ thể, phạm vi yêu cầu, kết quả kiểm tra quyền |

Thông điệp bị giữ chờ chưa phải sự kiện đã làm đổi trạng thái chính thức. Màn hình cần phân biệt hai lớp này để tránh một bên báo “đã hoàn thành”, bên kia vẫn chờ đối soát mà không ai biết.

## 8. Tách hoàn thành công việc khỏi kết quả và viện phí

### 8.1. Trạng thái kết quả

Một lần có thể hoàn thành theo xác nhận vận hành trong khi tài liệu kết quả đang chờ duyệt hoặc chưa được phép phát hành. Ngược lại, có tệp đính kèm nháp không đủ để đóng lần.

Nên hiển thị ba cột độc lập:

```text
Lần thực hiện: HOAN_THANH
Kết quả: CHO_DUYET, phiên bản KQ-GD-A1-v1
Tài chính: CHO_DANH_GIA_PHI
```

Đính chính kết quả tạo quan hệ phiên bản trước/sau và giữ ai duyệt, thời điểm, lý do, phạm vi phát hành lại. Không đặt lại giờ hoàn thành lần thực hiện thành giờ duyệt kết quả mới. Nếu bản sửa ảnh hưởng đến liên kết hoặc phí, tạo nhiệm vụ đối soát có người chịu trách nhiệm; không tự sửa tất cả các đối tượng chỉ bằng một cập nhật kết quả.

Quyền xem trạng thái tồn tại kết quả khác quyền xem nội dung, tải tệp hay phát hành cho người nhận. Thông báo điều phối chỉ cần thông tin tối thiểu để người nhận làm việc được giao.

### 8.2. Trạng thái tài chính

Sau khi một lần thay đổi trạng thái, hệ thống viện phí có thể nhận tín hiệu để **đánh giá** khoản phí theo quy tắc đã được duyệt. Tín hiệu hoàn thành không tự xác nhận quyền lợi bảo hiểm, tỷ lệ chi trả hoặc việc đã thu tiền.

FHIR R4 `ChargeItem` mô tả dữ liệu đầu vào phục vụ tính phí và phân bổ chi phí; nó không phải bản thân một giao dịch tiền đã thu/chuyển. Cách phân biệt này hữu ích khi thiết kế liên kết giữa thực hiện, đánh giá phí và dòng tiền. Xem [FHIR R4 ChargeItem](https://hl7.org/fhir/R4/chargeitem.html).

Đối với một lần kết thúc một phần, không mặc định “làm một nửa thì thu nửa giá”. Cần bảng quy tắc giả định hoặc quy tắc thực tế đã được duyệt, đơn vị tính, hiệu lực giá và phần trách nhiệm của từng bên. Nếu chưa rõ, giữ “chờ đánh giá”, không tự lập một khoản phải thu chắc chắn.

Khi hủy dịch vụ đã thu tiền, tối thiểu phải tách:

1. Trạng thái lần dịch vụ sau khi hủy/đóng một phần.
2. Quyết định giảm khoản phí, nếu có.
3. Chứng từ điều chỉnh liên quan tới hóa đơn/khoản đã ghi nhận.
4. Nghĩa vụ hoàn tiền được duyệt.
5. Giao dịch hoàn tiền đã thực sự thành công.

Không xóa khoản thu gốc và không đánh dấu “đã hoàn” chỉ vì yêu cầu hoàn tiền đã được gửi. Nếu có bên bảo hiểm hoặc tổ chức bảo lãnh, tách khoản phải trả, đã nhận và còn phải đối soát của bên đó khỏi dòng tiền người bệnh.

## 9. Ví dụ hoàn chỉnh: ba lần trong cùng lượt

### 9.1. Dữ kiện và quy tắc đã cho

Ngày học tập giả lập là **12/06/2026**, múi giờ `+07:00`. Không có dữ liệu người bệnh thật.

| Đối tượng | Mã và dữ kiện |
|---|---|
| Người bệnh/hồ sơ | `NB-GD-021` / `HS-GD-021` |
| Lịch chính | `LH-GD-051`, gắn đúng hồ sơ |
| Lịch trùng | `LH-GD-052`, được người có quyền xác minh là trùng của `LH-GD-051`; đóng lịch trùng với liên kết và lý do, không tạo lượt thứ hai |
| Lượt | `LT-GD-031`, tạo từ lịch chính |
| Dòng yêu cầu A | `YC-GD-801`, hai lần hợp lệ, mã lần `CV-GD-A1` và `CV-GD-A2` |
| Dòng yêu cầu B | `YC-GD-802`, một lần hợp lệ, mã lần `CV-GD-B1` |
| Giá mô phỏng | Mỗi lần A hoàn thành được chấp nhận tính 300.000 đồng; B theo kế hoạch 200.000 đồng |
| Tiền đã thu trước | Người bệnh nộp 800.000 đồng, chứng từ `THU-GD-01` |

Quy tắc tài chính riêng của ca, đã được phê duyệt trong tình huống học tập:

- A1 hoàn thành được chấp nhận tính 300.000 đồng.
- A2 đóng một phần thuộc trường hợp **không tính phí toàn lần** của quy tắc mô phỏng; không thu 50% và không có khoản phí phụ.
- B1 hủy khi chưa bắt đầu thì không tính phí.
- Sau đối soát, phần A1 được phân bổ đã duyệt: người bệnh 40%, bên bảo hiểm giả lập 60%. Không suy ra phân bổ này từ trạng thái thực hiện.
- Bên bảo hiểm chưa chuyển tiền tại thời điểm chốt ví dụ. Khoản hoàn người bệnh đã được duyệt và thực hiện thành công theo diễn biến bên dưới.

Không dùng tên A/B để suy đoán dịch vụ y tế cụ thể hoặc cách thực hiện. Chúng chỉ giúp theo dõi các đối tượng vận hành độc lập.

### 9.2. Diễn biến A1 và luồng nhận sự kiện

Nguồn xác nhận được phân quyền cho A1 phát hành bốn sự kiện theo thứ tự thực tế. Lỗi truyền làm sự kiện thứ hai đến muộn:

| Sự kiện | Phiên bản của riêng A1 | Hiệu lực thực tế | Nhận tại điều phối | Cách xử lý |
|---|---:|---|---|---|
| `EVT-GD-A1-01`, bắt đầu | 1 | 08:00 | 08:00:03 | Áp dụng: `DANG_LAM` |
| `EVT-GD-A1-02`, tạm dừng với lý do bàn giao ca hành chính | 2 | 08:10 | 08:40 | Bổ sung mắt xích còn thiếu sau kiểm tra |
| `EVT-GD-A1-03`, tiếp tục | 3 | 08:20 | 08:20:02 | Khi mới nhận: giữ chờ vì chưa có phiên bản 2 |
| `EVT-GD-A1-04`, hoàn thành theo xác nhận được phép | 4 | 08:35 | 08:35:02 | Khi mới nhận: giữ chờ vì chuỗi chưa đủ |
| Gửi lại `EVT-GD-A1-04`, cùng nội dung | 4 | 08:35 | 08:42 | Trả xác nhận đã xử lý, không tạo tác động mới |

Giả định hợp đồng tích hợp của ca cho phép giữ chờ khi thiếu phiên bản. Đến 08:41, sau kiểm tra nguồn, quyền và chuỗi sự kiện, hệ thống đã áp dụng phiên bản 2, 3 rồi 4 theo đúng thứ tự. Trạng thái A1 khi đó là `HOAN_THANH`, giờ hoàn thành thực tế vẫn là 08:35, không phải 08:41.

Tại 08:36, màn hình chưa được hiển thị A1 là hoàn thành chính thức: bản ghi chính thức mới đến phiên bản 1, đồng thời phải có nhãn **thiếu xác nhận trung gian; đã nhận sự kiện chờ đối soát**. Người điều phối biết dữ liệu có độ trễ, thay vì kết luận chắc chắn rằng đơn vị vẫn đang làm liên tục.

Sau đối soát, thời gian trôi qua của A1 là 35 phút, tạm dừng 10 phút, đang làm được ghi nhận 25 phút. Các chỉ tiêu dựa trên dữ liệu trước 08:41 cần được cập nhật theo chính sách báo cáo. Việc phát tín hiệu sang viện phí chỉ tạo một đánh giá phí cho A1; bản gửi lại lúc 08:42 không tạo thêm khoản 300.000 đồng.

### 9.3. Diễn biến A2 và B1

- **A2:** nhận xác nhận bắt đầu lúc 09:00. Đến 09:15, điều phối nhận quyết định đóng phần chưa hoàn tất đã được phê duyệt, với lý do hành chính “không bố trí được phần ca phục vụ còn lại theo kế hoạch”. Hồ sơ tiến độ nêu đã hoàn tất 1/2 bộ mục bàn giao hành chính. Con số này không mô tả phần trăm dịch vụ y tế. Hệ thống ghi `KET_THUC_MOT_PHAN`, giữ phạm vi chưa hoàn tất và người phụ trách đối soát. Không tự tạo A3.
- **B1:** chưa có xác nhận bắt đầu. Lúc 09:20, người có quyền chấp thuận hủy theo yêu cầu đã xác minh do thay đổi lịch cá nhân. Hệ thống ghi `HUY_CHUA_LAM`, giữ quyết định hủy và chuyển viện phí đánh giá khoản đã thu trước liên quan.

Đây là diễn biến giả định đã nhận xác nhận/đề nghị đúng thẩm quyền, không phải tiêu chí cho phép dừng hoặc hủy một hoạt động chuyên môn trong thực tế.

### 9.4. Kết quả, sửa kết quả và giới hạn truy cập

Đối với A1, tài liệu giả lập `KQ-GD-A1-v1` được ghi nhận bản nháp lúc 09:00, duyệt lúc 09:30 và phát hành lúc 09:40 cho đúng nhóm người nhận có quyền. A1 vẫn có mốc hoàn thành 08:35.

Ngày hôm sau, bản đính chính `KQ-GD-A1-v2` được duyệt theo quy trình riêng, liên kết tới v1 và lưu lý do hành chính “sửa thông tin trình bày đã xác minh”. Bản cũ được giữ trong lịch sử theo chính sách, không bị ghi đè mất dấu. Hệ thống lập nhiệm vụ kiểm tra ảnh hưởng tới phát hành và phí; với dữ kiện ca này, không có thay đổi số tiền. Không đặt lại A1 thành `DANG_LAM` chỉ vì có tài liệu v2.

Người điều phối chỉ được xem mã bản, trạng thái phát hành và nhiệm vụ liên quan theo quyền được cấp. Họ không mặc nhiên có quyền đọc nội dung kết quả hoặc gửi lại cho bất kỳ người yêu cầu nào. A2 và B1 không được tạo một kết quả “hoàn chỉnh” giả chỉ để vượt điều kiện đóng màn hình.

### 9.5. Đối soát khoản phí và dòng tiền

| Lần | Trạng thái thực hiện cuối | Phí theo quy tắc mô phỏng | Người bệnh chịu | Bảo hiểm giả lập chịu |
|---|---|---:|---:|---:|
| A1 | `HOAN_THANH` | 300.000 | 120.000 | 180.000 |
| A2 | `KET_THUC_MOT_PHAN` | 0 | 0 | 0 |
| B1 | `HUY_CHUA_LAM` | 0 | 0 | 0 |
| **Tổng** | Giữ trạng thái riêng từng lần | **300.000** | **120.000** | **180.000** |

Tổng kế hoạch ban đầu là `2 × 300.000 + 200.000 = 800.000` đồng. Tổng phí được chấp nhận sau đối soát là 300.000 đồng. Chênh lệch phí so với kế hoạch là 500.000 đồng, nhưng **số hoàn người bệnh là 680.000 đồng**, vì trong 300.000 đồng cuối cùng có 180.000 đồng thuộc khoản phải thu bên bảo hiểm giả lập.

```text
Tiền người bệnh đã nộp                   800.000
Trừ nghĩa vụ cuối của người bệnh          120.000
Tiền hoàn người bệnh được duyệt           680.000

Tiền thuần còn giữ từ người bệnh          120.000
Khoản phải thu bên bảo hiểm               180.000
Tổng nguồn bù khoản phí cuối              300.000
```

Giả định yêu cầu hoàn `HT-GD-01` được duyệt lúc 10:00 và giao dịch hoàn `GD-HT-01` thành công lúc 10:10, cùng ngày. Trước 10:10, trạng thái chỉ là “chờ hoàn”, chưa phải “đã hoàn”. Sau 10:10:

- Đã thu gộp từ người bệnh: 800.000 đồng.
- Đã hoàn thực tế: 680.000 đồng.
- Tiền thuần: 120.000 đồng.
- Bảo hiểm giả lập đã trả: 0 đồng; còn phải thu: 180.000 đồng.
- Tổng phí cuối: 300.000 đồng; không ghi nhận “đã thu đủ” tại thời điểm này.

Chứng từ thu gốc, điều chỉnh phí/phân bổ, phê duyệt hoàn và giao dịch hoàn cần liên kết với nhau. Hoàn tiền không sửa ngược A1 thành hủy; A2 đóng một phần không tự xóa chứng từ thu.

### 9.6. Sản phẩm bàn giao và phân tích thiết kế

Bản chốt điều phối tại **10:10 ngày 12/06/2026**, sau khi sự kiện và giao dịch của ca đã được đối soát, có thể bàn giao như sau. Đây là mẫu đầu ra nội bộ, không phải bản ghi FHIR:

| Hạng mục bàn giao | Giá trị đã kiểm chứng | Phần còn phải theo dõi |
|---|---|---|
| Liên kết hồ sơ/lịch/lượt | HS-GD-021 → LH-GD-051 → LT-GD-031; LH-GD-052 đóng trùng có tham chiếu | Không tạo thêm lượt hoặc khoản thu do lịch trùng |
| Trạng thái riêng từng lần | A1 hoàn thành, A2 kết thúc một phần, B1 hủy chưa làm | A2 giữ phần chưa hoàn tất, quyết định đóng và đầu mối đối soát; không có A3 tự sinh |
| Mốc A1 | Hoàn thành thực tế 08:35; áp dụng chuỗi đầy đủ đến 08:41; đang làm được ghi nhận 25 phút | Các báo cáo từng chốt trước 08:41 đi theo chính sách điều chỉnh |
| Hồ sơ kết quả A1 | KQ-GD-A1-v1 đã duyệt và phát hành 09:40 cho đúng nhóm được quyền | Bản v2 chỉ phát sinh ngày hôm sau theo luồng đính chính; không xuất hiện trước trong bản chốt này |
| Phí và dòng tiền | Phí cuối 300.000; người bệnh 120.000; bảo hiểm giả lập 180.000; đã thu 800.000, đã hoàn 680.000, tiền thuần 120.000 đồng | Bảo hiểm đã trả 0, còn phải thu 180.000 đồng; không ghi đã thu đủ |
| Bằng chứng và bàn giao | Liên kết chuỗi sự kiện A1, quyết định A2/B1, THU-GD-01, HT-GD-01, GD-HT-01 và quyết định phân bổ | Đầu mối phụ trách kết quả, điều chỉnh báo cáo và khoản bảo hiểm phải còn được phân công dù đóng hàng đợi thực hiện |

Bốn điểm thiết kế giải thích vì sao đầu ra cần tách như trên:

1. **Định danh theo lần:** A1 và A2 cùng YC-GD-801 nhưng có kết cục khác nhau; dùng một cờ cho yêu cầu sẽ làm mất phần chưa hoàn tất của A2. Vì vậy, nhãn tổng hợp chỉ đọc từ các lần, không thay thế bản ghi gốc.
2. **Tách thời điểm thực tế và áp dụng:** giữ 08:35 giúp báo cáo đúng thời lượng; giữ 08:41 giải thích vì sao tại 08:36 màn hình chưa thể xác nhận hoàn thành. Vùng chờ phiên bản là nhánh ngoại lệ có chủ sở hữu, không phải lịch sử đã áp dụng.
3. **Đóng một phần không tự tạo công nợ:** A2 có tiến độ hành chính nhưng phí 0 là do quy tắc giả lập được duyệt. Không suy ra giá 150.000 đồng từ 1/2 bộ mục bàn giao, cũng không sửa thành hủy chưa làm để làm sạch dữ liệu.
4. **Tách tiền và kết quả khỏi thực hiện:** người bệnh đã được hoàn tiền thành công không có nghĩa bên bảo hiểm đã trả; kết quả v2 ngày sau không đổi A1 thành đang làm. Các hàng đợi tài chính, kết quả và sửa sai giữ đầu mối riêng để việc đóng một hàng đợi không xóa tồn đọng ở hàng đợi khác.

Nếu GD-HT-01 trả lỗi thay vì thành công, nhánh biên chỉ đổi trạng thái hoàn tiền thành “chờ xử lý hoàn”: tiền thực còn giữ vẫn 800.000 đồng, nghĩa vụ hoàn là 680.000 đồng. Không nhân đôi lệnh hoàn, không giảm số tiền thực giữ trước bằng chứng thành công, không đảo trạng thái A1/A2/B1. Người phụ trách hoàn đối soát theo mã giao dịch trước khi thử lại theo quy trình.

## 10. Từ bài học sang yêu cầu sản phẩm

### 10.1. Các câu hỏi phải chốt với cơ sở

1. Đơn vị nào phát hành xác nhận cho từng loại việc/lần? Hệ thống nào giữ bản chính?
2. “Bắt đầu” và “hoàn thành” trên màn hình đang chỉ công việc điều phối hay xác nhận khác? Nếu là xác nhận thuộc thẩm quyền chuyên môn, hệ thống nhận bằng chứng từ đâu?
3. Một yêu cầu được phân thành bao nhiêu lần và ai có quyền tăng/giảm phạm vi? Tiếp tục sau tạm dừng có giữ nguyên mã lần không?
4. Danh mục lý do hành chính nào được từng vai trò xem và dùng? Nội dung nào không được đưa lên hàng đợi chung?
5. Khi chuyển đơn vị hoặc đổi ca, ai nhận các lần đang tạm dừng?
6. Mốc thời gian nào được nhập hồi tố? Ai duyệt sửa và báo cáo nào phải điều chỉnh?
7. Bộ quy tắc phí nào xử lý trường hợp làm một phần, hủy sau thu tiền hoặc yêu cầu bảo hiểm chưa được xác nhận?
8. Điều kiện đóng lượt tổng thể là gì khi vẫn có kết quả chờ phát hành, hoàn tiền chờ thực hiện hoặc khoản bảo hiểm chưa trả? Các tồn đọng được giao sang hàng đợi nào?

Câu hỏi cuối là quyết định vận hành riêng của cơ sở. Không mặc định mọi lượt phải mở cho đến khi bảo hiểm chuyển tiền; cũng không để đóng lượt làm mất các nhiệm vụ tài chính còn tồn.

### 10.2. Tiêu chí nghiệm thu vận hành minh họa

| Dữ kiện kiểm thử | Kết quả mong đợi |
|---|---|
| Check-in thành công nhưng chưa có xác nhận cho A1 | A1 vẫn `CHO`; có mốc tiếp nhận riêng |
| Tiếp tục A1 sau tạm dừng | Giữ mã A1, thêm đoạn hoạt động; không tăng số lần |
| A1 hoàn thành, A2 tạm dừng | Hiển thị đúng hai trạng thái; không hoàn thành toàn bộ yêu cầu |
| Gửi lại sự kiện hoàn thành A1 giống hệt | Không thêm phí, không thêm lần thực hiện, không phát thông báo nghiệp vụ lặp |
| Nhận phiên bản 3 khi mới có phiên bản 1 | Hiển thị sự kiện chờ và phần thiếu theo thỏa thuận; không âm thầm bỏ qua |
| Người đơn vị B xác nhận hoàn thành lần thuộc đơn vị A mà không có ủy quyền | Từ chối; giữ dấu vết kiểm tra quyền |
| A2 kết thúc một phần với quy tắc ca giả lập | Giữ phần đã ghi nhận và phần chưa hoàn tất; phí 0 theo đúng phiên bản quy tắc |
| Có bản kết quả v2 | Giữ liên kết v1/v2; không đổi giờ hoàn thành A1 |
| Hoàn tiền đã duyệt nhưng giao dịch trả tiền lỗi | Giữ “chờ xử lý hoàn”; không ghi đã hoàn hoặc sửa lịch sử dịch vụ |
| Hai lịch trùng được xác minh | Đóng lịch trùng có liên kết; không nhân đôi lượt, lần hoặc khoản thu |

Các tiêu chí kiểm thử chỉ kiểm soát dữ liệu, quyền và luồng vận hành. Chúng không được dùng để đánh giá một dịch vụ y tế đã đủ điều kiện chuyên môn để bắt đầu hay kết thúc.

## 11. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa thiết kế |
|---|---|---|
| Một cờ `done` cho cả lượt | Không biết việc nào còn dang dở | Trạng thái theo mã việc/lần; nhãn tổng hợp có quy tắc riêng |
| Dùng giờ hẹn làm giờ bắt đầu | Sai báo cáo chờ và thời lượng | Tách dự kiến, thực tế, ghi nhận và tiếp nhận sự kiện |
| Mọi lần tạm dừng đều tạo lần mới | Đếm thừa dịch vụ và nguy cơ thu lặp | Giữ mã lần, thêm đoạn hoạt động |
| Đã làm một phần thì ghi hoàn thành | Mất phần chưa hoàn tất | Tiến độ riêng; trạng thái đóng một phần và trách nhiệm tiếp theo |
| Cứ sự kiện nhận sau là đúng hơn | Lịch sử và trạng thái bị đảo | Kiểm soát nguồn, phiên bản, thời điểm hiệu lực và luồng sửa sai |
| Sửa giờ bằng ghi đè | Không giải thích được thay đổi báo cáo | Bản sửa có trước/sau, lý do, quyền và đánh giá ảnh hưởng |
| Hoàn thành đồng nghĩa có kết quả đã duyệt | Phát hành sai hoặc đóng việc khi chưa rõ phạm vi | Tách trạng thái thực hiện, duyệt và phát hành |
| Hoàn thành đồng nghĩa đủ điều kiện bảo hiểm | Khoản phải thu không có căn cứ | Phân bổ theo quyết định/quy tắc tài chính được duyệt |
| Hủy sau thu tiền bằng xóa khoản thu | Mất lịch sử và không chứng minh được hoàn tiền | Điều chỉnh có chứng từ; lưu riêng nghĩa vụ hoàn và giao dịch hoàn |
| Bảng điều phối hiển thị mọi lý do chi tiết | Người không cần biết vẫn xem được dữ liệu nhạy cảm | Mã hành chính và nội dung tối thiểu theo vai trò |

## 12. Bài thực hành

Bốn bài sau là **bốn ca độc lập**, không cộng dồn mã, tiền hoặc tiến độ. Mọi hành động chuyên môn, nếu có, chỉ được coi là xác nhận đầu vào từ đúng nguồn; bài tập không đặt tiêu chí chuyên môn để bắt đầu hay kết thúc dịch vụ. Chỉ mở đáp án sau khi đã lập sản phẩm của mình.

### Bài 1. Tách đối tượng và thời lượng

**Đầu vào:** ca giả lập ngày 15/06/2026, múi giờ +07:00, có hồ sơ HS-TD-01, lịch LH-TD-01 và lượt LT-TD-01; yêu cầu YC-TD-01 có hai lần TD1, TD2. Check-in lúc 07:30. Nguồn được phân quyền xác nhận TD1 bắt đầu 07:40, tạm dừng 07:50, tiếp tục 08:00 và hoàn thành 08:20. Tất cả sự kiện đã đối soát, nhận đúng thứ tự. TD2 chưa có xác nhận bắt đầu. Tại 08:25, kết quả TD1 có bản nháp nhưng chưa duyệt; chưa có quyết định phí/phân bổ.

**Đầu ra cần nộp:** bảng tối thiểu bảy dòng tách lịch, lượt, yêu cầu, TD1, TD2, kết quả và tài chính; tính ba loại thời lượng của TD1. Với trạng thái tổng hợp chưa có quy tắc, ghi rõ “chưa đủ cơ sở kết luận”, không tự đóng toàn lượt hoặc tự tính phí.

### Bài 2. Chuỗi đến muộn và khóa sự kiện mâu thuẫn

**Đầu vào:** ca độc lập CV-TD-02 bắt đầu ở CHO. Nguồn NG-TD-02 đã được cấp quyền. Theo hợp đồng giả lập, mỗi lần có chuỗi phiên bản liên tiếp; thiếu phiên bản phải giữ chờ. Ngày 16/06/2026, +07:00:

| Thông điệp nhận | Phiên bản | Thời điểm hiệu lực | Thời điểm nhận | Nội dung |
|---|---:|---|---|---|
| E-TD-21 | 1 | 09:00 | 09:00:02 | Bắt đầu |
| E-TD-23 | 3 | 09:20 | 09:20:02 | Tiếp tục |
| E-TD-24 | 4 | 09:35 | 09:35:02 | Hoàn thành |
| E-TD-22 | 2 | 09:10 | 09:40:00 | Tạm dừng |
| E-TD-24, bản gửi lại | 4 | 09:35 | 09:42:00 | Giống hoàn toàn bản đã nhận |
| E-TD-24, bản mâu thuẫn | 4 | 09:33 | 09:43:00 | Đổi giờ hoàn thành, không có yêu cầu sửa sai |

Giả định sau khi nhận E-TD-22, đơn vị đối soát xác minh đủ nguồn, quyền và chuỗi, áp dụng phiên bản 2–4 lúc 09:41.

**Đầu ra cần nộp:** lập sổ xử lý sáu dòng cho biết áp dụng/giữ chờ/xác nhận đã xử lý/giữ mâu thuẫn; chốt trạng thái chính thức và nhãn chất lượng dữ liệu lúc 09:36, 09:41 và 09:43. Nêu giờ hoàn thành được giữ và số lần phát tín hiệu đánh giá phí do sự kiện hoàn thành này.

### Bài 3. Quyền cập nhật và đóng một phần

**Đầu vào:** CV-TD-03 thuộc đơn vị A, đang TAM_DUNG, phiên bản 5. Hồ sơ tiến độ xác nhận 1/3 bộ mục bàn giao hành chính, không phải 1/3 dịch vụ y tế. NV-B chỉ có quyền xem và quyền ghi nhận cho đơn vị B, không có ủy quyền tại A; NV-B gửi hoàn thành với phiên bản kỳ vọng 5. Sau đó NV-A, được phân quyền A, gửi cùng thao tác nhưng vẫn thiếu xác nhận hoàn thành từ nguồn có thẩm quyền. Cuối cùng người duyệt đúng phạm vi ban hành quyết định QD-TD-03 đóng phần còn lại, và người được phép ghi nhận tại A gửi sự kiện đóng một phần dựa trên phiên bản 5. Trong ca giả lập này, phần phí cho đóng một phần chưa có quy tắc được duyệt.

**Đầu ra cần nộp:** bảng ba đề nghị gồm quyết định xử lý, lý do, bằng chứng/quyền cần giữ; thiết kế tối thiểu năm trường để mô tả bản ghi đóng một phần. Nêu trạng thái cuối, đầu mối cần phân công và trạng thái phí; không tự tạo lần mới hoặc đặt mức phí theo 1/3 tiến độ hành chính.

### Bài 4. Tổng hợp trạng thái, kết quả và hoàn tiền

**Đầu vào**

Một lượt giả lập `LT-LT-401` có một yêu cầu gồm hai lần C1 và C2, mỗi lần theo kế hoạch 240.000 đồng. Người bệnh đã nộp 480.000 đồng. Dữ kiện sau đây là xác nhận vận hành từ đúng nguồn có quyền, không mô tả nội dung chuyên môn:

- C1 bắt đầu lúc 13:00, tạm dừng 13:12, tiếp tục 13:22 và hoàn thành 13:40. Chuỗi sự kiện đã được đối soát đầy đủ.
- C2 chưa bắt đầu và được hủy hợp lệ lúc 13:30.
- Nguồn gửi lại đúng sự kiện hoàn thành C1 hai lần với cùng mã và nội dung.
- Tại 13:45, kết quả C1 đang chờ duyệt.
- Quy tắc giả lập: C1 tính đủ 240.000 đồng; C2 không tính phí. Đã có phân bổ được duyệt, người bệnh chịu 25%, tổ chức bảo lãnh giả lập chịu 75%. Tổ chức chưa trả tiền.
- Yêu cầu hoàn tiền cho người bệnh đã được duyệt nhưng chưa có giao dịch hoàn thành công.

**Đầu ra cần nộp**

1. Lập bảng tách trạng thái C1, C2, kết quả, khoản phí và hoàn tiền tại 13:45.
2. Tính thời gian trôi qua, tạm dừng và đang làm được ghi nhận của C1.
3. Tính phí cuối, phần của từng bên và khoản phải hoàn người bệnh.
4. Nêu tác động được phép của hai lần gửi lại sự kiện hoàn thành.
5. Chọn thông tin tối thiểu người điều phối cần xem để xử lý tồn đọng, không mở rộng quyền xem nội dung kết quả.

## 13. Câu hỏi tự kiểm tra

1. Vì sao giờ hẹn, giờ xảy ra, giờ nhận và giờ áp dụng không được gộp thành một trường “thời gian dịch vụ”?
2. Mã nội bộ KET_THUC_MOT_PHAN có thể tự đổi thành một mã FHIR TaskStatus mới tên partial-completed không? Cần thống nhất những gì với bên nhận?
3. Điều gì xảy ra nếu một lần đang tạm dừng không còn người hoặc đơn vị nhận trách nhiệm sau khi đổi ca?
4. Vì sao một lần tiếp tục, một lần thử và một lần thực hiện hợp lệ không được dùng chung ý nghĩa khi đếm số lượng và đối chiếu phí?
5. Nếu hai người cùng mở phiên bản 6 rồi lần lượt gửi cập nhật, vì sao cần kiểm tra phiên bản ở lúc xử lý dù cả hai đều có quyền?
6. Nhật ký ghi hai lần nhận cùng một thông điệp có mâu thuẫn với nguyên tắc không nhân đôi nghiệp vụ không? Ai được xem nhật ký và nội dung kết quả?

## 14. Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

### Bài 1

| Đối tượng | Kết luận lúc 08:25 |
|---|---|
| Lịch LH-TD-01 | Là kế hoạch liên kết; không dùng giờ lịch làm mốc bắt đầu TD1 |
| Lượt LT-TD-01 | Có tiếp nhận lúc 07:30; chưa đủ cơ sở đóng toàn lượt vì thiếu quy tắc và TD2 chưa bắt đầu |
| Yêu cầu YC-TD-01 | Giữ hai lần; không coi hoàn thành toàn yêu cầu chỉ từ TD1 |
| TD1 | HOAN_THANH theo xác nhận đúng nguồn, mốc thực tế 08:20 |
| TD2 | CHO vì chưa có xác nhận bắt đầu; không đổi thành TAM_DUNG |
| Kết quả TD1 | Bản nháp chưa duyệt, không được coi đã phát hành |
| Tài chính | Chưa có quyết định phí/phân bổ; không suy ra đã thu hoặc được bảo hiểm chi trả |

Thời gian trôi qua là 40 phút (07:40–08:20), tạm dừng 10 phút (07:50–08:00), đang làm được ghi nhận 30 phút (10 + 20). Không cộng 10 phút từ check-in đến bắt đầu, vì đó không phải đoạn đang làm của TD1.

### Bài 2

| Thông điệp | Xử lý |
|---|---|
| E-TD-21 | Áp dụng phiên bản 1: DANG_LAM |
| E-TD-23 | Giữ chờ vì thiếu phiên bản 2; không tự tạo mốc tạm dừng |
| E-TD-24 ban đầu | Giữ chờ vì chuỗi chưa đủ; chưa phát tác động hoàn thành chính thức |
| E-TD-22 | Đối soát, sau đó áp dụng 2, 3, 4 theo thứ tự lúc 09:41 |
| E-TD-24 giống hệt | Trả kết quả đã xử lý, chỉ lưu lần nhận lại; không tạo tác động nghiệp vụ lần hai |
| E-TD-24 mâu thuẫn | Giữ cả thông điệp và chuyển xử lý sửa sai; không ghi đè 09:35 thành 09:33 |

Lúc 09:36, trạng thái chính thức vẫn DANG_LAM ở phiên bản 1 nhưng phải gắn nhãn thiếu phiên bản 2, có sự kiện chờ đối soát; không kết luận hoạt động đã diễn ra liên tục. Lúc 09:41 là HOAN_THANH ở phiên bản 4, giờ thực tế 09:35. Lúc 09:43 vẫn HOAN_THANH với giờ 09:35, kèm mâu thuẫn đang xử lý. Sự kiện hoàn thành hợp lệ tạo một tác động đánh giá phí duy nhất; việc đánh giá đó không tự chứng minh có khoản phí hoặc đã thu tiền.

### Bài 3

| Đề nghị | Quyết định và lý do | Dấu vết |
|---|---|---|
| NV-B hoàn thành | Từ chối vì ngoài phạm vi đơn vị, dù có quyền xem | Chủ thể, đơn vị, mã lần, phiên bản, kết quả kiểm tra quyền |
| NV-A hoàn thành khi thiếu xác nhận | Không chuyển trạng thái vì quyền thao tác chưa thay thế bằng chứng đúng nguồn | Đề nghị, bằng chứng thiếu, người phụ trách bổ sung; vẫn giữ phiên bản 5 |
| Đóng một phần theo QD-TD-03 | Áp dụng nếu kiểm tra lại quyền và phiên bản 5 còn khớp; tạo phiên bản kế tiếp | Quyết định, người duyệt/ghi nhận, mốc hiệu lực và lịch sử trước/sau |

Bản ghi cần ít nhất: mã lần và yêu cầu liên kết; phạm vi ban đầu; phần đã xác nhận và phần chưa hoàn tất; lý do/tham chiếu QD-TD-03; người/đơn vị nhận xử lý tiếp; nguồn và các mốc thời gian. Trạng thái cuối là KET_THUC_MOT_PHAN, không phải HOAN_THANH hay HUY_CHUA_LAM. Giao đầu mối đối soát phạm vi và bộ phận viện phí đánh giá; phí giữ CHO_DANH_GIA_PHI vì chưa có quy tắc được duyệt. Không coi 1/3 bộ mục hành chính là 1/3 giá.

### Bài 4

1. C1 là HOAN_THANH, C2 là HUY_CHUA_LAM; kết quả C1 vẫn chờ duyệt. Phí cuối đã xác định 240.000 đồng; hoàn tiền ở trạng thái chờ hoàn. Không suy ra toàn lượt đã hoàn thành nếu chưa có quy tắc đóng lượt, vì mỗi đối tượng có vòng đời riêng.
2. C1 trôi qua 40 phút; tạm dừng 10 phút; đang làm được ghi nhận 30 phút. Khoảng 13:12–13:22 được trừ khỏi thời gian đang làm, không tự biến thành một lần mới.
3. Phí cuối 240.000 đồng; người bệnh chịu 60.000 đồng, tổ chức bảo lãnh chịu 180.000 đồng. Khoản phải hoàn là 480.000 − 60.000 = 420.000 đồng. Chưa có giao dịch hoàn thành công nên tiền thực tế còn giữ vẫn 480.000 đồng, kèm nghĩa vụ hoàn 420.000 đồng; chưa được trình bày tiền thuần sau hoàn 60.000 đồng như đã xảy ra. Tổ chức chưa trả tiền nên còn phải thu 180.000 đồng, không ghi đã thu đủ.
4. Hai lần gửi lại cùng mã và nội dung chỉ nhận xác nhận đã xử lý, không tăng số lần, thêm phí hay thông báo nghiệp vụ. Có thể lưu riêng dấu vết lần nhận lại, vì truy vết đường truyền không đồng nghĩa thực hiện thêm dịch vụ.
5. Điều phối cần thấy mã và trạng thái kết quả, đầu mối chờ duyệt, mã yêu cầu hoàn và đơn vị phụ trách. Những thông tin này đủ để chuyển đúng việc; không mặc nhiên cần quyền đọc, tải hoặc phát hành nội dung kết quả.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. Các trường trả lời các câu hỏi khác nhau: kế hoạch, sự kiện thực tế, độ trễ nhận và thời điểm được áp dụng. Gộp chúng làm sai thời gian chờ, thời lượng và không giải thích được vì sao báo cáo chốt trước/sau đối soát khác nhau.
2. Không. TaskStatus là bộ mã chuẩn cần tuân theo phiên bản/hồ sơ tích hợp đã chốt; mã nội bộ không tự trở thành mã chuẩn. Hai bên phải thống nhất trạng thái đích, biểu diễn phần đã/chưa hoàn tất, lý do, liên kết và cách giữ nguyên ý nghĩa khi ánh xạ.
3. Việc dễ rơi khỏi hàng đợi mà không ai chịu trách nhiệm theo dõi. Cần bàn giao có người/đơn vị nhận và mốc chuyển trách nhiệm, giữ cảnh báo tồn; hết ca của một cá nhân không đóng lần hay xóa khoảng tạm dừng.
4. Tiếp tục chỉ mở đoạn hoạt động trong cùng lần; lần thử lưu nỗ lực xử lý; lần hợp lệ nằm trong phạm vi yêu cầu được phép. Dùng chung ý nghĩa sẽ đếm thừa số lượng hoặc tạo phí khi chưa có căn cứ.
5. Người gửi sau có thể đang quyết định từ dữ liệu đã cũ, dù đủ quyền. Kiểm tra phiên bản kỳ vọng lúc xử lý giúp từ chối xung đột, giữ cập nhật mới nhất và buộc người sau đọc lại trước khi đề nghị thay đổi, thay vì ghi đè âm thầm.
6. Không mâu thuẫn: hai lần nhận có thể là hai dòng nhật ký nhưng chỉ một sự kiện nghiệp vụ được áp dụng và một tác động tài chính hợp lệ. Quyền xem nhật ký an toàn, trạng thái kết quả và nội dung/phát hành kết quả phải được cấp riêng theo phạm vi; quyền điều phối không tự mở tất cả các quyền đó.

</details>

## 15. Checklist nghiệm thu

- [ ] Mỗi trạng thái truy ra đúng hồ sơ, lượt, dòng yêu cầu và mã việc/lần; hai lần hợp lệ cùng ngày không bị gộp.
- [ ] Check-in, giờ hẹn, thu tiền và bản kết quả nháp không tự kích hoạt bắt đầu hoặc hoàn thành.
- [ ] Chuyển trạng thái kiểm tra nguồn xác nhận, vai trò, phạm vi đơn vị và phiên bản kỳ vọng tại thời điểm xử lý.
- [ ] Mốc thực tế, ghi nhận, nhận và áp dụng có múi giờ; không dùng giờ nhận thay giờ hoàn thành thực tế.
- [ ] Tiếp tục sau tạm dừng giữ mã lần và tạo đoạn hoạt động; dữ liệu thiếu/chồng lấn được đánh dấu thay vì tính thời lượng chắc chắn.
- [ ] Một lần tạm dừng luôn có đầu mối nhận bàn giao và không biến mất khi đổi ca.
- [ ] Sự kiện cùng khóa/cùng nội dung không tạo thêm lần, phí hay thông báo nghiệp vụ; bản khác nội dung đi vào hàng đợi mâu thuẫn.
- [ ] Chuỗi thiếu phiên bản có nhãn chờ đối soát và người phụ trách; bổ sung đến muộn không tự đảo trạng thái đã đóng.
- [ ] Đóng một phần giữ phạm vi đã/chưa hoàn tất và quyết định đúng quyền; không dùng phần trăm giấy tờ để suy ra giá.
- [ ] Kết quả đính chính giữ phiên bản và quyền phát hành riêng, không ghi đè lịch sử hoặc đổi giờ hoàn thành lần.
- [ ] Đối soát tách phí cuối, phần từng bên, đã thu, đã hoàn và còn phải thu; chỉ ghi đã hoàn khi có giao dịch thành công.
- [ ] Ca nghiệm thu chỉ dùng dữ liệu giả lập, mã nội bộ không được gán là mã HL7 chuẩn; không có tiêu chí hoặc hướng dẫn lâm sàng.

## 16. Kết luận

Theo dõi bắt đầu, tạm dừng và hoàn thành có giá trị khi mỗi trạng thái gắn đúng việc/lần, có mốc thời gian, nguồn xác nhận và trách nhiệm rõ ràng. Lịch, lượt, yêu cầu, lần thực hiện, kết quả và viện phí liên kết với nhau nhưng giữ ý nghĩa và quyền riêng. Làm một phần, sự kiện lặp, dữ liệu đến muộn và sửa sai phải để lại lịch sử, không được xử lý bằng cách xóa dấu vết hoặc ép mọi đối tượng về cùng một trạng thái “xong”.

## 17. Tài liệu tham khảo

Các liên kết dưới đây là bản HL7 FHIR R4 v4.0.1, dùng để tra mô hình dữ liệu và thuật ngữ. Quy tắc chuyển trạng thái, chờ phiên bản và số tiền trong ca là thiết kế nội bộ giả lập của bài, không phải yêu cầu lâm sàng, chính sách giá hoặc quy định bảo hiểm do FHIR ban hành.

1. [HL7 FHIR R4: Task](https://hl7.org/fhir/R4/task.html): tra phạm vi theo dõi công việc, trạng thái và quan hệ với yêu cầu/đầu ra; dùng để phân biệt điều phối với các hồ sơ liên quan ở mục 3.3.
2. [HL7 FHIR R4: TaskStatus](https://hl7.org/fhir/R4/valueset-task-status.html): tra ý nghĩa các mã, đặc biệt in-progress, on-hold, completed và entered-in-error; đối chiếu để không tự nhận mã đóng một phần nội bộ là mã chuẩn.
3. [HL7 FHIR R4: ChargeItem](https://hl7.org/fhir/R4/chargeitem.html): tra dữ liệu phục vụ tính phí và ranh giới với giao dịch tài chính; hỗ trợ việc tách đánh giá phí, phân bổ và tiền thực thu/hoàn ở mục 8.2.
4. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tra nhật ký an toàn, chủ thể, thời điểm và kết quả sự kiện; tham khảo khi phân biệt dấu vết nhận thông điệp với tác động nghiệp vụ ở mục 7.1.
