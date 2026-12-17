# Xác minh người được bảo hiểm với hồ sơ người bệnh

> **Trọng tâm bài học:** Kiểm tra một liên kết tham chiếu đã được phê duyệt bằng đúng phạm vi, vai trò và phiên bản đầu vào của bộ dữ liệu giả lập. **Nguyên tắc cốt lõi:** Khi thiếu căn cứ hoặc đầu vào thay đổi, chuyển rà soát có phân quyền và giữ lịch sử; trạng thái liên kết không tự xác nhận quyền lợi, quyền truy cập hay số tiền các bên phải thanh toán.

## Mục tiêu học tập

- Phân biệt hồ sơ người bệnh, người được bảo hiểm, người tham gia hợp đồng và chủ hợp đồng trong mô hình giả lập.
- Mô tả một liên kết có nguồn gốc, phiên bản, người phê duyệt và trạng thái rõ ràng.
- Phân loại ít nhất bốn ngoại lệ: thiếu quyết định, tham chiếu mơ hồ, phiên bản thay đổi và quyền truy cập không phù hợp.
- Viết tiêu chí chấp nhận để kiểm chứng lịch sử còn truy hồi được khi liên kết bị thay thế hoặc thu hồi.
- Chỉ ra các đối tượng không được tự động thay đổi khi liên kết bảo hiểm được cập nhật, gồm lịch hẹn, lượt khám, chỉ định, kết quả và bản phân bổ viện phí.

> **Phạm vi bài học:** Phân tích liên kết giữa các bản ghi người được bảo hiểm và hồ sơ người bệnh **giả lập, đã được bộ dữ liệu học tập xác nhận trước**. Từ “xác minh” trong bài chỉ việc kiểm tra liên kết tham chiếu, phiên bản và quyết định phê duyệt đi kèm. Bài không hướng dẫn xác thực danh tính ngoài đời, thu thập giấy tờ, suy đoán danh tính từ thông tin cá nhân, xác định đủ điều kiện bảo hiểm, lập yêu cầu thanh toán hay thực hiện giao dịch. Mọi trường hợp chưa rõ đều chuyển người có thẩm quyền rà soát theo quy trình của cơ sở. Không sử dụng dữ liệu người bệnh thật.

## 1. Mục đích nghiệp vụ của liên kết

Trong vận hành cơ sở y tế, hồ sơ người bệnh có thể được tham chiếu từ lịch hẹn, lượt khám, chỉ định dịch vụ, kết quả và phần theo dõi viện phí. Bản ghi bảo hiểm có một vai trò khác: mô tả quan hệ của người được bảo hiểm với một bản ghi bảo hiểm cụ thể. Nếu nối sai hai phía, thông tin hành chính có thể xuất hiện ở sai lượt khám, bị chuyển sang sai hàng đợi hoặc làm cho bản tổng hợp trách nhiệm chi trả sử dụng nhầm đầu vào.

Bài này tập trung vào câu hỏi: **“Liên kết đang dùng có dựa trên quyết định được phép sử dụng, đúng đối tượng tham chiếu, đúng phiên bản và còn phù hợp với ngữ cảnh xử lý không?”** Câu hỏi “người này được hưởng gì, bên nào phải thanh toán theo quy định thực tế” nằm ngoài bài.

Kiến thức BA cơ bản đã có ở BUSINESS_ANALYSIS. Ở đây chỉ trình bày những quyết định đặc thù của vận hành y tế và điểm bàn giao giữa các nhóm nghiệp vụ.

## 2. Phân biệt đúng các đối tượng trước khi nối

### 2.1. Vai trò liên quan đến bảo hiểm

