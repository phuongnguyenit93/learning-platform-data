# Tài khoản viện phí theo lượt khám, đợt nội trú và bên chịu trách nhiệm

> **Trọng tâm bài học:** Thiết kế tài khoản viện phí theo đúng lượt khám hoặc đợt nội trú, đồng thời giải thích được từng khoản theo bên chịu trách nhiệm. **Nguyên tắc cốt lõi:** Giữ riêng phí, phân bổ trách nhiệm và thu/hoàn; mọi thay đổi phải truy về nguồn và phiên bản, không lấy tổng số dư để che phần thiếu hoặc dư của từng bên.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt hồ sơ người bệnh, lịch hẹn, lượt khám, đợt nội trú, chỉ định, kết quả và tài khoản viện phí qua các mã liên kết.
- Thiết kế phạm vi tài khoản ngoại trú/nội trú và cách tổng hợp cha–con không đếm trùng dòng phí.
- Tính và kiểm chứng `C`, `S_p`, `U`, `M_p`, `H`, `D_p` tại các mốc ghi phí, giảm phí và hoàn mô phỏng.
- Xây dựng tiêu chí kiểm chứng đặt trùng lịch, gộp hồ sơ đã duyệt, hủy sau thu và điều chỉnh kết quả mà không nhân đôi viện phí.
- Xác định quyền xem, quyền đề nghị, quyền duyệt và điều kiện đóng tài chính bằng các trạng thái quan sát được.

## 1. Tài khoản viện phí trả lời câu hỏi nào?

Một người bệnh có thể có nhiều lịch hẹn, nhiều lượt khám, một đợt nội trú và nhiều bên cùng chịu phí. Vì vậy, màn hình chỉ có một cột “còn nợ của người bệnh” sẽ không đủ để giải thích khoản nào phát sinh ở đâu, ai chịu và đã được đối chiếu đến bước nào.

**Tài khoản viện phí** trong bài này là hồ sơ nghiệp vụ dùng để tập hợp và truy vết khoản phí, phân bổ trách nhiệm, khoản thu mô phỏng, khoản hoàn mô phỏng và điều chỉnh trong một phạm vi xác định. Đây không phải tài khoản ngân hàng, tài khoản đăng nhập hay tài khoản kế toán tổng hợp.

Người phân tích cần trả lời được năm câu hỏi cho mỗi khoản:

1. Khoản phí thuộc người bệnh, lượt khám hoặc đợt nội trú nào?
2. Sự kiện nghiệp vụ nào làm phát sinh khoản phí và phiên bản danh mục nào được dùng?
3. Bên nào chịu bao nhiêu, trên căn cứ đã xác nhận hay mới dự kiến?
4. Đã ghi nhận thu, phân bổ, hoàn và điều chỉnh bao nhiêu trong sổ mô phỏng?
5. Ai được xem, đề nghị, phê duyệt hoặc sửa liên kết, và lịch sử còn được giữ không?

> **Giới hạn học tập:** Toàn bộ mã, đơn giá, tỷ lệ, bên bảo hiểm, bên tài trợ và giao dịch dưới đây là giả lập. Đơn vị tính là **ĐVMP, đơn vị mô phỏng**, không quy đổi thành tiền thật. Không dùng bài học để xác định quyền lợi bảo hiểm, điều kiện chi trả, nghĩa vụ pháp lý, thuế, thanh toán thật hoặc quyết định chuyên môn y tế. Nội dung chỉ phân tích vận hành cơ sở y tế; không hướng dẫn chẩn đoán hay điều trị.

Bài học tập trung vào ranh giới dữ liệu và quy tắc viện phí, không lặp lại các kỹ thuật BA nền tảng đã có trong BUSINESS_ANALYSIS.

## 2. Phân biệt những đối tượng dễ bị gộp nhầm

| Đối tượng | Ý nghĩa vận hành | Quan hệ với viện phí | Không được suy ra |
|---|---|---|---|
| Hồ sơ người bệnh | Định danh người được phục vụ và liên kết các hoạt động của họ | Một hồ sơ có thể liên kết nhiều tài khoản | Một người bệnh chỉ được có một tài khoản viện phí suốt đời |
| Lịch hẹn | Cam kết dự kiến về thời gian, nguồn lực, địa điểm | Có thể là tham chiếu để truy nguyên quá trình tiếp nhận | Có lịch hẹn nghĩa là đã thực hiện dịch vụ hoặc đã phát sinh khoản phải thu |
| Lượt khám/lượt tiếp xúc | Hoạt động tiếp nhận, phục vụ thực tế theo mô hình của cơ sở | Là phạm vi phổ biến để gom phí ngoại trú | Một lịch hẹn luôn tương ứng đúng một lượt trong mọi mô hình |
| Đợt nội trú | Khoảng quản lý nội trú nội bộ, có thể chứa lượt tổng và các lượt thành phần | Có thể dùng chung một tài khoản cho nhiều hoạt động trong đợt | Mỗi lần chuyển khoa phải mở tài khoản mới |
| Chỉ định/yêu cầu dịch vụ | Yêu cầu thực hiện dịch vụ, còn có thể thay đổi hoặc hủy | Là nguồn truy nguyên của dòng phí khi quy tắc mô phỏng cho phép | Có chỉ định nghĩa là đủ điều kiện thu phí ngay |
| Kết quả | Sản phẩm thông tin gắn với dịch vụ, có trạng thái và phiên bản | Có thể là tham chiếu kiểm tra hoàn thành, không phải số dư | Một phiên bản kết quả mới luôn tạo một khoản phí mới |
| Dòng phí | Khoản phát sinh được định danh và liên kết nguồn | Đưa giá trị vào tài khoản khi được ghi nhận hợp lệ | Dòng phí đã ghi nhận nghĩa là đã thu |
| Tài khoản viện phí | Phạm vi theo dõi và đối chiếu tài chính nghiệp vụ | Tập hợp phí và trách nhiệm của các bên | Tài khoản có số dư bằng không nghĩa là mọi việc đã xong |