HL7 FHIR R4 phân biệt `Coverage.beneficiary`, `subscriber` và `policyHolder`. `beneficiary` tham chiếu người được bảo hiểm dưới dạng Patient; hai vai trò còn lại có ý nghĩa và kiểu đối tượng được phép tham chiếu riêng. Vì vậy không được lấy tham chiếu người tham gia hợp đồng hoặc chủ hợp đồng thay cho người được bảo hiểm. Đây là ý nghĩa mô hình, không phải quy trình chứng minh danh tính hay quyết định quyền lợi. [Nguồn: HL7 FHIR R4 Coverage](https://hl7.org/fhir/R4/coverage.html).

| Đối tượng trong bài | Ý nghĩa | Điều không được suy ra |
|---|---|---|
| Hồ sơ người bệnh | Bản ghi hành chính do cơ sở quản lý, có mã và phiên bản riêng | Một hồ sơ đồng nghĩa với một hợp đồng hoặc một lần sử dụng dịch vụ |
| Bản ghi người được bảo hiểm | Vai trò thụ hưởng được bộ dữ liệu giả lập khai báo trước | Người được bảo hiểm luôn là người tham gia hoặc chủ hợp đồng |
| Người tham gia hợp đồng | Vai trò riêng trong dữ liệu hợp đồng giả lập | Tham chiếu của vai trò này là hồ sơ cần gắn với lượt khám |
| Chủ hợp đồng | Vai trò sở hữu hợp đồng trong mô hình | Chủ hợp đồng có quyền xem mọi hồ sơ người được bảo hiểm |
| Bản ghi bảo hiểm | Mô tả bảo hiểm ở một phiên bản xác định | Trạng thái bản ghi tự xác nhận mức hưởng hoặc chấp thuận chi trả |
| Quyết định liên kết | Kết luận đã được cấp có thẩm quyền trong mô phỏng phê duyệt | Quyết định này thay thế cho quyết định nghiệp vụ khác |

Một người có thể xuất hiện trong nhiều vai trò; điều đó không làm các vai trò trở thành một đối tượng. Nhiều bản ghi bảo hiểm của cùng một người bệnh cũng không có nghĩa được cộng gộp quyền lợi hoặc tự chọn một bên thanh toán.

### 2.2. Không đồng nhất liên kết bảo hiểm với lịch sử chăm sóc

| Đối tượng vận hành | Phạm vi | Tác động của việc đổi liên kết trong bài |
|---|---|---|
| Lịch hẹn | Kế hoạch sử dụng một khung phục vụ | Không tự hủy, gộp hoặc tạo lịch mới |
| Lượt khám | Ngữ cảnh tiếp nhận và vận hành thực tế | Giữ mã lượt khám; ghi rõ phiên bản liên kết đã dùng |
| Chỉ định dịch vụ | Yêu cầu nghiệp vụ cho một dịch vụ | Không tạo hoặc đổi chỉ định để làm khớp bảo hiểm |
| Kết quả | Đầu ra gắn với chỉ định và lượt khám | Không sửa nội dung hoặc xóa phiên bản kết quả |
| Bản tổng hợp viện phí | Theo dõi các khoản và trách nhiệm đã được nguồn riêng phê duyệt | Không tự tính lại phần người bệnh hoặc bảo hiểm chịu |
| Liên kết người được bảo hiểm | Quan hệ tham chiếu đã được phê duyệt | Chỉ thay đổi theo quyết định liên kết và kiểm soát phiên bản |

FHIR R4 Patient mô tả dữ liệu hành chính của người nhận dịch vụ và lưu ý rằng một người có thể có nhiều bản ghi Patient tại các tổ chức khác nhau. Vì vậy một mã hồ sơ chỉ có ý nghĩa trong phạm vi quản lý của nó; bài tập không coi mã ở hai cơ sở là tương đương. [Nguồn: HL7 FHIR R4 Patient](https://hl7.org/fhir/R4/patient.html).

## 3. Đầu vào đã xác nhận trước và hợp đồng bàn giao

### 3.1. Chỉ nhận tham chiếu mờ, không nhận hồ sơ danh tính

Các mã như `PT-K7`, `BNF-M4` hay `DEC-F6` dưới đây là nhãn hư cấu, không chứa tên, ngày sinh, số giấy tờ, số thẻ, số điện thoại hoặc thông tin lâm sàng. Chúng chỉ dùng để nhận diện các dòng trong bài tập. Một tham chiếu mờ trong hệ thống thực tế vẫn có thể liên kết về dữ liệu cá nhân và vẫn cần được bảo vệ; “không nhìn thấy tên” không đồng nghĩa “đã ẩn danh”.

Đầu vào liên kết phải có:

1. Phạm vi cơ sở hoặc bộ dữ liệu giả lập.
2. Tham chiếu hồ sơ người bệnh và phiên bản đã cung cấp.
3. Tham chiếu vai trò người được bảo hiểm và bản ghi bảo hiểm tương ứng.
4. Quyết định liên kết đã phê duyệt, gồm đối tượng áp dụng, phiên bản và phạm vi sử dụng.
5. Nguồn cung cấp và thời điểm ghi nhận, tách biệt với thời điểm quyết định có hiệu lực trong mô phỏng.
6. Vai trò được phép xem, đề xuất, phê duyệt và sử dụng liên kết.

Nếu thiếu mục 4, người học không tự tìm thêm thông tin cá nhân để chứng minh liên kết. Trạng thái phù hợp là chờ rà soát, kèm mã ngoại lệ và tham chiếu hiện có trong phạm vi được phép.

### 3.2. Dữ liệu tối thiểu của một phiên bản liên kết

Bảng sau là thiết kế minh họa cho bài tập, **không phải lược đồ FHIR, API hay quy trình xác thực danh tính**.

| Trường khái niệm | Ví dụ giả lập | Mục đích |
|---|---|---|
| `linkRef`, `linkVersion` | `LNK-V8`, `1` | Phân biệt liên kết logic và từng phiên bản |
| `scopeRef` | `SIM-FAC-A` | Không lẫn tham chiếu giữa các phạm vi |
| `patientRef`, `patientVersion` | `PT-K7`, `3` | Hồ sơ hành chính cụ thể đã được cung cấp |
| `beneficiaryRef`, `beneficiaryVersion` | `BNF-M4`, `2` | Vai trò người được bảo hiểm cụ thể |
| `coverageRef`, `coverageVersion` | `COV-Z9`, `4` | Bản ghi bảo hiểm dùng làm đầu vào |
| `decisionRef`, `decisionVersion` | `DEC-F6`, `2` | Căn cứ phê duyệt liên kết, không chép nội dung nhạy cảm |
| `linkState` | `LINKED` | Trạng thái quan hệ, không phải trạng thái quyền lợi |
| `effectiveFrom`, `effectiveTo` | Các mốc do bộ dữ liệu cấp | Khoảng áp dụng của chính phiên bản liên kết |
| `recordedAt` | Mốc tiếp nhận trong mô phỏng | Phân biệt lúc nhận thông tin với lúc áp dụng |
| `reviewerRoleRef` | `ROLE-REVIEW-A` | Vai trò đã đưa ra quyết định trong phạm vi cho phép |
| `supersedesVersion` | Rỗng ở phiên bản đầu | Duy trì chuỗi thay thế, không ghi đè quá khứ |
| `sourceRef`, `reasonCode` | `SRC-A`, `APPROVED_LINK` | Truy nguồn và giải thích chuyển trạng thái |

Trong mô hình bài tập, một phiên bản liên kết chỉ nối một hồ sơ người bệnh với một vai trò người được bảo hiểm thuộc một bản ghi bảo hiểm xác định. Nhiều bản ghi bảo hiểm được quản lý bằng các liên kết riêng. Không dùng một cờ toàn cục “đã xác minh” cho toàn bộ người bệnh, mọi lượt khám và mọi thời điểm.

## 4. Vòng đời liên kết và điểm kiểm soát

### 4.1. Trạng thái do bài tập quy ước

| Trạng thái | Ý nghĩa | Được phép làm trong mô phỏng |
|---|---|---|
| `RECEIVED` | Đã nhận bộ tham chiếu | Kiểm tra cấu trúc và phạm vi, chưa phát hành liên kết |
| `REVIEW_REQUIRED` | Thiếu căn cứ, mơ hồ hoặc có xung đột | Tạo mục rà soát hạn chế quyền xem |
| `LINKED` | Có quyết định phê duyệt phù hợp với toàn bộ phiên bản đang tham chiếu | Cung cấp đúng phiên bản cho quy trình được phép |
| `STALE_REVIEW` | Phiên bản đầu vào thay đổi, cần đánh giá lại | Không phát hành liên kết cũ như liên kết hiện hành cho ngữ cảnh mới |
| `SUPERSEDED` | Đã có phiên bản mới thay thế theo quyết định được duyệt | Chỉ truy hồi lịch sử theo quyền |
| `REVOKED` | Quyết định có thẩm quyền đã thu hồi liên kết | Chặn sử dụng mới, bảo toàn dấu vết |

Các nhãn này là lựa chọn thiết kế của tình huống học tập, không phải bộ mã chuẩn của HL7 hoặc quy định bảo hiểm.

Trạng thái cho sử dụng hiện hành được xác định từ chuỗi sự kiện có lưu vết. Cách nói “đánh dấu phiên bản cũ cần rà soát/đã thay thế” nghĩa là ghi thêm sự kiện và cập nhật trạng thái hiển thị hiện hành, không sửa bộ tham chiếu hay bằng chứng `LINKED` tại thời điểm lượt khám trước đã sử dụng. Người có quyền phải phân biệt được **trạng thái hiện tại** và **trạng thái tại thời điểm sử dụng**.

```mermaid
flowchart TD
    A["Nhận tham chiếu giả lập đã cấp trước"] --> P{"Vai trò còn quyền trong phạm vi được giao?"}
    P -->|Không| Q["Từ chối thao tác và ghi sự kiện hạn chế truy cập"]
    P -->|Có| B{"Đủ phạm vi, phiên bản và quyết định?"}
    B -->|Chưa đủ hoặc mơ hồ| C["REVIEW_REQUIRED"]
    C --> D["Người có thẩm quyền rà soát"]
    D -->|Chưa có quyết định phù hợp| C
    D -->|Có quyết định liên kết hợp lệ trong mô phỏng| E["LINKED"]
    B -->|Đủ, quyết định đã phê duyệt phù hợp| E
    E --> F{"Đầu vào thay đổi?"}
    F -->|Có| G["STALE_REVIEW"]
    G --> D
    E --> H["Quyết định thay thế hoặc thu hồi"]
    H --> I["Giữ lịch sử SUPERSEDED hoặc REVOKED"]
```

Một phiên bản cũ không chuyển ngược sang `LINKED` sau khi bị thay thế. Nếu có quyết định mới, hình thành phiên bản liên kết mới với chuỗi nguồn gốc đầy đủ. “Chưa xác định liên kết” không được hiển thị thành “không có bảo hiểm” hoặc “không được hưởng”.

### 4.2. Luồng chính

1. **Tiếp nhận đầu vào:** nhóm vận hành chỉ nhận những tham chiếu đã được bộ dữ liệu cấp; không tra cứu danh tính thật.
2. **Kiểm tra quyền và phạm vi:** xác định vai trò hiện tại có được xử lý liên kết trong `SIM-FAC-A` không. Không có quyền thì dừng thao tác đó, không mở rộng phạm vi để tìm cách nối.
3. **Kiểm tra tính nhất quán:** đối chiếu phiên bản đã cấp với phiên bản được quyết định liên kết nêu. Đây là kiểm tra tham chiếu, không so khớp họ tên hay dữ liệu cá nhân.
4. **Phân nhánh:** đủ căn cứ thì ghi nhận liên kết theo quyết định đã duyệt; thiếu hoặc xung đột thì chuyển hàng đợi rà soát được phân quyền.
5. **Phát hành bản tóm tắt tối thiểu:** trả trạng thái liên kết, mã tham chiếu và phiên bản cho quy trình được phép. Không đưa toàn bộ hồ sơ bảo hiểm hoặc hồ sơ người bệnh vào thông báo.
6. **Ghi dấu vết:** lưu sự kiện xử lý, quyết định, phiên bản đầu vào và phiên bản liên kết đầu ra.
7. **Theo dõi thay đổi:** khi có phiên bản mới từ nguồn, đánh dấu cần rà soát và ghi nhận đối tượng hạ nguồn có thể bị ảnh hưởng. Không âm thầm thay dữ liệu lịch sử.

Đánh giá quyền liên kết bảo hiểm không được biến thành điều kiện tự động dừng mọi hoạt động của lượt khám. Quy trình tiếp nhận, an toàn vận hành và xử lý ngoại lệ của cơ sở là các luồng riêng, không được bài tập này tự thay thế.

## 5. Sản phẩm mẫu: liên kết đúng và thay đổi có lưu vết

### 5.1. Bộ dữ liệu ban đầu

Toàn bộ dữ liệu sau do tình huống học tập cung cấp sẵn. `DEC-F6/v2` là quyết định **đã phê duyệt việc nối tham chiếu**, không phải kết luận về đủ điều kiện hay mức hưởng.

| Bản ghi | Phiên bản | Dữ kiện đã cấp |
|---|---:|---|
| Phạm vi | 1 | `SIM-FAC-A`, không chia sẻ sang phạm vi khác |
| Hồ sơ người bệnh | 3 | `PT-K7`, đang được dùng trong bộ dữ liệu |
| Vai trò người được bảo hiểm | 2 | `BNF-M4`, thuộc `COV-Z9/v4` |
| Người tham gia hợp đồng | 1 | `SUB-Q2`, vai trò riêng, không thay `BNF-M4` |
| Bản ghi bảo hiểm | 4 | `COV-Z9`, trỏ đến vai trò `BNF-M4/v2` trong tình huống |
| Quyết định liên kết | 2 | `DEC-F6`, cho phép nối `PT-K7/v3` với `BNF-M4/v2` của `COV-Z9/v4` |
| Lịch hẹn | 1 | `APT-T1`, tham chiếu `PT-K7` |
| Lượt khám | 1 | `ENC-E2`, tham chiếu `PT-K7`, dẫn xuất từ `APT-T1` |
| Chỉ định dịch vụ | 1 | `ORD-S3`, thuộc `ENC-E2` |
| Kết quả | 1 | `RES-R4`, thuộc `ORD-S3`, không có nội dung lâm sàng trong bài |

Đầu ra mong đợi là `LNK-V8/v1` ở trạng thái `LINKED`, ghim các phiên bản nêu trong `DEC-F6/v2`. Lượt `ENC-E2/v1` lưu tham chiếu phiên bản liên kết đã sử dụng. Không đổi người tham gia hợp đồng thành người bệnh; không tạo lịch hẹn, lượt khám, chỉ định hoặc kết quả mới chỉ vì vừa ghi nhận liên kết.

### 5.2. Nhánh mơ hồ

Một đầu vào khác trong cùng bộ dữ liệu chứa `BNF-H8/v1` và hai tham chiếu hồ sơ `PT-J5/v1`, `PT-N6/v2`, nhưng không có quyết định chỉ ra liên kết được phép sử dụng.

Đầu ra đúng là một mục `REVIEW_REQUIRED` với lý do `AMBIGUOUS_REFERENCE`. Không chọn hồ sơ theo vị trí đầu tiên, không dựa vào sự giống nhau của dữ liệu cá nhân, không tự kiểm tra danh tính và không gộp hồ sơ. Mục rà soát chỉ chứa các tham chiếu trong phạm vi được phép; không sao chép dữ liệu chi tiết sang nhóm không có quyền.

Người rà soát có thẩm quyền phải cung cấp quyết định được phê duyệt hoặc xác nhận chưa thể kết luận. Người đề xuất không tự nâng quyền hay tự phê duyệt để làm mất hàng đợi.

### 5.3. Phiên bản đầu vào thay đổi

Nguồn giả lập gửi `COV-Z9/v5`. Vì `DEC-F6/v2` chỉ áp dụng cho `COV-Z9/v4`, quy trình không mặc nhiên kết luận liên kết cũ áp dụng cho phiên bản mới.

- `LNK-V8/v1` được đánh dấu cần rà soát cho việc sử dụng hiện hành; tham chiếu lịch sử từ `ENC-E2/v1` vẫn tồn tại.
- Nếu quyết định mới `DEC-F6/v3` phê duyệt bộ tham chiếu của phiên bản mới, tạo `LNK-V8/v2`; phiên bản trước được ghi nhận là đã thay thế.
- Nếu chưa có quyết định mới, giữ `STALE_REVIEW`, không hiển thị thành xác nhận mức hưởng và không đổi các khoản viện phí.
- Nếu đầu vào đến lặp lại với cùng mã sự kiện và cùng nội dung, chỉ ghi nhận việc tiếp nhận lặp theo quy ước kiểm toán; không tạo thêm một liên kết hoặc thêm bản ghi tài chính. Cùng mã nhưng nội dung khác là ngoại lệ cần rà soát.

Đây là kiểm soát nguồn gốc và phiên bản của liên kết, không phải cách gia hạn bảo hiểm hay xử lý hợp đồng thật.

### 5.4. Tách trách nhiệm viện phí khỏi trạng thái liên kết

Tình huống còn cấp một bản tổng hợp viện phí **đã phê duyệt riêng** là `ALLOC-A2/v1`: tổng 1.000.000 đơn vị tiền giả lập, phần người bệnh 300.000 và phần bảo hiểm 700.000. Đây là dữ kiện kiểm thử bất biến của nhánh này, không được tính từ trạng thái `LINKED` và không phải mức hưởng thực tế.

Hai phần bằng tổng: 300.000 + 700.000 = 1.000.000. Bài chỉ dùng phép đối chiếu đó để kiểm tra dữ liệu đã cấp không bị thay đổi khi liên kết được cập nhật. Chưa có dữ kiện về thu tiền hoặc thanh toán; không được gọi 700.000 là “đã nhận từ bảo hiểm”, cũng không suy ra số còn phải thu.

Khi liên kết chuyển sang `STALE_REVIEW`, quy trình tạo dấu hiệu cần đối chiếu đầu vào cho nhóm có thẩm quyền. `ALLOC-A2/v1` vẫn được bảo toàn như bản lịch sử đã cấp. Bất kỳ điều chỉnh trách nhiệm nào cần một quyết định và phiên bản riêng của luồng tài chính, nằm ngoài bài; không tự chuyển 700.000 sang người bệnh hoặc thực hiện thu, chi hay hoàn tiền.

### 5.5. Bộ đầu ra bàn giao hoàn chỉnh

Bảng quyết định dưới đây là sản phẩm phân tích để nhóm tiếp nhận, nhóm rà soát và nhóm kiểm thử dùng chung. Các hàng mô tả lần lượt ca chính và nhánh thay đổi đã nêu; nhánh mơ hồ là ca độc lập. Không cần bổ sung dữ liệu cá nhân hay truy cập hệ thống thật để kiểm thử.

| Đầu vào / sự kiện trong bộ học tập | Đầu ra quan sát được | Bằng chứng và đối tượng được bảo toàn |
|---|---|---|
| Vai trò có quyền trong `SIM-FAC-A`; bộ tham chiếu khớp `DEC-F6/v2` | Đúng một `LNK-V8/v1`, trạng thái `LINKED`, nối `PT-K7/v3` với `BNF-M4/v2` thuộc `COV-Z9/v4` | Liên kết trỏ `DEC-F6/v2`; `ENC-E2/v1` ghi phiên bản liên kết đã dùng; nguồn và vai trò phê duyệt truy hồi được theo quyền |
| Cùng sự kiện trên được gửi lại, nội dung không đổi | Không tăng số liên kết hoặc phiên bản; ghi nhận tiếp nhận lặp theo quy ước kiểm toán | Không thêm bản ghi tài chính; không xóa sự kiện trước để che lần gửi lại |
| Nhận `COV-Z9/v5` khi mới có `DEC-F6/v2` | `STALE_REVIEW` cho việc sử dụng hiện hành; chuyển rà soát được phân quyền, không phát hành `v1` như căn cứ hiện hành cho ngữ cảnh mới | `ENC-E2/v1` vẫn truy hồi `LNK-V8/v1`; `ALLOC-A2/v1` giữ 1.000.000 = 300.000 + 700.000 |
| Sau đó nhận `DEC-F6/v3` đã duyệt bộ tham chiếu của phiên bản mới | Tạo `LNK-V8/v2` với bộ tham chiếu đúng quyết định mới; bản trước được ghi nhận `SUPERSEDED`, không ghi đè | Truy nguồn `v2` về quyết định mới và `v1`; lịch hẹn, lượt khám, chỉ định, kết quả và bản phân bổ cũ không tự đổi |
| Ca độc lập: `BNF-H8/v1` đi cùng `PT-J5/v1` và `PT-N6/v2`, chưa có quyết định | `REVIEW_REQUIRED`, lý do `AMBIGUOUS_REFERENCE`, chưa tạo liên kết được phát hành | Chỉ hàng đợi có quyền thấy tham chiếu cần thiết; không chọn hồ sơ đầu tiên hoặc gộp hồ sơ |

**Bốn điểm phân tích thiết kế:**

1. **Ghim phiên bản thay vì chỉ lưu mã.** Nhờ đó có thể giải thích tại sao `ENC-E2/v1` đã sử dụng một liên kết cụ thể, ngay cả khi nguồn hiện tại đã thay đổi.
2. **Tách quyết định liên kết khỏi quyền truy cập.** Quyết định chỉ cho phép quan hệ tham chiếu được chỉ rõ; mỗi lần đọc hoặc phát hành vẫn phải kiểm tra quyền hiện hành. Việc biết mã quyết định không thay cho ủy quyền.
3. **Tách phân bổ khỏi nhận tiền.** Bản `ALLOC-A2/v1` là đầu vào đã duyệt độc lập; giữ nguyên bản này ngăn trạng thái liên kết bị dùng để chuyển trách nhiệm hoặc báo đã thu tiền khi chưa có bằng chứng.
4. **Giữ ngoại lệ có chủ thể rà soát và lịch sử riêng.** Trường hợp mơ hồ và cùng mã sự kiện nhưng khác nội dung đều phải chuyển rà soát, không được tự chọn bản mới nhất để bỏ qua xung đột. Hàng đợi, nhật ký và bản xuất đều hạn chế theo nhiệm vụ.

Các tiêu chí chấp nhận ở mục 8 kiểm chứng bộ bàn giao này, bao gồm trường hợp không có quyền, thu hồi liên kết và bàn giao ngoại lệ sang luồng khác. Không xem việc hoàn tất bảng quyết định là đã thực hiện xác minh hay giao dịch bảo hiểm thực tế.

## 6. Bốn điểm giao với các ngoại lệ thường gặp

Các nhánh dưới đây độc lập về nghiệp vụ; không cộng dồn số tiền hay coi chúng là những bước bắt buộc nối tiếp của ca chính.

| Ngoại lệ giả lập | Liên kết bảo hiểm cần thể hiện gì? | Không được tự làm |
|---|---|---|
| Hai lịch hẹn trùng khung của `PT-K7` | Giữ riêng mã lịch hẹn, ghi nhận liên kết theo ngữ cảnh được phép và chuyển xử lý trùng lịch | Cho rằng cùng bảo hiểm nghĩa là hai lịch hẹn là một; tự hủy một lịch |
| Hai hồ sơ được hàng đợi báo nghi trùng | Giữ các tham chiếu hiện tại; chờ quyết định gộp hồ sơ có thẩm quyền và đánh giá lại liên kết sau quyết định | Gộp vì chung vai trò bảo hiểm; sửa hàng loạt tham chiếu trước khi duyệt |
| Một dịch vụ được nguồn giả lập báo hủy sau khi đã thu tiền | Duy trì phiên bản liên kết từng được dùng; tham chiếu hồ sơ xử lý hủy/hoàn riêng | Coi thu hồi liên kết là hoàn tiền; thực hiện giao dịch; thay đổi phần các bên chịu |
| Nguồn kết quả phát hành `RES-R4/v2` thay `v1` | Giữ chuỗi `ENC-E2 → ORD-S3 → RES-R4`, và ghi nhận phiên bản tài liệu được sử dụng trong bản tổng hợp liên quan | Ghi đè nội dung kết quả; đổi người bệnh để làm khớp dữ liệu bảo hiểm |

Nếu quyết định gộp hồ sơ giả lập đã được duyệt, việc cập nhật liên kết vẫn cần nêu rõ hồ sơ nguồn, hồ sơ đích và phiên bản quyết định được áp dụng. Lịch sử lượt khám không được biến mất. Không dùng bài này để hướng dẫn cách xác nhận hai người ngoài đời là một.

## 7. Phân quyền, riêng tư và bằng chứng truy vết

### 7.1. Phân quyền theo nhiệm vụ, không theo việc “biết mã”

Ma trận dưới đây là giả định của bài tập; quyền thực tế phải được cơ sở quyết định và phê duyệt riêng.

| Vai trò giả lập | Được xem | Được thực hiện | Bị giới hạn |
|---|---|---|---|
| Tiếp nhận | Trạng thái và tham chiếu liên kết của ngữ cảnh được giao | Ghi nhận thiếu đầu vào, chuyển rà soát | Không xem toàn bộ hợp đồng hoặc tự duyệt ngoại lệ |
| Rà soát liên kết được ủy quyền | Bộ tham chiếu và quyết định thuộc phạm vi được phân công | Ghi quyết định trong giới hạn ủy quyền của bài tập | Không sửa hồ sơ lâm sàng hoặc tự mở rộng quyền |
| Theo dõi viện phí | Liên kết đã phát hành, phiên bản và bản phân bổ được phép xem | Ghi nhận cần đối chiếu nguồn | Không dùng quyền xem viện phí để duyệt liên kết |
| Kiểm toán | Lịch sử và sự kiện trong phạm vi được cho phép | Kiểm tra dấu vết | Không chỉnh sửa liên kết để làm lịch sử “đẹp” hơn |

Hàng đợi xử lý sai phạm vi chỉ hiển thị thông báo hạn chế, không tiết lộ hồ sơ đó thuộc ai. Việc nhập được một mã tham chiếu không tạo quyền đọc bản ghi, và việc là chủ hợp đồng không tự tạo quyền xem lịch sử lượt khám của người được bảo hiểm.

Thông báo, màn hình danh sách, bản xuất và nhật ký không chép toàn bộ hồ sơ. Chỉ có trạng thái, tham chiếu và mã lý do tối thiểu cần cho nhiệm vụ. Khi quyền bị thu hồi, yêu cầu mới phải được kiểm tra lại và không tiếp tục phát hành dữ liệu dựa trên quyền đã hết; xử lý tài liệu đã phát hành thuộc chính sách riêng của cơ sở, không phải thao tác xóa lịch sử trong bài tập.

### 7.2. Tách hai loại bằng chứng

- **Nguồn gốc của phiên bản:** liên kết được tạo hoặc thay thế từ đầu vào nào, quyết định nào và vai trò nào chịu trách nhiệm. FHIR R4 Provenance mô tả bối cảnh tạo, sửa và các tác nhân liên quan đến một phiên bản tài nguyên. Có thể dùng khái niệm này để thiết kế việc truy ngược `LNK-V8/v2` về `DEC-F6/v3`. Đây là vận dụng thiết kế của bài, không khẳng định mọi trường minh họa là trường FHIR. [Nguồn: HL7 FHIR R4 Provenance](https://hl7.org/fhir/R4/provenance.html).
- **Nhật ký truy cập và thao tác:** ai hoặc thành phần nào đã xem, thay đổi, bị từ chối hoặc phát hành thông tin, ở thời điểm nào và kết quả ra sao. FHIR R4 AuditEvent phục vụ ghi nhận sự kiện an ninh; quyền xem nhật ký cũng cần hạn chế. Một dòng nhật ký truy cập không tự trở thành quyết định phê duyệt liên kết. [Nguồn: HL7 FHIR R4 AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

Một sự kiện tối thiểu của bài tập có: mã sự kiện, tham chiếu liên kết và phiên bản, vai trò tác động, phạm vi, hành động, mốc ghi nhận, kết quả, mã lý do và tham chiếu quyết định nếu có. Không ghi tên hoặc nội dung lâm sàng vào trường lý do tự do. Người dùng nghiệp vụ không được sửa hoặc xóa nhật ký để che việc nối sai.

## 8. Tiêu chí chấp nhận cho tình huống

Các tiêu chí sau kiểm tra tính đúng đắn của luồng tham chiếu giả lập; chúng không kiểm chứng danh tính, quyền lợi hay tính hợp lệ của một giao dịch ngoài đời.

| Mã | Điều kiện | Kết quả phải quan sát được |
|---|---|---|
| AC-01 | Bộ tham chiếu đúng phạm vi và đúng `DEC-F6/v2` | Có đúng một `LNK-V8/v1`, trỏ `PT-K7/v3`, `BNF-M4/v2`, `COV-Z9/v4`; trạng thái `LINKED` |
| AC-02 | Đầu vào có hai tham chiếu hồ sơ nhưng chưa có quyết định | `REVIEW_REQUIRED`; không phát hành liên kết và không gộp hồ sơ |
| AC-03 | Cố dùng `SUB-Q2` thay người được bảo hiểm | Không chấp nhận việc thay vai trò; có mã lý do và dấu vết |
| AC-04 | Nhận `COV-Z9/v5`, quyết định vẫn chỉ cho `v4` | Có `STALE_REVIEW`; không tự thay quyết định hoặc viện phí |
| AC-05 | Có quyết định mới được phê duyệt cho phiên bản mới | Tạo phiên bản liên kết mới, giữ chuỗi nguồn gốc và bản trước |
| AC-06 | Gửi lại cùng sự kiện, cùng nội dung | Không tăng số liên kết và không phát sinh bản ghi tài chính |
| AC-07 | Vai trò không có quyền hoặc sai phạm vi | Không đọc hoặc phát hành dữ liệu bị hạn chế; có sự kiện từ chối phù hợp |
| AC-08 | Liên kết bị thay thế hoặc thu hồi | Truy hồi được phiên bản đã dùng ở `ENC-E2/v1`; không sửa kết quả hay bản phân bổ cũ |
| AC-09 | Cập nhật liên kết trong ca chính | `ALLOC-A2/v1` vẫn 1.000.000 = 300.000 + 700.000; không phát sinh thu, chi, hoàn hoặc kết luận mức hưởng |
| AC-10 | Có sự kiện hủy dịch vụ hoặc điều chỉnh kết quả | Các luồng được chuyển đúng nhóm thẩm quyền; giữ mã đối tượng và lịch sử, không tự thao tác ngoài phạm vi |

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Gắn một cờ “đã xác minh” vào hồ sơ người bệnh | Không biết đã xác minh quan hệ nào, bằng phiên bản nào; dễ áp dụng cho mọi lượt khám | Thay bằng liên kết có phạm vi, nguồn, phiên bản và quyết định cụ thể như `LNK-V8/v1` |
| Coi người tham gia hợp đồng là người được bảo hiểm | Chọn sai vai trò do tên trường gần giống nhau | Kiểm tra ý nghĩa tham chiếu đã cấp; không dùng `SUB-Q2` thay `BNF-M4` |
| Dùng `LINKED` để bật quyền lợi hoặc đổi phần người bệnh chịu | Nhầm liên kết với đầu ra phân bổ; có thể chuyển trách nhiệm không có căn cứ | Chỉ hiển thị phần phân bổ được luồng riêng phê duyệt; giữ nguyên `ALLOC-A2/v1` khi chỉ đổi liên kết |
| Bỏ qua phiên bản mới vì mã bản ghi không đổi | Quyết định cũ có thể không bao phủ phiên bản mới | Với `COV-Z9/v5`, tạo ngoại lệ `STALE_REVIEW`, không ngầm xác nhận lại bằng `DEC-F6/v2` |
| Ghi đè liên kết cũ để sửa nhanh | Mất giải thích cho lượt khám và bản tổng hợp trước đó | Tạo phiên bản mới theo quyết định mới, ghi quan hệ thay thế và giữ truy hồi phiên bản cũ |
| Cho mọi người xem hàng đợi rà soát | Tham chiếu mờ vẫn có thể tiết lộ quan hệ nhạy cảm | Phân quyền cả danh sách, chi tiết, nhật ký, bản xuất; từ chối yêu cầu ngoài phạm vi mà không lộ chi tiết |
| Tự tìm thêm dữ liệu cá nhân để giải quyết mơ hồ | Vượt phạm vi bài học, tăng thu thập và phát tán dữ liệu không cần thiết | Dừng phát hành liên kết, chuyển tham chiếu tối thiểu cho người có thẩm quyền; không truy tìm danh tính |
| Tự động gộp hồ sơ hoặc hủy lịch khi thấy cùng bảo hiểm | Bỏ qua vòng đời độc lập và quyền phê duyệt của từng đối tượng | Chỉ chuyển ngữ cảnh cần xem xét sang luồng tương ứng; chưa có quyết định thì giữ nguyên hồ sơ và lịch hẹn |

## Bài thực hành

Mỗi bài là một ca độc lập, chỉ dùng tham chiếu giả lập đã cấp. Không lấy kết quả hoặc cộng số tiền của bài trước làm đầu vào bài sau. Thứ tự đi từ phân biệt vai trò đến xử lý thay đổi, kiểm soát quyền và thiết kế kiểm thử tổng hợp.

### Bài 1: thiếu căn cứ và sai vai trò

Đầu vào giả lập gồm `PT-C4/v2`, `BNF-D5/v1`, `COV-E6/v3`, `SUB-F7/v1`. Không có quyết định liên kết. Một yêu cầu đề nghị nối `PT-C4/v2` trực tiếp với `SUB-F7/v1` vì tham chiếu này đã xuất hiện trong bản ghi bảo hiểm.

Phạm vi được cấp cho ca này là `SIM-FAC-A`; vai trò tiếp nhận chỉ được chuyển rà soát, không được phê duyệt liên kết.

Hãy nêu: trạng thái cần ghi nhận; hai điều không được tự suy ra; dữ liệu tối thiểu chuyển cho hàng đợi được phân quyền. Không đưa tiêu chí xác thực danh tính hoặc thông tin cá nhân thật vào câu trả lời.

### Bài 2: thay đổi sau khi phát hành

`LNK-G8/v1` đang được một lượt khám giả lập tham chiếu. Nguồn gửi phiên bản bảo hiểm mới, chưa có quyết định liên kết mới. Bản phân bổ độc lập đã cấp là 500.000 đơn vị tiền giả lập, trong đó người bệnh 200.000 và bảo hiểm 300.000; chưa có dữ liệu thu tiền. Một yêu cầu đề nghị chuyển toàn bộ 500.000 sang người bệnh và xóa liên kết cũ.

Hãy mô tả cách giữ phiên bản, trạng thái cho sử dụng hiện hành, hai đối tượng cần bảo toàn và lý do không được gọi 300.000 là tiền đã nhận. Không thực hiện hoặc đề xuất giao dịch thật.

### Bài 3: quyền bị thu hồi trước một yêu cầu mới

Đầu vào gồm `LNK-V8/v1`, quyết định `DEC-F6/v2` và phạm vi `SIM-FAC-A` như ca mẫu. Một người từng được giao vai trò `ROLE-REVIEW-A` nhưng quyền xử lý hiện tại đã bị thu hồi theo đầu vào của bài. Người này gửi yêu cầu mới mở chi tiết liên kết và xuất hàng đợi rà soát, với lý do đã biết mã quyết định. Quyền kiểm toán thuộc nhóm riêng được phân công; người đang yêu cầu không có quyền đó.

Viết bảng ba hàng cho: mở chi tiết, xuất hàng đợi, truy hồi nhật ký. Mỗi hàng nêu cho phép/từ chối, thông tin được trả và dấu vết cần có. Nêu thêm hai dữ liệu không được chép vào thông báo từ chối và giải thích có được xóa liên kết/lịch sử vì quyền vừa bị thu hồi hay không.

### Bài 4: thiết kế bộ kiểm thử bàn giao ngoại lệ

Đầu vào riêng của bài gồm ca đã liên kết `LNK-V8/v1` theo `DEC-F6/v2`, lượt `ENC-E2/v1`, chuỗi `ENC-E2 → ORD-S3 → RES-R4/v1` và `ALLOC-A2/v1` (tổng 1.000.000; người bệnh 300.000; bảo hiểm 700.000; chưa có dữ liệu thu tiền). Vai trò xử lý có quyền trong `SIM-FAC-A`. Nhóm kiểm thử được cấp bốn biến thể độc lập, mỗi biến thể khởi đầu lại từ bộ đầu vào này:

1. Gửi lại cùng mã sự kiện phát hành liên kết, cùng nội dung.
2. Gửi lại cùng mã sự kiện nhưng nội dung khác; không có quyết định mới.
3. Gửi bộ mơ hồ `BNF-H8/v1`, `PT-J5/v1`, `PT-N6/v2`, chưa có quyết định liên kết cho bộ này.
4. Nguồn kết quả phát hành `RES-R4/v2` thay `v1`, không thay quyết định liên kết hoặc bản phân bổ đã cấp.

Tạo đúng bốn hàng tiêu chí **Cho trước – Khi – Thì**, mỗi hàng có trạng thái/đầu ra, dấu vết và ít nhất một đối tượng không được tự thay đổi. Với biến thể 4, mô tả việc bàn giao cho luồng kết quả, không chỉnh nội dung lâm sàng. Cuối cùng ghi phép đối chiếu bản phân bổ và giới hạn kết luận về tiền đã thu.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1:** Ghi nhận `REVIEW_REQUIRED`. Không thay người được bảo hiểm bằng người tham gia hợp đồng; không suy ra đủ điều kiện hoặc quyền xem hồ sơ từ một tham chiếu đã xuất hiện. Chuyển các mã giả lập, phiên bản, phạm vi và lý do thiếu quyết định/sai vai trò cho người có thẩm quyền. Không tự bổ sung dữ liệu danh tính, vì bài chỉ cho phép kiểm tra bộ tham chiếu đã cấp.

**Bài 2:** Đánh dấu `STALE_REVIEW` cho việc sử dụng hiện hành và giữ phiên bản đã phát hành để lượt khám truy hồi. Bảo toàn liên kết cũ cùng bản phân bổ độc lập; không chuyển trách nhiệm sang người bệnh hoặc xóa lịch sử. 300.000 chỉ là phần bảo hiểm chịu theo dữ kiện đã cấp, chưa phải bằng chứng thanh toán. Đối chiếu vẫn là 200.000 + 300.000 = 500.000. Nếu có quyết định liên kết mới được duyệt thì tạo phiên bản liên kết mới; điều chỉnh tài chính, nếu có, thuộc luồng riêng vì quyết định liên kết không quyết định phân bổ.

**Bài 3:**

| Yêu cầu | Kết quả và thông tin trả về | Dấu vết được bảo vệ |
|---|---|---|
| Mở chi tiết | Từ chối; chỉ thông báo không có quyền cho thao tác, không trả nội dung liên kết | Ghi hành động, vai trò/phạm vi của yêu cầu, mốc ghi nhận, kết quả từ chối và lý do tối thiểu |
| Xuất hàng đợi | Từ chối; không trả danh sách, số hồ sơ nhạy cảm hay tệp xuất | Ghi yêu cầu xuất bị từ chối; chỉ nhóm kiểm toán có quyền được đọc dấu vết |
| Truy hồi nhật ký | Từ chối với người đang yêu cầu; biết mã quyết định không tạo quyền kiểm toán | Ghi sự kiện truy cập nhật ký bị từ chối trong kênh được bảo vệ, không gửi bản sao nhật ký cho người đó |

Không chép bộ tham chiếu người bệnh–bảo hiểm hoặc nội dung lâm sàng vào thông báo từ chối. Giữ nguyên liên kết và lịch sử; thu hồi quyền truy cập không phải quyết định thu hồi liên kết. Căn cứ đã biết từ trước không thay thế được việc kiểm tra quyền của yêu cầu mới.

**Bài 4:**

| Cho trước | Khi | Thì: đầu ra, dấu vết và giới hạn |
|---|---|---|
| Liên kết đã phát hành và sự kiện cũ còn truy hồi được | Gửi lại cùng mã, cùng nội dung | Không tăng liên kết/phiên bản; ghi tiếp nhận lặp theo quy ước kiểm toán; không thêm bản ghi tài chính |
| Cùng mã sự kiện đã cấp | Nội dung khác, chưa có quyết định mới | Tạo ngoại lệ rà soát xung đột; giữ nội dung đã phát hành và bằng chứng cả hai lần tiếp nhận theo quyền; không ghi đè `LNK-V8/v1` |
| Bộ mơ hồ của biến thể 3 | Yêu cầu phát hành khi chưa có quyết định cho bộ này | `REVIEW_REQUIRED`, `AMBIGUOUS_REFERENCE`; chuyển các tham chiếu tối thiểu tới hàng đợi có quyền; không chọn/gộp hai hồ sơ hoặc đổi ca đã liên kết |
| Kết quả `RES-R4/v1` thuộc `ORD-S3` và `ENC-E2` | Nguồn phát hành `RES-R4/v2` thay bản trước | Luồng kết quả quản lý phiên bản mới và chuỗi thay thế; ghi nguồn/sự kiện bàn giao theo quyền; giữ `v1` truy hồi được, không tự đổi liên kết, người bệnh hay bản phân bổ |

Phép đối chiếu là 300.000 + 700.000 = 1.000.000 đơn vị tiền giả lập, vẫn đúng trong từng biến thể. Không có bằng chứng thu nên không được kết luận đã nhận 700.000 từ bảo hiểm hoặc suy ra khoản còn phải thu. Các đầu ra trên giữ riêng vòng đời liên kết, kết quả và phân bổ, thay vì dùng một sự kiện để tự sửa các luồng khác.

</details>

## Câu hỏi tự kiểm tra

1. Nếu cùng một người xuất hiện trong cả ba vai trò `beneficiary`, `subscriber`, `policyHolder`, tại sao mô hình vẫn phải giữ ba ý nghĩa tham chiếu?
2. Vì sao biết mã hồ sơ hoặc mã quyết định không đủ để được xem chi tiết liên kết?
3. `LINKED`, phần bảo hiểm chịu và tiền đã nhận từ bảo hiểm khác nhau ở điểm nào?
4. Bằng chứng nguồn gốc phiên bản và nhật ký truy cập trả lời hai nhóm câu hỏi nào? Vì sao một dòng nhật ký không thay cho quyết định phê duyệt?
5. Vì sao không được hiển thị `REVIEW_REQUIRED` thành “không có bảo hiểm” hoặc “không được hưởng”?
6. Khi một phiên bản liên kết đã bị thay thế, vì sao không chuyển ngược nó về `LINKED` chỉ để dùng cho lượt mới?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Vai trò mô tả ba quan hệ khác nhau với bảo hiểm; việc trùng người trong một bộ dữ liệu không cho phép thay ý nghĩa trường. Giữ riêng giúp tránh lấy chủ hợp đồng làm người bệnh hoặc suy ra quyền xem hồ sơ.
2. Mã chỉ định vị đối tượng. Quyền còn phụ thuộc vai trò, phạm vi và thao tác tại thời điểm yêu cầu; nếu không kiểm tra lại thì một tham chiếu biết trước có thể làm lộ dữ liệu ngoài nhiệm vụ.
3. `LINKED` xác nhận quan hệ tham chiếu theo quyết định giả lập. Phần bảo hiểm chịu đến từ bản phân bổ đã duyệt riêng; tiền đã nhận cần bằng chứng thu riêng. Không thể suy ra hai giá trị sau từ trạng thái liên kết.
4. Nguồn gốc giải thích phiên bản được tạo/thay thế từ đầu vào, quyết định và tác nhân nào. Nhật ký giải thích ai/thành phần nào đã đọc, sửa, phát hành hoặc bị từ chối, lúc nào và với kết quả gì. Ghi nhận có một thao tác không chứng minh người đó được phép phê duyệt nội dung liên kết.
5. Trạng thái này chỉ nói chưa đủ căn cứ phát hành quan hệ trong bài, không kết luận về hợp đồng hay mức hưởng. Đổi nhãn như vậy sẽ biến sự chưa rõ thành một kết luận mà bộ dữ liệu không cung cấp.
6. Bản cũ gắn với bộ đầu vào và căn cứ tại thời điểm trước; chuyển ngược sẽ làm mờ lịch sử và bỏ qua thay đổi nguồn. Nếu có quyết định mới phù hợp thì tạo phiên bản mới, vẫn giữ bản cũ để giải thích lượt đã sử dụng.

</details>

## Checklist trước khi xuất bản

- [ ] Chỉ có tham chiếu hư cấu được bộ dữ liệu cấp; không thêm tên, giấy tờ, số thẻ hay nội dung lâm sàng thật.
- [ ] Phân biệt được hồ sơ người bệnh, vai trò bảo hiểm, lịch hẹn, lượt khám, chỉ định và kết quả; không dùng chung mã để gộp vòng đời.
- [ ] Mỗi liên kết được phát hành có đúng phạm vi, bộ tham chiếu/phiên bản và quyết định phê duyệt áp dụng cho bộ đó.
- [ ] Quyền đọc, xử lý, xuất dữ liệu và đọc nhật ký được kiểm tra riêng cho yêu cầu hiện tại; trường hợp hết quyền không trả dữ liệu bị hạn chế.
- [ ] Thiếu quyết định, sai vai trò hoặc tham chiếu mơ hồ đều chuyển rà soát được phân quyền; không phát hành hoặc gộp hồ sơ tự động.
- [ ] Nguồn lên phiên bản mới tạo dấu hiệu `STALE_REVIEW`; bản cũ không được quảng bá như căn cứ hiện hành cho ngữ cảnh mới.
- [ ] Thay thế/thu hồi liên kết có sự kiện và chuỗi nguồn gốc; phiên bản đã dùng ở lượt khám còn truy hồi được theo quyền.
- [ ] Gửi lại cùng sự kiện/cùng nội dung không tạo liên kết hoặc bản ghi tài chính mới; cùng mã/khác nội dung chuyển rà soát xung đột.
- [ ] `ALLOC-A2/v1` giữ 1.000.000 = 300.000 + 700.000; không biến phần phân bổ thành tiền đã nhận, không tự thực hiện thu/chi/hoàn.
- [ ] Nhánh trùng lịch, nghi trùng hồ sơ, hủy dịch vụ đã thu và điều chỉnh kết quả có bàn giao đúng luồng; không xóa hoặc tự sửa lịch sử.
- [ ] Thông báo, danh sách, bản xuất và nhật ký chỉ chứa dữ liệu tối thiểu theo nhiệm vụ; nhật ký không thay cho phê duyệt liên kết.
- [ ] Đủ bốn bài thực hành và sáu câu tự kiểm tra, đáp án khớp từng mục trong khối ẩn; mọi nguồn tham khảo chỉ hỗ trợ mô hình, không thay quy định thực tế.

## 9. Kết luận

Liên kết người được bảo hiểm với hồ sơ người bệnh cần được biểu diễn như một quan hệ có phạm vi, căn cứ phê duyệt và phiên bản. Đầu vào chưa rõ phải đi vào hàng đợi được phân quyền; thay đổi phải giữ được lịch sử. Trạng thái liên kết không quyết định mức hưởng, không cấp quyền xem hồ sơ và không thay thế các luồng xử lý lịch hẹn, gộp hồ sơ, hủy dịch vụ, điều chỉnh kết quả hoặc viện phí.

Các tài liệu HL7 được dẫn trong bài là nguồn tham khảo mô hình dữ liệu cố định ở bản R4. Những trạng thái, mã, phân quyền và quy trình học tập ở đây là thiết kế giả lập để luyện phân tích nghiệp vụ, không phải quy định pháp lý, chính sách bảo hiểm hay hướng dẫn nghiệp vụ cho một trường hợp thực tế.

## Tài liệu tham khảo

1. [HL7 FHIR R4 — Coverage](https://hl7.org/fhir/R4/coverage.html): tra ý nghĩa và quan hệ của `beneficiary`, `subscriber`, `policyHolder`; dùng để tránh thay vai trò khi thiết kế mô hình liên kết.
2. [HL7 FHIR R4 — Patient](https://hl7.org/fhir/R4/patient.html): tra phạm vi bản ghi hành chính người nhận dịch vụ và việc một người có thể có các bản ghi tại nhiều tổ chức; không dùng để suy luận danh tính thật.
3. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): tra khái niệm nguồn gốc của một phiên bản, hoạt động tạo/sửa và tác nhân liên quan; hỗ trợ thiết kế chuỗi truy nguồn minh họa.
4. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tra mục đích nhật ký sự kiện an ninh, truy cập và giới hạn bảo vệ bản ghi; hỗ trợ phân biệt kiểm toán thao tác với phê duyệt liên kết.

Bốn nguồn chính thức trên sử dụng bản R4 (v4.0.1) cố định. Chúng không quy định các mã giả lập, trạng thái liên kết, ma trận quyền hoặc quyết định phân bổ tiền của bài học.