FHIR R4 phân biệt Appointment với Encounter; mức độ gom các hoạt động thành Encounter có thể khác nhau giữa các cơ sở. Vì vậy, BA phải chốt định nghĩa “một lượt” của hệ thống trước khi thiết kế cách mở tài khoản. Không lấy tên màn hình làm định nghĩa dữ liệu. [HL7 FHIR R4: Encounter](https://hl7.org/fhir/R4/encounter.html)

### Không mặc định đợt nội trú là EpisodeOfCare

Trong mô hình học tập, `IP-M01` là mã đợt nội trú **nội bộ**. Cơ sở có thể biểu diễn một đợt bằng Encounter nội trú tổng, liên kết những Encounter thành phần bằng quan hệ cha–con. EpisodeOfCare trong FHIR có phạm vi theo dõi mối liên hệ và trách nhiệm của tổ chức với người bệnh, có thể nối nhiều Encounter, không chỉ riêng nội trú. Cần tài liệu ánh xạ riêng nếu có tích hợp; không đổi nhãn `inpatient_episode_id` thành `EpisodeOfCare.id` một cách máy móc. [HL7 FHIR R4: EpisodeOfCare](https://hl7.org/fhir/R4/episodeofcare.html)

## 3. Ba trục của mô hình tài khoản

### 3.1. Trục định danh: tài khoản của ai?

Mỗi tài khoản cần liên kết đến hồ sơ định danh hiện hành và giữ được tham chiếu nguồn lịch sử. Tài khoản do một đơn vị quản lý; đơn vị đó không đồng nghĩa với người bệnh, người nộp hay bên chịu phí.

Ví dụ:

- `P-M001`: người bệnh giả lập.
- `ACC-OP-M01`: tài khoản ngoại trú cho `ENC-OP-M01`.
- `ACC-IP-M01`: tài khoản cho đợt nội trú `IP-M01`.
- `ORG-M01`: đơn vị giả lập quản lý cả hai tài khoản.

Màn hình có thể tổng hợp hai tài khoản theo `P-M001`, nhưng vẫn phải mở được từng tài khoản để giải thích từng dòng phí. Chế độ xem tổng hợp không làm mất ranh giới nghiệp vụ ban đầu.

### 3.2. Trục phạm vi: gom theo lượt hay theo đợt?

| Lựa chọn thiết kế | Dùng trong tình huống giả lập | Điểm phải kiểm soát |
|---|---|---|
| Một tài khoản cho một lượt ngoại trú | Lượt độc lập, dễ đối chiếu trước khi kết thúc | Lịch hẹn đổi giờ không tự tạo thêm tài khoản |
| Một tài khoản cho một đợt nội trú | Nhiều khoa hoặc lượt thành phần cùng một đợt | Phải truy về lượt phát sinh và khoa thực hiện, dù cùng tài khoản |
| Tài khoản cha chỉ tổng hợp các tài khoản con | Cần báo cáo một nhóm phạm vi nhưng vẫn giữ chi tiết | Tài khoản cha không ghi lại bản sao các khoản ở tài khoản con |
| Tài khoản riêng cho giai đoạn hoặc đơn vị khác | Chỉ dùng khi quy trình cơ sở quy định rõ | Phải có quy tắc phân định và điều chuyển, không âm thầm đổi chủ khoản phí |

**Quy ước của bài:** Một dòng phí đã ghi nhận thuộc đúng một tài khoản đang có hiệu lực tại một thời điểm. Nếu nhiều bên cùng chịu khoản đó, chia bằng các dòng phân bổ trách nhiệm, không sao chép dòng phí sang nhiều tài khoản. Đây là lựa chọn thiết kế cho ví dụ, không phải ràng buộc phổ quát của mọi hệ thống hay mọi chuẩn.

Khi tính báo cáo có tài khoản cha–con, chọn một trong hai cách: lấy số tổng hợp của cha hoặc cộng các dòng ở những tài khoản ghi nhận trực tiếp. Không cộng cả tổng cha và tổng con.

### 3.3. Trục trách nhiệm: ai chịu khoản nào?

Một tài khoản có thể có nhiều bên liên quan, nhưng vai trò của họ khác nhau:

| Vai trò | Ví dụ giả lập | Không đồng nghĩa với |
|---|---|---|
| Người được phục vụ | `P-M001` | Người thực tế nộp khoản thu |
| Bên được phân bổ trách nhiệm | `NB-M01`, `BH-M01`, `DN-M01` | Đã chuyển khoản thu hoặc đã được xác định quyền lợi thật |
| Người/bên nộp thực tế trong sổ mô phỏng | `REL-M01` nộp thay `NB-M01` | Có quyền xem toàn bộ hồ sơ hoặc trở thành bên chịu phí |
| Bên bảo đảm theo thỏa thuận mô phỏng | `GUA-M01` | Tự động gánh toàn bộ dư nợ chưa xác định |
| Đơn vị quản lý tài khoản | `ORG-M01` | Bên phải trả viện phí |

Việc phân bổ cho `BH-M01` trong ví dụ chỉ dựa trên quy tắc giả lập được đề bài cho sẵn, không phải tra cứu quyền lợi bảo hiểm thật. Quan hệ thân nhân hoặc việc nộp thay cũng không tự tạo quyền truy cập dữ liệu y tế.

## 4. Tập dữ liệu tối thiểu để giải thích được số dư

Tách các nhóm dữ liệu sau thay vì lưu mọi thông tin trong một ô ghi chú của tài khoản.

| Nhóm | Dữ kiện tối thiểu đề xuất | Lý do |
|---|---|---|
| Tài khoản | Mã; người bệnh hiện hành; loại phạm vi; đơn vị quản lý; khoảng dịch vụ; trạng thái tiếp nhận phí; trạng thái đối chiếu | Biết đang gom cái gì và còn được thêm phí không |
| Liên kết phạm vi | Mã tài khoản; mã lượt/đợt; loại liên kết; hiệu lực; phiên bản | Tránh nhầm lượt ngoại trú với nội trú |
| Dòng phí | Mã dòng; tài khoản; sự kiện nguồn; mã chỉ định; mã lượt; dịch vụ; số lượng; đơn giá và phiên bản; thời điểm thực hiện và ghi nhận | Giải thích nguồn, giá trị và thời điểm phát sinh |
| Phân bổ trách nhiệm | Mã dòng phí; bên chịu; giá trị; dự kiến/xác nhận; căn cứ mô phỏng; phiên bản; người duyệt | Một tổng tiền không nói được ai chịu |
| Khoản thu mô phỏng | Mã thu; bên nộp; bên được ghi giảm nghĩa vụ; tài khoản; giá trị; trạng thái; mã tham chiếu | Phân biệt “ai nộp” với “giảm phần của ai” |
| Phân bổ khoản thu | Mã thu; tài khoản đích; bên chịu; giá trị; người thực hiện | Không dùng một khoản thu nhiều lần |
| Hoàn/điều chỉnh | Mã mới; dòng gốc; lý do; giá trị; đề nghị; duyệt; trạng thái hoàn tất mô phỏng | Giữ được chuỗi trước và sau |
| Nhật ký | Chủ thể thao tác; quyền; hành động; đối tượng/phiên bản; thời điểm; lý do; mã tương quan | Truy vết ai đã tác động vào tài khoản |

“Thời điểm phát sinh dịch vụ” và “thời điểm hệ thống nhận sự kiện” cần tách nhau. Một sự kiện đến muộn sau khi khóa đợt không được đổi ngày để chui qua khóa. Nó phải vào hàng chờ xử lý phát sinh muộn theo quyền được cấp.

Thông tin giá, nguồn, số lượng và quy tắc đã dùng phải có dấu vết phiên bản. Khi danh mục đổi giá cho tương lai, không tính lại lịch sử bằng giá hiện hành mà không có nghiệp vụ điều chỉnh rõ ràng.

FHIR R4 mô tả Account như điểm tham chiếu cho phí, thu và điều chỉnh; phép tính số dư và phân chia trách nhiệm thuộc xử lý của hệ thống viện phí. Vì vậy các bảng và công thức trong bài là **mô hình nghiệp vụ học tập**, không phải cấu trúc JSON bắt buộc của FHIR Account. [HL7 FHIR R4: Account](https://hl7.org/fhir/R4/account.html)

## 5. Tách dòng phí, nghĩa vụ và khoản thu

### 5.1. Dòng phí không phải chứng cứ đã thu

Trong bài, một khoản phí chỉ được ghi nhận khi sự kiện nguồn đạt điều kiện của quy tắc mô phỏng `RULE-M01-v1`. Yêu cầu dịch vụ đang dự kiến chưa làm tăng phí đã ghi nhận. Nếu cần hiển thị dự toán, đặt ở cột riêng và gắn nhãn “dự kiến”.

FHIR R4 phân biệt ChargeItem với giao dịch tài chính thực tế: ChargeItem cung cấp dữ liệu nguồn cho quá trình tính phí. Bài học sử dụng sự tách biệt này để tránh đồng nhất chỉ định, dòng phí và khoản thu. Không coi một trạng thái của ChargeItem là bằng chứng về dòng tiền. [HL7 FHIR R4: ChargeItem](https://hl7.org/fhir/R4/chargeitem.html)

### 5.2. Các phương trình đối chiếu của sổ mô phỏng

Chỉ xét một tài khoản, một đơn vị tính và các bản ghi đã được chấp nhận. Không đưa chứng từ nháp, sự kiện thất bại hay yêu cầu hoàn chưa hoàn tất vào số đã thu/hoàn.

```text
C = Tổng phí ghi nhận - Tổng giảm phí đã duyệt
S_p = Trách nhiệm hiện hành đã xác nhận của bên p
U = Phí chưa xác định xong bên chịu

C = Tổng(S_p) + U

M_p = Khoản thu đã phân bổ cho bên p
      - Khoản hoàn đã hoàn tất mô phỏng, ghi giảm phân bổ của bên p
D_p = S_p - M_p

H = Khoản thu ròng còn chờ phân bổ, chưa gán cho bên nào
Thu ròng trong phạm vi = Tổng(M_p) + H
```

- `D_p > 0`: phần của bên đó còn thiếu trong sổ mô phỏng.
- `D_p = 0`: đã cân phần xác nhận của bên đó, nhưng vẫn có thể còn ngoại lệ khác.
- `D_p < 0`: bên đó có số dư có cần xử lý theo quy trình mô phỏng; chưa thể gọi là “đã hoàn”.
- `U > 0`: còn trách nhiệm chưa được xác nhận; không âm thầm cộng cho người bệnh.
- `H > 0`: đã có khoản thu nhưng chưa phân bổ đầy đủ; không thể coi đã giảm nghĩa vụ của một bên cụ thể.

Không lấy `max(D_p, 0)` ngay từ đầu, vì như vậy sẽ che mất số dư có cần hoàn hoặc chuyển phân bổ. Giao diện có thể hiển thị riêng cột “còn thiếu” và “dư có”, nhưng phải giữ giá trị có dấu để đối chiếu.

Ở bài này, trách nhiệm chưa xác nhận luôn nằm trong `U`; dự kiến theo từng bên chỉ là thông tin tham khảo. Khi xác nhận thêm 100 ĐVMP cho một bên, tăng `S_p` 100 và giảm `U` 100 trong cùng thay đổi có kiểm soát.

### 5.3. Không bù trừ giữa các bên chỉ để tổng bằng không

Nếu `NB-M01` đang dư có 100 nhưng `BH-M01` còn thiếu 100, tổng `D_p` bằng không. Tài khoản vẫn chưa được đóng tài chính: cần xử lý phần dư và phần thiếu theo từng bên. Không tự chuyển tiền mô phỏng của người bệnh sang nghĩa vụ của bên bảo hiểm.

Việc điều chuyển hợp lệ, nếu có trong quy trình giả lập, cần xác định rõ nguồn, đích, giá trị, căn cứ, phê duyệt và dấu vết. Không sửa trực tiếp tổng “đã thu” ở màn hình tài khoản.

## 6. Vòng đời tài khoản: kết thúc lượt không phải hết việc viện phí

Nên mô tả tối thiểu hai chiều trạng thái độc lập:

| Chiều trạng thái | Giá trị học tập | Ý nghĩa |
|---|---|---|
| Tiếp nhận khoản phí | Chuẩn bị → Đang nhận phí → Khóa phát sinh thông thường | Kiểm soát khả năng ghi thêm dòng phí |
| Đối chiếu tài chính | Chưa đối chiếu → Đang đối chiếu → Còn ngoại lệ/Còn dư nợ → Đã đóng tài chính | Kiểm soát nghĩa vụ, thu, hoàn và công việc còn lại |

Các nhãn này là trạng thái nội bộ đề xuất, không phải bộ mã FHIR Account.status. Khi tích hợp, phải có bảng ánh xạ và quy tắc giữ thông tin không biểu diễn được trực tiếp.

```mermaid
flowchart TD
    A["Tiếp nhận hợp lệ"] --> B["Mở hoặc tìm tài khoản đúng phạm vi"]
    B --> C["Nhận dòng phí và kiểm tra nguồn"]
    C --> D["Phân bổ trách nhiệm theo quy tắc mô phỏng"]
    D --> E["Đối chiếu thu và hoàn mô phỏng"]
    E --> F{"Đã kết thúc hoạt động của lượt hoặc đợt?"}
    F -->|Chưa| C
    F -->|Rồi| G["Khóa phát sinh thông thường"]
    G --> H{"Còn nợ, dư có, khoản chờ hoặc ngoại lệ?"}
    H -->|Có| I["Giữ mở đối chiếu và giao người xử lý"]
    I --> E
    H -->|Không| J["Đóng tài chính, lưu ảnh chụp đối chiếu"]
```

**Điều kiện đóng tài chính trong ví dụ:** `U = 0`, `H = 0`, từng `D_p = 0`, không còn yêu cầu hoàn chưa xử lý, không còn sự kiện phí chờ kiểm tra hoặc tranh chấp, và đã có người có quyền xác nhận đối chiếu. Tổng số dư bằng không chỉ là một điều kiện, không thay thế các điều kiện còn lại.

Khi cần điều chỉnh sau đóng, không xóa dấu vết lần đóng trước. Ghi nhận hồ sơ điều chỉnh có liên kết lần đóng, yêu cầu phê duyệt và phạm vi được mở lại. Thời điểm xuất viện, hoàn tất lượt, khóa phát sinh và đóng tài chính là các mốc khác nhau.

## 7. Sản phẩm mẫu: một người bệnh, hai phạm vi viện phí

### 7.1. Dữ kiện và giả định

Cơ sở giả lập `ORG-M01` sử dụng quy tắc học tập `RULE-M01-v1`:

- `P-M001` có lịch hẹn `APT-M01`, sau đó được tiếp nhận thành lượt `ENC-OP-M01`.
- Tài khoản ngoại trú `ACC-OP-M01` đã có 150 ĐVMP, toàn bộ thuộc `NB-M01`, đã thu mô phỏng và đối chiếu đủ 150; tài khoản này không nhập vào các bảng nội trú dưới đây.
- Một nghiệp vụ tiếp nhận nội trú riêng tạo đợt `IP-M01`, lượt tổng `ENC-IP-M01` và tài khoản `ACC-IP-M01`.
- Chuyển giữa các đơn vị trong cùng `IP-M01` giữ nguyên `ACC-IP-M01`; mỗi dòng phí vẫn ghi đơn vị và lượt thành phần phát sinh.
- `NB-M01` là phần người bệnh, `BH-M01` là bên bảo hiểm giả lập, `DN-M01` là bên tài trợ giả lập. Các giá trị trách nhiệm trong bảng là dữ kiện **đã xác nhận trong bài**, không tính từ một chính sách bảo hiểm thật.
- Chỉ dịch vụ đạt điều kiện ghi nhận của quy tắc mô phỏng mới vào sổ. Mọi số lượng đều bằng 1; không có giảm giá hay yếu tố thuế trong bài toán.

### 7.2. Ghi nhận bốn dòng phí của tài khoản nội trú

| Dòng phí | Chỉ định nguồn | Dịch vụ mô phỏng | Phí, ĐVMP | NB-M01 | BH-M01 | DN-M01 |
|---|---|---|---:|---:|---:|---:|
| CH-M01 | ORD-M01 | SV-A | 200 | 100 | 100 | 0 |
| CH-M02 | ORD-M02 | SV-B | 800 | 200 | 600 | 0 |
| CH-M03 | ORD-M03 | SV-C | 1.000 | 300 | 500 | 200 |
| CH-M04 | ORD-M04 | SV-D | 400 | 400 | 0 | 0 |
| **Tổng** | | | **2.400** | **1.000** | **1.200** | **200** |

Kiểm tra theo dòng và theo cột: tổng trách nhiệm từng dòng bằng phí dòng đó; tổng trách nhiệm cả tài khoản là `1.000 + 1.200 + 200 = 2.400`. Tại thời điểm này `U = 0`.

Giả sử sổ mô phỏng đã ghi các khoản thu sau, đều phân bổ hết, không có khoản đang chờ hay thất bại:

| Bên chịu | Trách nhiệm S_p | Thu ròng đã phân bổ M_p | D_p = S_p - M_p |
|---|---:|---:|---:|
| NB-M01 | 1.000 | 1.000 | 0 |
| BH-M01 | 1.200 | 700 | 500 |
| DN-M01 | 200 | 200 | 0 |
| **Tổng** | **2.400** | **1.900** | **500** |

Kết luận đúng: phần đã xác nhận của người bệnh đã cân; bên `BH-M01` còn thiếu 500 trong sổ mô phỏng. Kết luận sai: “người bệnh còn nợ 500”. Dù hoạt động nội trú đã kết thúc, tài khoản vẫn mở đối chiếu vì còn phần của `BH-M01`.

### 7.3. Hủy dịch vụ đã ghi phí và đã thu mô phỏng

Về sau, nhân sự nghiệp vụ xác nhận `ORD-M04` đã bị ghi nhận nhầm vào nhóm đủ điều kiện tính phí; dịch vụ `SV-D` không được thực hiện. Quy tắc giả lập cho phép giảm toàn bộ 400 sau phê duyệt. Đây là dữ kiện vận hành, không đánh giá tính cần thiết chuyên môn của dịch vụ.

Chuỗi xử lý cần tách rõ:

1. Người có quyền ghi nhận lý do hủy và liên kết `ORD-M04`, `CH-M04`.
2. Người duyệt độc lập chấp nhận giảm phí 400 ĐVMP.
3. Tạo dòng điều chỉnh `ADJ-M04` giá trị `-400`, tham chiếu `CH-M04`; không xóa `CH-M04`.
4. Ghi phiên bản phân bổ mới, giảm phần `NB-M01` 400; phần hai bên còn lại không đổi.
5. Sau giảm phí nhưng trước hoàn, `NB-M01` có `S = 600`, `M = 1.000`, nên `D = -400`. Hiển thị “dư có 400, yêu cầu hoàn đang xử lý”, không hiển thị “đã hoàn 400”.
6. Khi quy trình hoàn mô phỏng thực sự được xác nhận hoàn tất, ghi bản ghi `REF-M04` 400, liên kết khoản thu gốc và lần phê duyệt. Khi đó `M_NB = 1.000 - 400 = 600`.

Đối chiếu **sau khi hoàn mô phỏng đã hoàn tất**:

| Bên chịu | Trách nhiệm sau điều chỉnh | Thu ròng sau hoàn | Còn thiếu/dư có |
|---|---:|---:|---:|
| NB-M01 | 600 | 600 | 0 |
| BH-M01 | 1.200 | 700 | 500 |
| DN-M01 | 200 | 200 | 0 |
| **Tổng** | **2.000** | **1.500** | **500** |

Kiểm tra: phí ròng `2.400 - 400 = 2.000`; thu ròng `1.900 - 400 = 1.500`; chênh lệch 500 đúng bằng phần của `BH-M01`. Tài khoản vẫn chưa đủ điều kiện đóng tài chính. Bảng này không bao gồm 150 của tài khoản ngoại trú.

Nếu cần tổng hợp hai tài khoản sau hoàn: phí ròng là `150 + 2.000 = 2.150`, thu ròng là `150 + 1.500 = 1.650`, còn thiếu vẫn là 500. Không cộng thêm lần nữa giá trị tổng hợp của một tài khoản cha.

### 7.4. Điểm thiết kế phải chốt với đơn vị vận hành

- `ORD-M04` được xác nhận hủy bởi vai trò nào và bằng trạng thái/sự kiện nào?
- Sự kiện hủy đến trước hay sau khi đã khóa phát sinh? Ai được duyệt điều chỉnh sau khóa?
- Bản ghi giảm phí và bản ghi hoàn được liên kết ra sao để không lẫn hai bước?
- Nếu hoàn mô phỏng thất bại, ai phụ trách, trạng thái nào hiển thị và số dư có còn nguyên không?
- Nếu khoản thu gốc do `REL-M01` nộp thay, dữ kiện nào chứng minh người/bên nhận hoàn được phép? Không mặc định người nộp thay có quyền chọn người nhận khác.
- Màn hình tổng hợp có giữ được bộ lọc tài khoản, bên chịu và mốc thời gian đối chiếu không?

### 7.5. Bộ quy tắc đầu ra và lý do thiết kế

Sản phẩm của ca này gồm liên kết phạm vi ở mục 7.1, hai bảng đối chiếu trước/sau ở mục 7.2–7.3 và bảng quyết định dưới đây. Các dòng diễn tiến từ tiếp nhận đến xử lý ngoại lệ và bàn giao đối chiếu; ca kết thúc ở **tài khoản còn mở đúng lý do**, không giả lập thêm khoản thu 500 chưa được đề bài cung cấp.

| Mốc và điều kiện đã xác nhận | Hành động được chấp nhận trong sổ mô phỏng | Kết quả phải quan sát được |
|---|---|---|
| Có `ENC-OP-M01` hợp lệ | Tìm/mở `ACC-OP-M01`, liên kết đúng lượt | Phí và thu 150 thuộc ngoại trú, không nhập vào `ACC-IP-M01` |
| Có tiếp nhận nội trú `IP-M01` riêng | Tìm/mở `ACC-IP-M01`; nhận bốn dòng phí có nguồn | `C = 2.400`; trách nhiệm NB/BH/DN lần lượt 1.000/1.200/200; `U = 0` |
| Thu mô phỏng đã hoàn tất và phân bổ hết | Ghi `M_NB = 1.000`, `M_BH = 700`, `M_DN = 200`; `H = 0` | BH còn thiếu 500, không chuyển sang phần NB |
| `ORD-M04` hủy; giảm 400 đã được người khác duyệt | Giữ `CH-M04`, thêm `ADJ-M04 = -400` và phiên bản trách nhiệm mới | `C = 2.000`; NB dư có 400; chưa giảm số đã thu ròng |
| Yêu cầu hoàn đang chờ hoặc thất bại | Giữ trạng thái ngoại lệ, giao người theo dõi; chưa ghi hoàn tất | NB vẫn dư có 400, không hiển thị đã hoàn và không đóng tài chính |
| `REF-M04` hoàn tất đúng một lần | Ghi hoàn mô phỏng 400 có liên kết khoản thu gốc và phê duyệt | Thu ròng nội trú 1.500; NB/DN cân; BH còn thiếu 500 |
| Hoạt động nội trú đã kết thúc | Khóa phát sinh thông thường, bàn giao người phụ trách đối chiếu BH | Giữ mở đối chiếu vì `D_BH = 500`; ảnh chụp đối chiếu ghi rõ tài khoản và mốc chốt |

Bốn lựa chọn thiết kế cần giải thích được:

1. **Tách phạm vi ngoại trú và nội trú:** Giữ nguyên nguồn của 150 ngoại trú nên bảng nội trú không bị tăng thành 2.550 trước giảm. Chế độ tổng hợp chỉ cộng các tài khoản ghi nhận trực tiếp một lần.
2. **Phân bổ theo dòng và phiên bản:** `CH-M04` chỉ thuộc NB nên giảm đúng 400 phần NB; không giảm đều theo tỷ lệ tổng tài khoản và không tác động BH/DN.
3. **Tách giảm phí khỏi hoàn mô phỏng:** Chấp nhận `ADJ-M04` làm giảm `S_NB`, còn `M_NB` chỉ giảm khi `REF-M04` hoàn tất. Khoảng trung gian dư có 400 vì vậy được giải thích và không biến mất khi hoàn thất bại.
4. **Đóng theo từng bên và ngoại lệ:** BH thiếu 500 nên kết thúc đợt không tự đóng tài chính. Quyền duyệt độc lập và nhật ký nguồn cho phép kiểm tra quyết định mà không cho nhân viên viện phí xem toàn văn kết quả.

## 8. Bốn ngoại lệ bắt buộc kiểm chứng bằng dữ liệu giả lập

### 8.1. Đặt trùng lịch không được tự nhân đôi viện phí

`APT-M01` và `APT-M02` có dấu hiệu trùng người bệnh, thời gian và dịch vụ. Tiếp nhận phải kiểm tra đây là trùng thao tác hay hai nhu cầu thật. Chưa có kết luận thì không tự hủy một lịch và không dùng việc có hai lịch làm căn cứ sinh hai khoản phí.

Nếu hai yêu cầu tiếp nhận cùng đến cho cùng một lượt hợp lệ, cơ chế chống xử lý lặp cần trả lại cùng tài khoản của phạm vi đã xác định. Khóa chống lặp không chỉ gồm tên người bệnh và ngày, vì một người có thể có hai lượt hợp lệ cùng ngày.

Sau xác nhận lịch trùng, lịch bị hủy giữ lý do và liên kết đến lịch được giữ. Các khoản phí chỉ được giải quyết theo nguồn thực tế của từng khoản. Nếu đã tồn tại hai tài khoản có giao dịch, mở hồ sơ xử lý trùng; không xóa một tài khoản chỉ vì nhìn giống nhau.

### 8.2. Gộp hồ sơ người bệnh không tự gộp tài khoản

Giả sử `P-M099` được nghi là hồ sơ trùng của `P-M001`. Việc gộp cần người có thẩm quyền xác minh, phê duyệt, lưu định danh trước–sau và nhật ký. Không tự gộp bằng so khớp tên hoặc số điện thoại.

Sau gộp đã duyệt:

- Tài khoản tra cứu theo định danh hiện hành `P-M001` nhưng vẫn truy ngược được mã nguồn `P-M099`.
- `ACC-OP-M01` và `ACC-IP-M01` tiếp tục tách riêng theo phạm vi.
- Không cộng lại khoản thu đã có, không tự chuyển bên chịu, không tái tạo dòng phí.
- Nếu một dòng phí gắn nhầm tài khoản, phải có nghiệp vụ điều chỉnh liên kết được duyệt, không sửa hàng loạt mọi dữ liệu của hai hồ sơ.

Phê duyệt gộp định danh và phê duyệt điều chuyển tài chính là hai quyền khác nhau. Người quản trị định danh không vì thế được hoàn khoản thu hoặc sửa phân bổ trách nhiệm.

### 8.3. Hủy dịch vụ sau thu phải giữ cả lịch sử phí lẫn lịch sử hoàn

Tình huống `CH-M04` minh họa ba sự kiện độc lập: xác nhận hủy nguồn, giảm phí đã duyệt và hoàn mô phỏng đã hoàn tất. Một dấu “đã hủy” không thể thay cho cả ba.

Sự kiện hủy gửi lặp lại cùng mã chỉ được áp dụng một lần. Tổng giảm cho dòng gốc không được vượt phần còn có thể giảm của dòng; tổng hoàn liên quan không được vượt khoản thu hợp lệ còn có thể hoàn theo hồ sơ mô phỏng. Nếu cần điều chỉnh khác bản chất, phải mở yêu cầu riêng có giải thích, không tiếp tục lặp lệnh cũ.

### 8.4. Điều chỉnh kết quả không tự làm phát sinh phí lần hai

`RES-M03-v1` và `RES-M03-v2` cùng thuộc `ORD-M03`; bản `v2` là kết quả điều chỉnh có lý do, người xác nhận và liên kết đến `v1`. Bài không đưa nội dung chuyên môn của kết quả.

Hệ thống phải giữ được bản hiện hành và lịch sử, đồng thời giới hạn ai được xem từng phần. Sự kiện phát hành `v2` không tạo thêm `CH-M03` chỉ vì có phiên bản kết quả mới. Nếu bộ phận vận hành xác nhận một sự kiện dịch vụ mới thực sự phát sinh, đó phải là nguồn riêng được kiểm tra theo quy tắc viện phí, không suy ra từ số phiên bản kết quả.

Nhật ký viện phí chỉ cần mã kết quả, phiên bản và liên kết được cấp quyền; không chép toàn bộ nội dung kết quả vào ghi chú thu phí.

## 9. Kiểm soát xử lý lặp, cập nhật đồng thời và điều chuyển

### 9.1. Chống xử lý lặp theo sự kiện nguồn

Một sự kiện hoàn thành mô phỏng có thể được gửi lại do mất kết nối. Cần nhận diện bằng mã nguồn ổn định, không phát sinh dòng phí mới chỉ vì lần gửi lại có thời điểm nhận khác.

Ví dụ khóa nghiệp vụ: `hệ thống nguồn + mã sự kiện + loại hành động`. Nếu cùng khóa và cùng nội dung đã được xử lý, trả lại kết quả cũ. Nếu cùng khóa nhưng số lượng hoặc tài khoản khác, chặn để kiểm tra xung đột; không ghi đè âm thầm. Phiên bản mới là một yêu cầu thay đổi có nguồn gốc, không tự nhiên trở thành một khoản phí bổ sung.

### 9.2. Không ghi một nửa thao tác điều chỉnh

Với giảm `CH-M04`, khoản giảm phí và thay đổi phân bổ trách nhiệm phải nhất quán: hoặc cùng được chấp nhận, hoặc chưa tác động số dư chính thức. Nếu hai người cùng duyệt, kiểm tra phiên bản hiện hành để tránh giảm hai lần.

Hoàn mô phỏng là bước riêng có thể hoàn tất muộn. Không bắt mọi bước phải nằm trong một giao dịch dữ liệu duy nhất; thay vào đó cần trạng thái trung gian, mã tương quan, cách khôi phục khi lỗi và báo cáo ngoại lệ.

### 9.3. Điều chuyển khác với sao chép

Nếu chứng minh một khoản phí đang gắn sai tài khoản, quy trình học tập có thể dùng giảm ở tài khoản nguồn và tăng tương ứng ở tài khoản đích, cùng mã điều chuyển được duyệt. Cần bảo đảm:

1. Tổng phí toàn phạm vi không tăng chỉ vì điều chuyển.
2. Trách nhiệm của các bên được xử lý rõ, không mất đi ở nguồn mà chưa có ở đích.
3. Khoản thu không tự chạy theo dòng phí; phân bổ khoản thu cần bước riêng và không dùng trùng.
4. Báo cáo đang chạy tại thời điểm chuyển thấy trạng thái “đang xử lý”, không nhầm là đã đối chiếu hoàn tất.
5. Truy vết được nguồn, đích, lý do, người đề nghị, người duyệt và phiên bản.

Không áp dụng cách điều chuyển này như một chuẩn kế toán hoặc quy định chứng từ thật. Đây là mô hình kiểm chứng tính bảo toàn và lịch sử trong bài học.

## 10. Quyền truy cập gắn với từng thao tác

| Vai trò giả lập | Được làm trong phạm vi được cấp | Không được tự làm |
|---|---|---|
| Tiếp nhận | Tìm tài khoản đúng lượt/đợt; xem trạng thái hành chính tối thiểu | Gộp hồ sơ chưa duyệt; sửa trách nhiệm tài chính đã xác nhận |
| Bộ phận thực hiện dịch vụ | Cung cấp trạng thái thực hiện/hủy, mã nguồn và bằng chứng vận hành | Sửa khoản thu; quyết định quyền lợi bảo hiểm; hoàn khoản thu |
| Nhân viên viện phí | Lập phân bổ, ghi khoản thu mô phỏng, đề nghị điều chỉnh trong tài khoản được giao | Tự duyệt yêu cầu giảm/hoàn do mình tạo |
| Người duyệt tài chính | Duyệt giảm, hoàn, điều chuyển và đóng theo phạm vi thẩm quyền | Xóa bản gốc hoặc dùng quyền duyệt để xem dữ liệu ngoài mục đích |
| Nhân sự đối chiếu bên chịu phí | Xem các dòng và căn cứ cần thiết cho bên mình phụ trách | Xem toàn bộ tài khoản của bên khác hoặc toàn văn kết quả không cần thiết |
| Quản trị định danh | Xử lý hồ sơ trùng theo quy trình phê duyệt | Tự hợp nhất số dư, hoàn khoản thu hoặc đổi người nhận hoàn |
| Kiểm tra nội bộ | Đọc lịch sử và báo cáo theo phạm vi được cấp | Sửa lịch sử hoặc dùng tài khoản chung để thao tác |

Quyền cần kiểm tra tại nơi xử lý hành động, không chỉ ẩn nút trên giao diện. Quyền xem chi tiết tài chính, xem dữ liệu dịch vụ và xem nội dung kết quả là các quyền khác nhau. Người nộp thay được cấp chứng từ hoặc thông tin nào phải dựa vào ủy quyền và phạm vi cho phép của hệ thống, không dựa vào việc họ biết mã người bệnh.

Nhật ký giảm `CH-M04` cần đủ thông tin giải thích thay đổi, nhưng không lưu bí mật xác thực, dữ liệu thanh toán thật hay nội dung y tế không phục vụ đối chiếu. Tài khoản thử nghiệm của bài chỉ dùng định danh và giá trị giả lập.

## 11. Các tiêu chí nghiệm thu theo kết quả quan sát được

| Ca kiểm chứng | Hành động với dữ liệu giả lập | Kết quả mong đợi |
|---|---|---|
| Hai lần tiếp nhận cùng yêu cầu hợp lệ | Gửi lại cùng mã yêu cầu tạo tài khoản cho `ENC-IP-M01` | Trả lại `ACC-IP-M01`; không tăng số tài khoản hợp lệ của phạm vi |
| Hai lượt thật trong cùng ngày | Tiếp nhận hai mã lượt riêng đã được xác nhận | Không bị gộp chỉ vì cùng người bệnh và ngày |
| Phí nguồn gửi lại | Gửi lại sự kiện tạo `CH-M02` cùng khóa và nội dung | Tổng phí vẫn 2.400 trước điều chỉnh; chỉ có một lần ghi nhận hợp lệ cho sự kiện |
| Phân bổ chưa xác nhận | Trên một bản sao kiểm thử độc lập, chuyển 100 trách nhiệm từ trạng thái xác nhận sang chờ | `U` tăng 100, tổng trách nhiệm xác nhận giảm 100; tổng phí không đổi; không tự tăng phần người bệnh |
| Giảm đã duyệt, hoàn chưa xong | Chấp nhận `ADJ-M04`, chưa hoàn tất `REF-M04` | Phí 2.000; NB dư có 400; không báo đã hoàn; chưa được đóng tài chính |
| Hoàn đã hoàn tất mô phỏng | Xác nhận `REF-M04` đúng một lần | Thu ròng 1.500; phần BH còn thiếu 500; phần NB bằng 0 |
| Hoàn gửi lại | Gửi lại đúng sự kiện hoàn `REF-M04` | Không hoàn lần hai; số thu ròng vẫn 1.500 |
| Kết quả có phiên bản mới | Phát hành `RES-M03-v2` thay thế `v1` cùng chỉ định | Giữ hai phiên bản để truy vết; không có dòng phí mới do riêng việc đổi phiên bản |
| Gộp định danh được duyệt | Liên kết hồ sơ trùng về mã hiện hành | Tìm được các tài khoản cũ; không nhân đôi phí, khoản thu hoặc tự gộp phạm vi |
| Người không có quyền duyệt | Nhân viên tạo yêu cầu thử tự duyệt hoàn | Bị từ chối; số dư không đổi; có dấu vết lần từ chối phù hợp |

Mỗi ca chạy trên bản dữ liệu kiểm thử độc lập nếu có thay đổi giả định. Không cộng dồn ca “chuyển 100 sang chờ” vào bảng kết quả hoàn ở mục 7.3.

## Lỗi thường gặp và cách sửa

| Biểu hiện sai | Nguyên nhân/hệ quả thực tế | Cách sửa cụ thể trong mô hình nghiệp vụ |
|---|---|---|
| Dùng mã người bệnh làm mã tài khoản duy nhất | Không tách được nhiều lượt và đợt | Cấp mã tài khoản riêng: `P-M001` liên kết cả `ACC-OP-M01` và `ACC-IP-M01`, mỗi tài khoản có phạm vi rõ |
| Mở tài khoản mới sau mỗi lần chuyển khoa | Thu và phí bị rải sai, khó đóng đợt | Chốt ranh giới `IP-M01`; giữ `ACC-IP-M01` và ghi mã lượt thành phần/khoa tại từng dòng |
| Chỉ lưu tỷ lệ ở đầu tài khoản | Không diễn đạt được mỗi dịch vụ có bên chịu khác nhau | Lưu phân bổ theo dòng và phiên bản; giảm `CH-M04` chỉ giảm 400 phần NB, không chia lại cho BH/DN |
| Có tên bên bảo hiểm là coi như đã xác nhận | Che phần chưa rõ trách nhiệm do nhầm dự kiến với xác nhận | Tách trạng thái dự kiến, xác nhận, tranh chấp; phần 100 chưa xác nhận ở `U`, không tự đưa vào `S_BH` hay `S_NB` |
| Gộp người nộp với bên chịu phí | Giảm sai nghĩa vụ, có nguy cơ lộ thông tin | Lưu `REL-M01` là bên nộp, `NB-M01` là bên được phân bổ khoản thu; kiểm tra quyền xem riêng |
| Xóa dòng phí khi hủy | Không giải thích được khoản đã thu và đã hoàn | Giữ `CH-M04`; thêm `ADJ-M04 = -400` tham chiếu gốc, lưu phê duyệt và `REF-M04` riêng |
| Đổi kết quả là tính phí lại | Tăng phí trùng theo phiên bản kết quả | Liên kết `RES-M03-v2` vào cùng `ORD-M03`; không tạo thêm `CH-M03` nếu chưa có sự kiện dịch vụ mới hợp lệ |
| Đánh dấu hoàn tất ngay khi gửi yêu cầu hoàn | Số thu ròng giảm trước khi có xác nhận | Khi hoàn đang chờ, giữ `M_NB = 1.000`; chỉ đổi thành 600 sau xác nhận hoàn mô phỏng 400 đúng một lần |
| Tổng số dư bằng không là đóng | Che khoản dư của một bên và thiếu của bên khác | Kiểm từng `D_p`, `U`, `H` và hàng chờ; NB dư 100/BH thiếu 100 vẫn không được đóng |
| Gộp hồ sơ là gộp cả lịch sử viện phí | Mất ranh giới lượt và giao dịch do đồng nhất gộp định danh với điều chuyển | Sau phê duyệt gộp `P-M099` về `P-M001`, giữ mã tài khoản, mã nguồn cũ và các khoản đã có; điều chuyển cần phê duyệt riêng |

## Bài thực hành

Mọi giá trị bên dưới tính bằng **ĐVMP**. Bốn bài độc lập với nhau và với sản phẩm mẫu; không cộng dồn dữ liệu giữa các bài.

### Bài 1. Phân ranh giới tài khoản

**Đầu vào:** `P-A01` có lịch `APT-A01`; `APT-A02` đã được nhân sự xác nhận là bản đặt trùng và hủy có lưu liên kết. Chỉ có một lượt ngoại trú hợp lệ `ENC-A01`, phát sinh `CH-A01 = 120`. Sau đó có đợt nội trú riêng `IP-A01`, gồm lượt tổng `ENC-A02` và lượt thành phần `ENC-A03`; hai dòng phí `CH-A02 = 180`, `CH-A03 = 220` lần lượt gắn các lượt này. Quy ước: một tài khoản cho lượt ngoại trú, một tài khoản cho cả đợt nội trú; tài khoản cha nếu có chỉ tổng hợp, không ghi phí. Cả ba dòng đã đủ điều kiện ghi nhận; không có giảm phí.

**Đầu ra:** Lập bảng tài khoản–phạm vi–dòng phí–tổng phí; xác định số tài khoản ghi nhận trực tiếp cần có. Nêu giá trị tổng hợp theo `P-A01` và cách ngăn lịch trùng hoặc tài khoản cha làm tổng tăng hai lần.

### Bài 2. Tách trách nhiệm chưa rõ và khoản thu chưa phân bổ

**Đầu vào:** Tài khoản độc lập `ACC-B01` có `C = 600`, `S_NB = 200`, `S_BH = 250`, `U = 150`. Thu mô phỏng đã hoàn tất gồm `M_NB = 200`, `M_BH = 100`, `H = 80`; chưa có hoàn. Sau đó người có quyền xác nhận thêm 100 trong `U` thuộc BH và phân bổ 80 trong `H` cho BH. Hai thay đổi có nguồn và phiên bản rõ; không phát sinh phí hay khoản thu mới.

**Đầu ra:** Lập bảng trước/sau cho `C`, `S_NB`, `S_BH`, `U`, `M_NB`, `M_BH`, `H`, `D_NB`, `D_BH`; kiểm hai bất biến ở mục 5.2. Nêu tài khoản còn thiếu điều kiện đóng nào và vì sao không được tính 80 vào `M_BH` trước khi phân bổ.

### Bài 3. Theo dõi giảm phí và hoàn một phần

Xét tài khoản khác `ACC-PRACTICE-M01`, hoàn toàn độc lập với tình huống trên. Phí đã xác nhận là 900 ĐVMP: `NB-X` chịu 400, `BH-X` chịu 500. Khoản thu mô phỏng đã phân bổ là NB 400 và BH 300; không có khoản chờ, không có hoàn.

Một dòng phí 150 chỉ thuộc phần NB được chấp nhận giảm toàn bộ. Quy trình hoàn mô phỏng mới hoàn tất 100 trong số 150 được duyệt, 50 còn đang chờ. Không phát sinh nghiệp vụ nào khác.

Hãy lập bảng trách nhiệm, thu ròng và số dư có dấu theo từng bên ở ba mốc: trước giảm; sau giảm nhưng chưa hoàn; sau hoàn một phần 100. Sau đó xác định:

1. Phí ròng, thu ròng và phần còn thiếu/dư có của từng bên tại mốc cuối.
2. Vì sao không được lấy khoản BH còn thiếu để bù phần NB còn chờ hoàn?
3. Cần giữ liên kết và trạng thái nào để gửi lại sự kiện hoàn 100 không làm giảm thêm số thu ròng?
4. Tài khoản có được đóng tài chính không, và công việc còn lại thuộc vai trò nào?

Tự kiểm tra bằng hai bất biến: tổng trách nhiệm bằng phí ròng; tổng thu ròng của các bên bằng tổng thu mô phỏng trừ phần hoàn đã hoàn tất. Khoản 50 đang chờ không được trừ vào số đã thu ròng.

### Bài 4. Thiết kế bảng quyết định cho sự kiện và quyền

**Đầu vào:** `ACC-D01` thuộc `ENC-D01`, hiện tra cứu theo `P-D01`; hồ sơ cũ `P-D09` đã được gộp định danh về `P-D01` sau xác minh và phê duyệt, giữ dấu vết. Tài khoản có phí 300, NB/BH mỗi bên chịu 150 và đã thu đủ phần đó; `U = H = 0`. Dòng phí duy nhất `CH-D01` liên kết chỉ định `ORD-D01`, sự kiện nguồn `SRC-D01`. Hoạt động đã kết thúc và đã khóa phát sinh thông thường; chưa đóng tài chính. Sau đó nhận lần lượt:

1. Gửi lại `SRC-D01` cùng loại hành động, cùng nội dung và mã tài khoản.
2. Kết quả `RES-D01-v2` thay thế `v1` của cùng `ORD-D01`, có lý do, người xác nhận và liên kết phiên bản; không có dịch vụ mới.
3. Người tạo yêu cầu thử tự duyệt hoàn 50, không có quyền duyệt độc lập.
4. Sự kiện nguồn mới `SRC-D02` đề nghị ghi thêm phí 40 cho lượt cũ nhưng đến sau khóa, chưa được xét duyệt phát sinh muộn.

**Đầu ra:** Lập bảng cho từng sự kiện với quyết định chấp nhận/từ chối/chờ, tác động tới phí và thu ròng chính thức, liên kết/nhật ký phải giữ, vai trò cần xử lý tiếp. Nêu cách tra cứu tài khoản từ mã định danh cũ và quyết định có được đóng sau bốn sự kiện hay không. Không tự giả lập phê duyệt, hoàn hoặc thu mới.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

### Bài 1

| Tài khoản đề xuất | Phạm vi | Dòng phí | Tổng phí |
|---|---|---|---:|
| `ACC-A-OP` | `ENC-A01` | `CH-A01` | 120 |
| `ACC-A-IP` | `IP-A01`, liên kết `ENC-A02` và `ENC-A03` | `CH-A02`, `CH-A03` | 400 |

Cần **hai tài khoản ghi nhận trực tiếp**. Tổng theo người bệnh là `120 + 400 = 520`. `APT-A02` chỉ là lịch trùng đã hủy, không có lượt/dòng phí hợp lệ riêng nên không tạo thêm tài khoản hoặc phí từ lịch đó. Nếu có tài khoản cha hiển thị 520, báo cáo lấy tổng cha **hoặc** cộng hai con, không cộng `520 + 120 + 400`. Dòng phí nội trú vẫn giữ lượt thành phần để truy nguyên dù cùng tài khoản.

### Bài 2

| Đại lượng | Trước thay đổi | Sau xác nhận và phân bổ |
|---|---:|---:|
| `C` | 600 | 600 |
| `S_NB` | 200 | 200 |
| `S_BH` | 250 | 350 |
| `U` | 150 | 50 |
| `M_NB` | 200 | 200 |
| `M_BH` | 100 | 180 |
| `H` | 80 | 0 |
| `D_NB` | 0 | 0 |
| `D_BH` | 150 | 170 |

Trước: `200 + 250 + 150 = 600`; thu ròng `200 + 100 + 80 = 380`. Sau: `200 + 350 + 50 = 600`; thu ròng `200 + 180 + 0 = 380`. Không phát sinh tiền mô phỏng mới: chỉ chuyển 100 từ `U` sang trách nhiệm BH và 80 từ `H` sang khoản thu đã phân bổ cho BH. `D_BH` tăng ròng 20 vì trách nhiệm tăng 100 trong khi khoản thu phân bổ chỉ tăng 80. Chưa được đóng vì còn `U = 50` và BH còn thiếu 170. Trước phân bổ, 80 chưa có bên đích được xác nhận; đưa sớm vào `M_BH` sẽ thể hiện sai nghĩa vụ đã giảm.

### Bài 3

| Mốc | `C` | `S_NB` | `M_NB` | `D_NB` | `S_BH` | `M_BH` | `D_BH` | Tổng thu ròng |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Trước giảm | 900 | 400 | 400 | 0 | 500 | 300 | 200 | 700 |
| Sau giảm, chưa hoàn | 750 | 250 | 400 | -150 | 500 | 300 | 200 | 700 |
| Sau hoàn một phần 100 | 750 | 250 | 300 | -50 | 500 | 300 | 200 | 600 |

1. Mốc cuối: phí ròng `900 - 150 = 750`, trách nhiệm `250 + 500 = 750`; thu ròng `700 - 100 = 600`. NB còn dư có 50, BH còn thiếu 200. Tổng số dư có dấu là 150 nhưng không thể thay cho hai công việc riêng này.
2. Không tự bù vì hai phần thuộc hai bên và hai trách nhiệm khác nhau. Khoản hoàn NB còn chờ không phải khoản thu đã phân bổ cho BH; đổi như vậy làm mất lịch sử và vượt căn cứ được duyệt.
3. Giữ mã hoàn thành của phần 100, mã khoản thu gốc, yêu cầu hoàn 150, phê duyệt, bên NB, tài khoản, trạng thái và khóa chống lặp `nguồn + mã sự kiện + loại hành động`. Gửi lại đúng phần 100 trả kết quả cũ; phần 50 còn chờ có định danh/theo dõi riêng, chưa làm giảm `M_NB`.
4. Chưa được đóng. Nhân sự viện phí theo dõi phần hoàn mô phỏng 50; người có quyền duyệt/xác nhận xử lý theo phạm vi được giao; nhân sự đối chiếu BH theo dõi phần 200. Không được tự ghi hai phần này hoàn tất chỉ để đóng tài khoản.

### Bài 4

| Sự kiện | Quyết định và tác động chính thức | Liên kết, nhật ký và công việc tiếp |
|---|---|---|
| Gửi lại `SRC-D01` | Nhận diện xử lý lặp, trả kết quả cũ; phí và thu ròng vẫn 300 | Giữ khóa nguồn, kết quả đã xử lý và mã `CH-D01`; không tạo dòng mới |
| `RES-D01-v2` | Nhận liên kết phiên bản theo quyền; không tăng phí hay thay khoản thu | Giữ `v1`, `v2`, lý do, người xác nhận và `ORD-D01`; người xem viện phí chỉ thấy tham chiếu tối thiểu được cấp quyền |
| Tự duyệt hoàn 50 | Từ chối duyệt; không giảm thu ròng, không coi là đã hoàn | Ghi yêu cầu, chủ thể và lần từ chối; yêu cầu chỉ đi tiếp qua người có thẩm quyền độc lập nếu hợp lệ |
| `SRC-D02` đến sau khóa | Đưa vào hàng chờ phát sinh muộn; chưa cộng 40 vào phí chính thức | Giữ mã nguồn, thời điểm thực hiện/nhận, tài khoản và lý do; giao vai trò được quyền xét phát sinh muộn |

Tra theo `P-D09` phải qua liên kết định danh đã duyệt tới `P-D01` và tìm lại `ACC-D01`; không tạo lại tài khoản, phí hay khoản thu vì đổi định danh. Sau bốn sự kiện, `C = 300`, tổng thu ròng 300, mỗi bên `D_p = 0`, `U = H = 0` nhưng **chưa được đóng** do `SRC-D02` còn chờ xét và yêu cầu hoàn cần kết luận nghiệp vụ phù hợp. Từ chối quyền tự duyệt không tự xóa yêu cầu gốc. Cần xử lý dứt điểm các ngoại lệ, đối chiếu lại và có người có quyền xác nhận đóng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `REL-M01` nộp thay NB không tự trở thành bên chịu trách nhiệm hoặc được xem toàn văn kết quả?
2. Chỉ định đã tạo, ChargeItem đã có và khoản thu đã hoàn tất có chứng minh cùng một sự kiện không? Phải kiểm tra khác nhau ở đâu?
3. Khi danh mục giá đổi cho tương lai, vì sao không được tính lại mọi dòng phí cũ bằng giá mới?
4. Tổng `D_p` của tài khoản bằng 0 có đủ để đóng tài chính không? Hãy nêu một tình huống phản ví dụ và một điều kiện ngoài số dư.
5. Tại sao không tự ánh xạ mọi mã đợt nội trú nội bộ thành `EpisodeOfCare.id`?
6. Hệ thống nhận cùng khóa nguồn nhưng tài khoản hoặc số lượng khác lần trước thì nên trả kết quả cũ hay ghi đè? Vì sao?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Bên nộp và bên chịu là hai vai trò riêng. Việc nộp chỉ làm giảm phần nghĩa vụ được phân bổ đúng, không chuyển trách nhiệm hay tạo quyền đọc dữ liệu; quyền xem cần căn cứ ủy quyền, mục đích và phạm vi riêng.
2. Không. Chỉ định là yêu cầu; ChargeItem là dữ liệu nguồn cho quá trình tính phí; khoản thu hoàn tất thể hiện bước thu mô phỏng đã xác nhận. Cần kiểm quy tắc ghi phí và nguồn trước khi đưa vào `C`, rồi kiểm trạng thái thu và phân bổ trước khi đưa vào `M_p` hoặc `H`.
3. Tính lại sẽ làm thay đổi số dư lịch sử mà không có sự kiện giải thích. Dòng phí giữ số lượng, đơn giá và phiên bản quy tắc đã dùng; sửa lịch sử phải qua nghiệp vụ điều chỉnh có căn cứ và dấu vết, không qua thay giá nền âm thầm.
4. Chưa đủ. NB dư có 100 và BH thiếu 100 cho tổng 0 nhưng vẫn còn hai việc phải xử lý. Ngoài từng `D_p = 0`, còn phải kiểm `U`, `H`, yêu cầu hoàn, hàng chờ/tranh chấp và xác nhận đối chiếu có thẩm quyền.
5. EpisodeOfCare biểu diễn quan hệ quản lý giữa người bệnh và tổ chức trong một khoảng, có thể liên kết nhiều Encounter; đợt nội trú nội bộ có thể được mô hình bằng Encounter tổng và lượt thành phần. Phải xác minh mô hình và lập ánh xạ, không đồng nhất chỉ theo tên gọi. [HL7 FHIR R4: EpisodeOfCare](https://hl7.org/fhir/R4/episodeofcare.html)
6. Chặn để kiểm tra xung đột nội dung, giữ cả dấu vết yêu cầu mới và kết quả đã xử lý. Chỉ cùng khóa **và cùng nội dung** mới trả kết quả cũ như xử lý lặp; ghi đè sẽ làm mất quyết định trước, còn ghi thêm có thể nhân đôi phí.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi tài khoản có mã riêng và liên kết rõ người bệnh hiện hành, lượt ngoại trú hoặc đợt nội trú; không dùng lịch hẹn thay cho lượt thực tế.
- [ ] Mỗi dòng phí truy được sự kiện nguồn, chỉ định, lượt thành phần, phiên bản danh mục, số lượng và giá trị đã dùng.
- [ ] Báo cáo cha–con chỉ cộng số tổng hợp hoặc các tài khoản ghi nhận trực tiếp, không cộng cả hai.
- [ ] Tại từng mốc, kiểm được `C = Tổng(S_p) + U`; phần chưa xác nhận không tự dồn sang NB.
- [ ] Kiểm được thu ròng bằng `Tổng(M_p) + H`; khoản thu chưa phân bổ không giảm sớm nghĩa vụ của một bên.
- [ ] Ca hủy sau thu giữ dòng gốc, giảm có phê duyệt và hoàn riêng; hoàn đang chờ/thất bại chưa giảm thu ròng.
- [ ] Gửi lại sự kiện tạo phí/hoàn cùng nội dung không đổi số dư; cùng khóa khác nội dung phải vào xử lý xung đột.
- [ ] Gộp hồ sơ đã được người có thẩm quyền duyệt, giữ định danh trước–sau; không tái tạo khoản thu hoặc tự gộp tài khoản.
- [ ] Kết quả điều chỉnh giữ lịch sử phiên bản và quyền truy cập; không sinh phí mới chỉ vì tăng phiên bản kết quả.
- [ ] Quyền đề nghị/duyệt được kiểm ở nơi xử lý; người tạo không tự duyệt hoàn, nhật ký không chép nội dung kết quả không cần thiết.
- [ ] Chỉ đóng khi từng bên cân, `U = H = 0`, không còn ngoại lệ chờ và có xác nhận đối chiếu; kết thúc lượt/đợt không tự đóng tài chính.
- [ ] Toàn bộ mã, giá trị và bên chịu trong tài liệu/kiểm thử là giả lập; không suy quyền lợi bảo hiểm, giao dịch thật hoặc quyết định chẩn đoán/điều trị.

## Tài liệu tham khảo

Các trang sau thuộc **HL7 FHIR R4, phiên bản 4.0.1 cố định**, dùng để tham khảo ranh giới tài nguyên, không chứng minh tính hợp lệ của tỷ lệ phân bổ hay quy trình thu/hoàn thật:

- [Account](https://hl7.org/fhir/R4/account.html): Tham khảo cách tách hồ sơ tài khoản khỏi các nguồn phí và trách nhiệm liên quan.
- [Encounter](https://hl7.org/fhir/R4/encounter.html): Tham khảo ranh giới lượt tiếp xúc, lịch hẹn và khả năng tổ chức lượt cha–con.
- [EpisodeOfCare](https://hl7.org/fhir/R4/episodeofcare.html): Tham khảo khái niệm liên hệ quản lý dài hơn một lượt; tránh đồng nhất mọi đợt nội trú nội bộ với tài nguyên này.
- [ChargeItem](https://hl7.org/fhir/R4/chargeitem.html): Tham khảo sự khác nhau giữa dữ liệu nguồn phục vụ tính phí và giao dịch tài chính.

Các quy tắc chia trách nhiệm, điều kiện ghi phí, trạng thái nội bộ và tiêu chí đóng trong bài là giả định thiết kế đã nêu. Khi khảo sát một cơ sở thật, phải xác minh chúng với đơn vị phụ trách và các yêu cầu áp dụng, không suy ra từ ví dụ học tập.
