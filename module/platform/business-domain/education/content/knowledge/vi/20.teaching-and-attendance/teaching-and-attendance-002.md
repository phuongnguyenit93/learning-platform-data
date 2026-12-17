# Danh sách người học có hiệu lực tại ngày lên lớp

> **Trọng tâm bài học:** Xác định đúng người có quyền và nghĩa vụ tham dự một buổi học bằng lần đăng ký, quan hệ thuộc lớp/nhóm và mốc hiệu lực của buổi. **Nguyên tắc cốt lõi:** Luôn tách thời gian hiệu lực khỏi thời gian hệ thống biết thông tin, đồng thời giữ phiên bản danh sách đã dùng để mọi điều chỉnh chuyên cần đều giải trình được.

## Mục tiêu học tập

- Phân biệt học phần, lớp học phần, kỳ học, lần đăng ký và lần thi khi truy vết một dòng điểm danh.
- Xác định tập người học tại mốc bắt đầu buổi bằng giao các khoảng hiệu lực nửa mở và mốc biết thông tin.
- Gắn cách tính danh sách với đúng cơ sở, khóa, chương trình áp dụng và phiên bản chính sách học vụ.
- Phân loại hồ sơ thành chính thức, không thuộc danh sách hoặc cần xác minh mà không tự kết luận vắng.
- Thiết kế bộ đầu ra gồm bản danh sách, căn cứ phân loại và bản điều chỉnh có bảo toàn bằng chứng tham dự.
- Kiểm chứng các trường hợp chuyển lớp, chờ chỗ, học lại và điều chỉnh hồi tố bằng dữ kiện cụ thể.

## 1. Danh sách điểm danh không phải danh sách đăng ký hiện tại

Một lớp học phần có thể tiếp nhận đăng ký bổ sung, chuyển lớp, rút học phần và điều chỉnh hồ sơ sau khi đã học vài buổi. Vì vậy, câu hỏi “ai đang thuộc lớp này?” khác với câu hỏi “ai thuộc lớp tại buổi học ngày 12/09?”. Nếu lấy danh sách hiện tại để tính lại chuyên cần cả kỳ, hệ thống có thể:

- Ghi vắng một người chưa được nhập lớp tại ngày lên lớp.
- Xóa dấu vết tham dự của người đã rút học phần sau buổi học.
- Đưa người còn chờ chỗ vào mẫu số tính chuyên cần.
- Tính hai lần một người vừa chuyển từ lớp học phần này sang lớp khác.
- Đổi kết quả chuyên cần lịch sử mà không giải thích được nguyên nhân.

Trong quản lý đào tạo, **danh sách có hiệu lực tại buổi học** là tập người học có quan hệ học hợp lệ với đúng lớp học phần tại mốc mà chính sách học vụ quy định. Danh sách đó là đầu vào để tổ chức giảng dạy, điểm danh và kiểm tra nghĩa vụ tham dự; bản thân nó chưa nói người học đã có mặt hay đủ điều kiện dự thi.

Bài này tập trung vào việc xác định, lưu và giải thích danh sách ấy. Các quy tắc trong ví dụ đều là **quy tắc minh họa của cơ sở đào tạo giả định**, không phải quy định chung áp dụng cho mọi trường.

## 2. Gọi đúng đối tượng trước khi xác định danh sách

| Đối tượng | Ý nghĩa nghiệp vụ | Liên quan đến danh sách lên lớp |
|---|---|---|
| Học phần | Đơn vị kiến thức trong danh mục, ví dụ CSDL201 | Không đủ để biết học ở lớp nào, kỳ nào |
| Lớp học phần | Một lần tổ chức dạy học phần trong kỳ, ví dụ CSDL201-A | Đối tượng tập hợp người học và các buổi học |
| Kỳ học | Khoảng tổ chức đào tạo, ví dụ HK1-2026 | Phân định phạm vi mở lớp và các đợt đăng ký |
| Lần đăng ký | Một lần người học được ghi nhận học học phần, có mã riêng và vòng đời riêng | Xác định căn cứ học, kể cả lần học lại khác kỳ |
| Quan hệ thuộc lớp | Quan hệ của một lần đăng ký với một lớp học phần trong một khoảng hiệu lực | Xử lý chuyển lớp mà không mất lịch sử |
| Buổi học | Một lần lên lớp cụ thể, có thời gian, lớp học phần và phiên bản lịch | Mốc để xác định danh sách điểm danh |
| Lần thi | Một lần thực hiện đánh giá theo kế hoạch thi | Không phải căn cứ tự động thêm người vào danh sách lên lớp |
| Chương trình áp dụng | Phiên bản chương trình được gán cho người học theo khóa và các quyết định thay đổi | Căn cứ kiểm tra học phần thuộc lộ trình nào và điều kiện được đăng ký |

Không dùng cặp `người học + học phần` làm định danh duy nhất. Một người có thể đã học CSDL201 ở HK1-2025, đăng ký học lại ở HK1-2026 và có nhiều lần thi gắn với từng lần đăng ký. Dòng điểm danh cần truy ngược được tới **buổi học, lớp học phần và lần đăng ký cụ thể**.

Nếu lớp có nhóm thực hành, danh sách buổi thực hành còn cần quan hệ thuộc nhóm có hiệu lực. Không mặc nhiên lấy toàn bộ danh sách lớp lý thuyết làm danh sách nhóm thực hành. Nếu một buổi học ghép nhiều lớp học phần, phải xác định tập lớp tham gia và nguyên tắc loại trùng theo chính sách của cơ sở đào tạo.

## 3. Ba mốc thời gian không được nhập làm một

### 3.1. Thời gian diễn ra buổi học

Ví dụ buổi `BH-1209-A` diễn ra từ 08:00 đến 10:00 ngày 12/09/2026. Cơ sở đào tạo có thể chọn danh sách theo thời điểm bắt đầu buổi, theo ngày học, hoặc theo một quy tắc khác. Hệ thống cần lưu rõ cách chọn, không tự suy từ tên báo cáo “theo ngày”.

Nếu chọn **thời điểm bắt đầu buổi**, một thay đổi có hiệu lực lúc 09:00 không tự động thay danh sách của buổi bắt đầu lúc 08:00. Nếu trường muốn xử lý thay đổi giữa buổi, phải mô tả riêng nghĩa vụ tham dự và cách ghi nhận, thay vì để phép so sánh thời gian quyết định ngầm.

### 3.2. Thời gian hiệu lực của quyết định

Đây là thời điểm một quyết định bắt đầu hoặc chấm dứt tác động nghiệp vụ. Ví dụ quyết định rút học phần có hiệu lực lúc 00:00 ngày 15/09. Người học vẫn thuộc danh sách ngày 12/09 dù hiện tại trạng thái đã là “đã rút”.

Một quy ước dễ kiểm chứng là khoảng nửa mở:

```text
[effectiveFrom, effectiveTo)

Có hiệu lực tại t khi:
effectiveFrom <= t
và (effectiveTo không có hoặc t < effectiveTo)
```

Đầu khoảng được tính, cuối khoảng không được tính. Nếu chuyển lớp có hiệu lực đúng 08:00 thì quan hệ với lớp cũ kết thúc tại 08:00, quan hệ với lớp mới bắt đầu tại 08:00. Không có thời điểm nào người học thuộc cả hai lớp chỉ do hai đầu khoảng trùng nhau.

### 3.3. Thời gian hệ thống biết thông tin

Quyết định có thể được nhập muộn. Ví dụ rút học phần có hiệu lực từ 11/09 nhưng đến 14/09 mới được ghi nhận. Khi đó cần phân biệt:

- **Danh sách đã dùng khi điểm danh:** hệ thống biết gì tại thời điểm lập danh sách ngày 12/09?
- **Danh sách được xác định lại theo hồ sơ đã bổ sung:** với thông tin biết đến ngày 14/09, ai thực sự thuộc lớp tại ngày 12/09?

Hai danh sách có thể khác nhau mà không danh sách nào bị sửa âm thầm. Báo cáo phải cho biết đang xem bản đã sử dụng hay bản đã điều chỉnh.

> Một truy vấn “lớp tại ngày X” vẫn chưa đủ rõ nếu không biết mốc hiệu lực nào được áp dụng, phiên bản quy định nào được dùng và dữ liệu đã biết đến thời điểm nào.

## 4. Đặt quy tắc trong đúng cơ sở đào tạo và phiên bản chính sách

Giả sử **Trường Minh Hòa**, một cơ sở giả định, áp dụng bộ quy tắc sau cho ví dụ của bài:

| Thành phần | Dữ kiện minh họa |
|---|---|
| Kỳ học | HK1-2026 |
| Người học chính trong ví dụ | Thuộc khóa K26, chương trình CNTT-2026.1 |
| Quy định học vụ | HV-MH-2026.1, có hiệu lực cho kỳ và phạm vi người học nêu trên |
| Lớp học phần | CSDL201-A và CSDL201-B |
| Múi giờ nghiệp vụ | Asia/Ho_Chi_Minh; các mốc dưới đây là giờ địa phương |
| Mốc xác định danh sách | Thời điểm bắt đầu của phiên bản buổi học đang được xét |
| Điều kiện đưa vào | Lần đăng ký đã được chấp thuận và quan hệ thuộc đúng lớp cùng có hiệu lực tại mốc đó |
| Danh sách chờ | Không thuộc danh sách chính thức trước khi được xác nhận nhận chỗ |
| Chuyển lớp | Đóng quan hệ lớp cũ và mở quan hệ lớp mới tại cùng một mốc được duyệt |
| Đăng ký bổ sung | Không hồi tố nghĩa vụ tham dự các buổi trước mốc được chấp thuận |
| Rút học phần | Chấm dứt nghĩa vụ lên lớp từ mốc rút có hiệu lực, không xóa lịch sử trước đó |
| Điều chỉnh hồi tố | Chỉ có hiệu lực khi được người có thẩm quyền duyệt; tạo phiên bản danh sách điều chỉnh |
| Chặn tài chính | Không tự loại người đã đăng ký khỏi danh sách nếu chưa có quyết định học vụ làm thay đổi quyền học |

Các quyết định nhập lớp trong ví dụ đã qua kiểm tra điều kiện tiên quyết, lịch học và chỉ tiêu theo chương trình áp dụng. Nếu hồ sơ chưa xác định được chương trình hoặc chính sách áp dụng, hệ thống không nên tự chọn phiên bản mới nhất để kết luận.

Trong triển khai thật, hồ sơ chính sách cần chỉ ra ít nhất: cơ sở đào tạo, chương trình hoặc nhóm người học được áp dụng, khóa/kỳ liên quan, mã phiên bản, khoảng hiệu lực và căn cứ phê duyệt. Nếu có chính sách riêng cho cơ sở, hệ đào tạo hoặc nhóm người học, phải xác định thứ tự ưu tiên khi các phạm vi giao nhau.

**Không dùng chính sách hiện hành để tính lại toàn bộ lịch sử.** Muốn áp dụng hồi tố một phiên bản mới cần có căn cứ chuyển tiếp rõ ràng. Nếu người học đã chuyển chương trình hoặc đổi khóa quản lý, phải theo quan hệ gán chương trình có hiệu lực và quyết định chuyển đổi tương ứng, không chỉ đọc trường `cohort` hiện tại.

## 5. Từ hồ sơ học tập đến tập người học của một buổi

### 5.1. Quy tắc xác định cốt lõi

Với một buổi học `S`, mốc tham chiếu `t`, thời điểm biết thông tin `k` và chính sách áp dụng `P`, một người học được đưa vào danh sách chính thức khi:

1. Buổi học thuộc phạm vi tổ chức hợp lệ của lớp, không phải buổi đã hủy.
2. Có đúng lần đăng ký làm căn cứ học cho học phần và kỳ tương ứng.
3. Lần đăng ký ở trạng thái cho phép tham gia tại `t`, theo dữ liệu đã biết tại `k`.
4. Có quan hệ thuộc đúng lớp học phần, hoặc đúng nhóm của buổi, có hiệu lực tại `t`.
5. Không có quyết định học vụ có hiệu lực tại `t` làm mất quyền tham gia trong phạm vi buổi đó.
6. Các ngoại lệ, nếu có, đã được chấp thuận theo `P` và để lại căn cứ.

Một mô tả tập hợp rút gọn:

```text
R(S, k, P) = các lần đăng ký đủ quyền học
            giao với quan hệ thuộc lớp/nhóm của S
            tại mốc t được P quy định,
            theo phiên bản dữ liệu đã biết tại k.
```

Điều kiện tiên quyết, tín chỉ đã công nhận và trùng lịch được kiểm tra khi xử lý đăng ký hoặc quyết định thay đổi. Khi lập danh sách buổi học, cần truy được kết quả kiểm tra và căn cứ chấp thuận đó. Không nhất thiết chạy lại mọi quy tắc bằng dữ liệu hiện tại, vì điểm tiên quyết, lịch và chương trình có thể đã đổi sau ngày đăng ký.

Nếu có dấu hiệu quyết định đăng ký không còn hợp lệ, tạo trường hợp cần xử lý học vụ. Không âm thầm bỏ tên khỏi danh sách chỉ vì một phép kiểm tra mới cho ra kết quả khác.

### 5.2. Các kết quả phân loại cần tách biệt

| Kết quả | Ý nghĩa | Xử lý khi lên lớp |
|---|---|---|
| Chính thức | Đủ căn cứ thuộc buổi tại mốc xét | Cho phép ghi nhận chuyên cần theo chính sách |
| Không thuộc danh sách | Có căn cứ rõ ràng để loại, ví dụ chưa đến mốc nhập lớp | Không tự tạo bản ghi vắng |
| Cần xác minh | Thiếu/mâu thuẫn dữ liệu làm chưa thể kết luận | Hiển thị riêng cho người phụ trách; chưa kết luận nghĩa vụ chuyên cần |
| Tham dự ngoài danh sách | Có mặt nhưng chưa có căn cứ học hợp lệ cho buổi | Ghi nhận bằng chứng tham dự riêng nếu được phép, chờ xử lý học vụ |

Ví dụ “cần xác minh” gồm hai quan hệ thuộc lớp chồng nhau trái quy định, thiếu chương trình áp dụng, hoặc quyết định chuyển lớp chưa xác định mốc hiệu lực. Không biến nhóm này thành “vắng”, cũng không mặc nhiên coi là đăng ký thành công.

Danh sách cho giảng viên nên ưu tiên người cần xử lý tại buổi. Nhật ký phân tích có thể giữ các trường hợp bị loại và mã lý do, nhưng không cần đưa toàn bộ người học trong trường lên giao diện điểm danh.

## 6. Mô hình dữ liệu đủ để giải thích lịch sử

Không bắt buộc mọi hệ thống dùng cùng thiết kế kỹ thuật, nhưng các thông tin nghiệp vụ sau phải truy xuất được:

| Nhóm dữ liệu | Thông tin quan trọng |
|---|---|
| Lần đăng ký | `registrationAttemptId`, người học, học phần, kỳ học, loại đăng ký như học lần đầu/học lại |
| Lịch sử quyền học | Trạng thái, bắt đầu/kết thúc hiệu lực, quyết định nguồn, người duyệt |
| Quan hệ thuộc lớp | Lần đăng ký, lớp học phần/nhóm, bắt đầu/kết thúc hiệu lực, căn cứ chuyển hoặc nhập lớp |
| Chương trình áp dụng | Người học, khóa, phiên bản chương trình, khoảng áp dụng, quyết định thay đổi nếu có |
| Buổi học | `sessionId`, lớp/nhóm, bắt đầu/kết thúc, trạng thái, phiên bản lịch, liên kết buổi thay thế nếu có |
| Phiên bản dữ liệu | Thời điểm ghi nhận, khoảng thời gian phiên bản được hệ thống coi là đúng, bản bị thay thế |
| Bản danh sách | Mã bản, buổi và phiên bản lịch, mốc tham chiếu, thời điểm chốt, chính sách, chế độ xem |
| Dòng danh sách | Người học, lần đăng ký, lớp/nhóm, kết quả phân loại, mã lý do, căn cứ và phiên bản nguồn |
| Chuyên cần | Dòng danh sách được dùng, kết quả có mặt/vắng/đi muộn…, người ghi, thời điểm và lịch sử sửa |

Các trạng thái được lưu bằng một cột “hiện tại” không đủ để tái dựng ngày cũ. Cần lịch sử sự kiện hoặc các khoảng hiệu lực đã được chuẩn hóa từ sự kiện. Khi chỉnh hồi tố, không chỉ ghi đè `effectiveTo` rồi mất giá trị cũ.

Một cách biểu diễn hai chiều thời gian:

```text
effectiveFrom / effectiveTo : sự thật có hiệu lực trong nghiệp vụ
knownFrom / knownTo         : phiên bản ấy được hệ thống biết trong khoảng nào

Chọn phiên bản theo k:
knownFrom <= k và (knownTo không có hoặc k < knownTo)

Rồi chọn hiệu lực theo t:
effectiveFrom <= t và (effectiveTo không có hoặc t < effectiveTo)
```

Đây là mô hình minh họa; hệ thống có thể dùng nhật ký sự kiện để cung cấp cùng khả năng truy vết. Các khoảng đã chấp thuận của cùng một quan hệ không được chồng nhau trái quy tắc. Bản đính chính phải phân biệt rõ thời gian nhập dữ liệu với thời gian được phép tác động tới quyền học.

### Ví dụ truy vấn khái niệm

Đoạn dưới giả định hai tập lịch sử đã được chuẩn hóa, không có khoảng chồng nhau; buổi, chính sách và các quyết định ngoại lệ đã được xử lý trước. Nó chỉ minh họa việc giao hai khoảng hiệu lực, **không phải toàn bộ bộ máy học vụ**.

```sql
SELECT r.registration_attempt_id,
       r.learner_id,
       m.section_id
FROM registration_entitlement_history r
JOIN section_membership_history m
  ON m.registration_attempt_id = r.registration_attempt_id
WHERE m.section_id = :section_id
  AND r.entitlement_status = 'ENTITLED'
  AND r.effective_from <= :session_reference_time
  AND (r.effective_to IS NULL
       OR :session_reference_time < r.effective_to)
  AND m.effective_from <= :session_reference_time
  AND (m.effective_to IS NULL
       OR :session_reference_time < m.effective_to)
  AND r.known_from <= :knowledge_cutoff
  AND (r.known_to IS NULL OR :knowledge_cutoff < r.known_to)
  AND m.known_from <= :knowledge_cutoff
  AND (m.known_to IS NULL OR :knowledge_cutoff < m.known_to);
```

Không thêm `DISTINCT` để che dữ liệu trùng. Nếu hai dòng cùng biểu diễn một quyền học tại một buổi mà chính sách không cho phép, đó là lỗi cần phát hiện và đối soát. Ở lớp ghép, hệ thống có thể hiển thị một người một lần nhưng vẫn phải bảo toàn các quan hệ nguồn để phân bổ kết quả đúng.

## 7. Quy trình lập và sử dụng danh sách

Sơ đồ sau thể hiện luồng quyết định nghiệp vụ. Nhánh không đủ căn cứ phải dừng kết luận nghĩa vụ chuyên cần; nhật ký phân loại bị loại không đồng nghĩa tạo một dòng vắng trên bảng điểm danh.

```mermaid
flowchart TD
    A["Xác định buổi và phiên bản lịch"] --> B{"Buổi đã hủy?"}
    B -->|Có| C["Không phát sinh nghĩa vụ của buổi"]
    B -->|Không| D["Chọn cơ sở, chương trình, chính sách và mốc t, k"]
    D --> E{"Căn cứ đủ và không mâu thuẫn?"}
    E -->|Không| F["Tách hồ sơ cần xác minh"]
    E -->|Có| G{"Quyền học và quan hệ lớp cùng hiệu lực tại t?"}
    G -->|Không| H["Không thuộc danh sách, lưu lý do loại"]
    G -->|Có| I{"Có quyết định hạn chế quyền học tại t?"}
    I -->|Có| H
    I -->|Không| J["Đưa vào tập chính thức"]
    F --> K["Chốt bản danh sách và căn cứ phân loại"]
    H --> K
    J --> K
    K --> L["Ghi chuyên cần hoặc bằng chứng ngoài danh sách"]
    L --> M["Đối soát thay đổi và lập bản điều chỉnh nếu cần"]
```

### Bước 1: Xác định đúng buổi và phiên bản lịch

Lấy lớp/nhóm, kỳ học, trạng thái buổi, thời điểm thực tế được duyệt và múi giờ nghiệp vụ. Phân biệt buổi chuyển lịch với một buổi học bù mới. Một thay đổi phòng không nhất thiết thay danh sách; một thay đổi ngày bắt đầu có thể làm thay tập người học.

### Bước 2: Chọn căn cứ và thời điểm biết thông tin

Chọn chính sách theo cơ sở đào tạo và phạm vi áp dụng; lấy chương trình của từng người học khi cần kiểm chứng hồ sơ. Xác định đang lập danh sách trực tiếp, xem bản đã chốt hay tính lại sau điều chỉnh.

### Bước 3: Tính tập chính thức và các trường hợp cần xác minh

Giao hiệu lực quyền học với hiệu lực thuộc lớp/nhóm. Tách người còn chờ chỗ, người đã rút trước buổi và hồ sơ chưa đủ dữ kiện. Mỗi trường hợp đưa vào/loại ra phải có lý do giải thích được.

### Bước 4: Chốt một bản danh sách có định danh

Lưu bản danh sách và phiên bản nguồn dùng để tính. Việc đọc dữ liệu phải nhất quán: không đọc nửa giao dịch chuyển lớp cũ và nửa giao dịch chuyển lớp mới. Có thể dùng mốc phiên bản hoặc cơ chế đọc nhất quán của nền tảng, thay vì chỉ ghi thời gian trên máy giảng viên.

Một bản ghi nhãn danh sách có thể gồm:

```text
Roster: RS-BH-1209-A-v1
Session: BH-1209-A / scheduleVersion=3
Reference: 12/09/2026 08:00 Asia/Ho_Chi_Minh
Knowledge cutoff: 12/09/2026 07:55 Asia/Ho_Chi_Minh
Policy: HV-MH-2026.1
Mode: bản đã dùng khi điểm danh
```

Nếu có sự kiện nhập lớp hợp lệ sau 07:55 nhưng hiệu lực trước hoặc đúng 08:00, bản v1 có thể chưa phản ánh. Quy trình cần làm mới hoặc đối soát trước khi kết luận vắng; không coi “đã chốt sớm” là bằng chứng người học không thuộc lớp.

### Bước 5: Ghi nhận chuyên cần dựa trên bản xác định

Ghi kết quả tham dự lên dòng có định danh. Một người xuất hiện ngoài danh sách được ghi riêng theo quyền cho phép; giảng viên không vì đã thấy người đó trong lớp mà tự tạo quyết định đăng ký.

### Bước 6: Đối soát thay đổi và lập bản điều chỉnh khi cần

So sánh bản cũ với bản tính lại. Phân loại người được thêm, người bị loại, căn cứ thay đổi và ảnh hưởng tới chuyên cần. Chỉ sau khi xử lý các trường hợp chưa xác minh theo chính sách mới công bố kết quả cuối cùng.

## 8. Sản phẩm mẫu: một buổi học, hai góc nhìn lịch sử

Xét buổi `BH-1209-A`, thuộc CSDL201-A, bắt đầu lúc **08:00 ngày 12/09/2026**. Áp dụng HV-MH-2026.1 ở trên. Các quyết định đều đã duyệt; không có hạn chế quyền học nào khác ngoài dữ kiện được nêu.

| Người học | Lần đăng ký | Dữ kiện và hiệu lực | Thời điểm hệ thống ghi nhận |
|---|---|---|---|
| An | DK-101 | Quyền học và thuộc A từ 01/09; rút học phần từ 15/09 00:00 | Các quyết định đã được ghi nhận trước 12/09 07:55 |
| Bình | DK-102 | Được chấp thuận đăng ký bổ sung, quyền học và thuộc A từ 13/09 00:00 | 11/09 16:00 |
| Chi | DK-103 | Thuộc A đến 12/09 08:00; chuyển sang B từ đúng mốc đó; quyền học không gián đoạn | 11/09 14:00 |
| Dũng | Chưa có lần đăng ký được chấp thuận | Đang chờ chỗ ở A; chưa xác nhận nhận chỗ | 10/09 09:00 |
| Hà | DK-105 | Học lại CSDL201 trong HK1-2026; quyền học và thuộc A từ 01/09 | 28/08 10:00 |
| Lan | DK-106 | Ban đầu quyền học và thuộc A từ 01/09; sau đó có quyết định rút hồi tố từ 11/09 00:00 | Hồ sơ ban đầu ghi 28/08; quyết định hồi tố ghi 14/09 10:00 |

### 8.1. Bản dùng khi điểm danh ngày 12/09

Tại mốc dữ liệu 12/09 07:55, danh sách chính thức của A là **An, Hà, Lan**, tổng cộng 3 người.

- An vẫn thuộc lớp vì mốc rút 15/09 nằm sau buổi học.
- Bình chưa đến ngày bắt đầu quyền học, dù quyết định đã được nhập trước buổi.
- Chi không còn thuộc A tại đúng 08:00 do cuối khoảng là mốc loại trừ. Chi thuộc danh sách buổi của B nếu buổi đó có mốc xét tương ứng và đủ các điều kiện khác.
- Dũng chưa có quyền học chính thức do chỉ đang chờ chỗ.
- Hà được xét theo DK-105 của kỳ hiện tại, không dùng lần học cũ.
- Hệ thống chưa biết quyết định rút hồi tố của Lan nên bản đã dùng vẫn có Lan.

### 8.2. Bản xác định lại sau ngày 14/09

Với dữ liệu biết đến 14/09 11:00, quyết định rút hồi tố của Lan đã có hiệu lực từ trước buổi. Danh sách điều chỉnh của A là **An, Hà**, tổng cộng 2 người. Bản mới cần liên kết với bản đã dùng và chỉ rõ Lan được loại do quyết định nào.

Nếu Lan từng được ghi “vắng” trên bản cũ, không xóa bản ghi đó không dấu vết. Cần xử lý hiệu lực của kết quả chuyên cần theo chính sách điều chỉnh: giữ bản gốc để giải trình, đánh dấu kết quả không còn dùng cho nghĩa vụ của buổi, và tính lại phần tổng hợp được phép. Nếu Lan có mặt, bằng chứng đã tham dự cũng không vì bị loại khỏi danh sách nghĩa vụ mà biến mất.

### 8.3. Mốc báo cáo làm thay đổi ý nghĩa con số

“Lớp có 3 người ngày 12/09” và “sau điều chỉnh lớp có 2 người có nghĩa vụ tham dự buổi 12/09” là hai phát biểu khác nhau. Báo cáo đúng phải nêu chế độ và phiên bản, không chỉ ghi một con số dưới tiêu đề “sĩ số”.

Nếu nhìn danh sách hiện tại sau 15/09, An đã rút và Bình đã nhập lớp. Lấy tập đó thay cho danh sách ngày 12/09 sẽ đồng thời làm mất An và thêm sai Bình vào buổi cũ.

### 8.4. Bộ đầu ra hoàn chỉnh và tiêu chí chấp nhận

Bộ đầu ra dưới đây dùng cùng buổi, các quyết định đã duyệt và phạm vi chương trình ở mục 4. Đây là mẫu nghiệp vụ để nghiệm thu, không phải yêu cầu chọn một công nghệ lưu trữ cụ thể.

| Thành phần đầu ra | Bản đã dùng v1 | Bản điều chỉnh v2 |
|---|---|---|
| Mã bản | RS-BH-1209-A-v1 | RS-BH-1209-A-v2, thay thế v1 trong phạm vi tính nghĩa vụ được duyệt |
| Buổi và phiên bản lịch | BH-1209-A, phiên bản lịch 3 | BH-1209-A, phiên bản lịch 3 |
| Mốc tham chiếu | 12/09/2026 08:00, Asia/Ho_Chi_Minh | Không đổi so với v1 |
| Mốc biết thông tin | 12/09/2026 07:55 | 14/09/2026 11:00 |
| Chính sách | HV-MH-2026.1, Trường Minh Hòa, K26/CNTT-2026.1 | Không thay bằng chính sách hiện hành khác |
| Tập chính thức | An/DK-101, Hà/DK-105, Lan/DK-106 | An/DK-101, Hà/DK-105 |
| Tổng người có nghĩa vụ tại buổi | 3 | 2 |
| Hồ sơ cần xác minh | Không có theo dữ kiện ví dụ | Không có theo dữ kiện ví dụ |
| Phần chênh lệch | Chưa có | Loại Lan/DK-106 vì quyết định rút hiệu lực 11/09 00:00, ghi nhận 14/09 10:00 |
| Ảnh hưởng chuyên cần | Ghi nhận theo dòng v1 đang sử dụng | Kết quả của Lan không còn được dùng cho nghĩa vụ buổi này; giữ nguyên bằng chứng và lịch sử v1 |

Nhật ký loại của v1 ghi Bình: chưa đến hiệu lực; Chi: kết thúc thuộc A đúng mốc; Dũng: chưa được nhận chỗ. V2 giữ các lý do đó và bổ sung căn cứ loại Lan. Mỗi dòng chính thức phải liên kết tới quyết định nguồn tương ứng; mã quyết định thực tế do hồ sơ học vụ cung cấp, không suy ra từ mã người học. Bản v2 chỉ được sử dụng chính thức sau khi thẩm quyền điều chỉnh đã duyệt, không chỉ vì phép tính lại đã chạy xong.

| Mã | Cho trước | Khi | Kết quả cần nghiệm thu |
|---|---|---|---|
| AC-01 | Quyền học và thuộc A của An vẫn có hiệu lực ngày 12/09 | Lập v1 tại mốc 07:55 | Có An/DK-101; việc rút ngày 15/09 không xóa nghĩa vụ buổi này |
| AC-02 | Chi kết thúc thuộc A đúng 08:00 | Xét buổi A bắt đầu 08:00 | Không có Chi ở A vì cuối khoảng bị loại trừ; không tự kết luận kết quả của buổi B |
| AC-03 | Dũng chỉ có vị trí trong danh sách chờ | Chốt v1 | Không tạo dòng chính thức hay dòng vắng cho Dũng |
| AC-04 | Quyết định hồi tố của Lan được biết lúc 14/09 10:00 | Xác định lại tại mốc biết thông tin 11:00 và duyệt điều chỉnh | Lập v2 với An, Hà; giữ v1 và căn cứ chênh lệch |
| AC-05 | Có bằng chứng Lan đã tham dự trên v1 | Áp dụng v2 | Bảo toàn bằng chứng đó, tách khỏi việc Lan có còn nghĩa vụ của buổi hay không |

**Phân tích thiết kế:**

1. **Hai mốc t và k độc lập:** cùng một buổi có thể cho hai tập khác nhau vì hồ sơ được nhập muộn. Lưu cả hai giúp giải thích v1 thay vì coi v1 là dữ liệu cần xóa.
2. **Dòng gắn lần đăng ký:** Hà học lại dùng DK-105 của kỳ hiện tại nên không lấy nhầm chuyên cần lần học cũ; nhiều lần thi không tạo thêm dòng lên lớp.
3. **Bản chốt bất biến và điều chỉnh có liên kết:** tính lại tạo chênh lệch có căn cứ, giúp sửa nghĩa vụ của Lan mà không sửa lịch sử người đã điểm danh.
4. **Phạm vi sửa có giới hạn:** điều chỉnh danh sách không tự sửa điểm, học phí hoặc công nhận tín chỉ. Các tác động đó cần quy trình có thẩm quyền riêng, tránh một quyết định làm thay đổi hồ sơ vượt mục đích.

Nhánh biên AC-02 kiểm chứng đầu cuối khoảng ngay đúng giờ bắt đầu; nhánh ngoại lệ AC-04 xử lý hồi tố sau khi đã dùng danh sách. Nếu quyết định hồi tố chưa được duyệt hoặc thiếu căn cứ, chuyển hồ sơ sang cần xác minh, không tự công bố v2 hay loại kết quả chuyên cần.

## 9. Những tình huống thay đổi danh sách cần xử lý riêng

### 9.1. Tranh suất cuối và danh sách chờ

Khi chỉ còn một chỗ, hai người cùng yêu cầu đăng ký không đồng nghĩa cả hai đều có tên. Theo quy tắc Minh Hòa, chỉ một quyết định nhận chỗ được xác nhận, trong cùng giao dịch với việc ghi nhận quyền học và quan hệ thuộc lớp. Người còn lại tiếp tục chờ hoặc bị từ chối theo cơ chế đã công bố.

Nếu quy trình dùng lời mời nhận chỗ có hạn, lời mời không phải quyền học trước khi hoàn tất bước chấp thuận mà chính sách yêu cầu. Một lần thử gửi yêu cầu lại cũng không được tạo thêm lần đăng ký hoặc hai dòng danh sách cho cùng kết quả nhận chỗ.

Danh sách lên lớp không được lấy từ “số yêu cầu đăng ký” hoặc “số chỗ đang giữ tạm”. Số người có quyền học có thể khác số chỗ đang bị giữ trong luồng đăng ký, và hai số này phục vụ hai mục đích khác nhau.

### 9.2. Chuyển lớp và trùng lịch

Đổi từ A sang B trong cùng lần đăng ký cần đóng/mở quan hệ thuộc lớp nhất quán. Tại quyết định chuyển, kiểm tra lịch B với các đăng ký khác dựa trên phiên bản lịch và chương trình/chính sách đang áp dụng. Ngoại lệ trùng lịch chỉ được dùng khi có phê duyệt cho đúng phạm vi, không suy từ việc người học đã có mặt ở B.

Hệ thống phải phát hiện hai danh sách cùng nhận một người do chuyển lớp bị ghi dở. Nếu có hai buổi đã bắt đầu tại các mốc khác nhau quanh giờ chuyển, khả năng người học xuất hiện trong cả hai không tự chứng minh dữ liệu sai: cần đối chiếu chính xác mốc xét và nghĩa vụ tham dự theo chính sách.

### 9.3. Đăng ký bổ sung và học lại

Người đăng ký bổ sung không tự bị ghi vắng các buổi trước hiệu lực nhập lớp. Người học lại có lần đăng ký riêng và được xác định danh sách như các người học khác, trừ khi chính sách có miễn một phần nghĩa vụ học đã được duyệt.

Không lấy kết quả lần thi lại để suy rằng người học phải lên lớp lại. Thi lại trong cùng hồ sơ đánh giá và đăng ký học lại là hai nghiệp vụ khác nhau.

### 9.4. Công nhận tín chỉ, miễn học và phúc khảo

Công nhận tín chỉ có thể làm thay đổi nhu cầu học một học phần hoặc kết quả xét điều kiện tiên quyết. Tuy nhiên, một dòng tín chỉ được công nhận không tự động rút một lần đăng ký đang có hiệu lực. Cần quyết định xử lý lần đăng ký, phạm vi miễn tham dự và mốc hiệu lực theo chính sách của cơ sở.

Tương tự, yêu cầu phúc khảo chưa phải kết quả phúc khảo cuối cùng. Khi kết quả được duyệt làm thay đổi tình trạng đạt học phần hoặc căn cứ đăng ký, bộ phận học vụ phải xác định ảnh hưởng, bao gồm có cần điều chỉnh đăng ký hay chỉ điều chỉnh điểm. Không để bảng danh sách tự thay đổi ngay khi một điểm được sửa.

### 9.5. Học phí và tình trạng học vụ

Nợ học phí, đang chờ đồng bộ thanh toán và có quyết định đình chỉ quyền học là những sự kiện khác nhau. Ví dụ Minh Hòa yêu cầu quyết định học vụ có hiệu lực mới làm thay đổi danh sách; cơ sở khác có thể quy định khác và phải gắn quy tắc đó với phiên bản chính sách rõ ràng.

Giảng viên thường chỉ cần biết người học được tham gia hay cần liên hệ học vụ, không cần thấy số nợ hoặc lý do nhạy cảm. Việc tính danh sách không phải lý do để công khai toàn bộ hồ sơ tài chính.

### 9.6. Buổi bị hủy, chuyển lịch và học bù

- Buổi bị hủy không phát sinh nghĩa vụ chuyên cần như một buổi đã dạy.
- Buổi được đổi lịch cần lưu liên kết phiên bản lịch cũ và mới. Bản điểm danh đã tồn tại phải được xử lý theo quy trình điều chỉnh, không kéo sang ngày mới một cách im lặng.
- Buổi học bù cần biết bù cho nội dung/buổi nào và chính sách chọn người có nghĩa vụ. Không mặc nhiên dùng danh sách hiện tại nếu cơ sở quy định giữ tập người của buổi gốc; cũng không giữ tập buổi gốc nếu quy định yêu cầu xét tại ngày học bù.

Nếu chính sách chưa quyết định cách xác định người tham gia buổi bù, đó là vấn đề phải làm rõ trước khi tính vắng, không phải chi tiết để lập trình viên tự chọn.

## 10. Chốt danh sách, sửa sai và bảo toàn chuyên cần

### 10.1. Danh sách động để xem, bản chốt để giải trình

Trước buổi, giao diện có thể hiển thị danh sách dự kiến và tự làm mới. Khi dùng để điểm danh, cần biết phiên bản nào đã được sử dụng. Nếu giảng viên tải danh sách để điểm danh ngoại tuyến, tệp phải có mã buổi, phiên bản lịch, mã bản danh sách và thời điểm chốt.

Khi đồng bộ lại, đối chiếu với các thay đổi xảy ra trong thời gian ngoại tuyến. Không từ chối mất dữ liệu điểm danh chỉ vì người học không còn ở danh sách mới; cũng không đưa một người ngoài danh sách vào quyền học chỉ vì tệp tải lên có dòng đó.

### 10.2. Một điều chỉnh cần thể hiện được điều gì?

| Nội dung | Ví dụ |
|---|---|
| Bản trước và sau | RS-BH-1209-A-v1 → v2 |
| Thay đổi tập người | Loại Lan; không đổi An và Hà |
| Căn cứ | Quyết định rút có hiệu lực từ 11/09, nhập hệ thống 14/09 |
| Thẩm quyền | Người duyệt điều chỉnh theo HV-MH-2026.1 |
| Ảnh hưởng | Kết quả chuyên cần của Lan tại buổi được loại khỏi nghĩa vụ tính toán |
| Dữ liệu bảo toàn | Lần ghi điểm danh ban đầu và người thực hiện vẫn truy vết được |
| Phạm vi tính lại | Các tổng hợp chuyên cần dùng buổi này; không tự sửa điểm hoặc học phí ngoài quy trình được duyệt |

Giảng viên có thể xác nhận bằng chứng tham dự. Bộ phận có thẩm quyền học vụ quyết định căn cứ thuộc lớp hoặc ngoại lệ. Không gộp hai quyền này thành một thao tác “thêm học viên vào điểm danh” không có kiểm soát.

### 10.3. Mẫu số chuyên cần phải có cùng phạm vi

Số người thuộc danh sách của một buổi không phải mẫu số tính tỷ lệ chuyên cần của từng người trong cả kỳ. Với từng người, trước tiên xác định các buổi có nghĩa vụ tham dự theo khoảng quyền học, quan hệ lớp và chính sách áp dụng. Sau đó mới tính theo đơn vị quy định như số buổi, tiết hoặc giờ.

Không chia số buổi có mặt cho tổng buổi của lớp khi người học được nhập lớp bổ sung hoặc đã rút hợp lệ giữa kỳ, trừ khi chính sách áp dụng thực sự quy định như vậy. Miễn tham dự, vắng có phép và buổi hủy cũng cần quy tắc riêng; chúng không đồng nghĩa nhau.

## 11. Các điều kiện nghiệp vụ nên kiểm chứng

Đây là các tình huống kiểm chứng phạm vi bài học, không thay thế quy định thật của từng cơ sở:

| Tình huống | Kết quả theo HV-MH-2026.1 minh họa |
|---|---|
| Quyền học bắt đầu đúng thời điểm buổi bắt đầu | Được xét đưa vào nếu quan hệ lớp cũng có hiệu lực |
| Quyền học kết thúc đúng thời điểm buổi bắt đầu | Không thuộc danh sách buổi |
| Rút học phần sau buổi | Không làm mất người học khỏi danh sách lịch sử của buổi |
| Đã nhập quyết định nhưng hiệu lực sau buổi | Chưa đưa vào chỉ vì quyết định đã được nhập |
| Chờ chỗ, chưa nhận chỗ | Không thuộc tập chính thức; không tạo vắng |
| Hai yêu cầu tranh suất cuối | Chỉ kết quả nhận chỗ được xác nhận mới tạo quyền học |
| Chuyển lớp đúng mốc buổi | Không còn thuộc lớp cũ tại mốc chuyển; xét lớp mới theo buổi tương ứng |
| Học lại cùng mã học phần | Dùng lần đăng ký hiện tại, không tái dùng điểm danh của lần cũ |
| Có lần thi lại nhưng không đăng ký học lại | Không tự đưa vào danh sách giảng dạy |
| Điều chỉnh hồi tố nhập sau khi điểm danh | Giữ bản đã dùng, lập bản điều chỉnh có căn cứ |
| Quan hệ lớp hoặc chương trình bị mâu thuẫn | Đưa vào nhóm cần xác minh, không âm thầm chọn một dòng |
| Cùng chạy lại với cùng nguồn, mốc và chính sách | Cho cùng tập và cùng lý do phân loại |
| Buổi bị hủy | Không kết luận vắng như buổi đã tổ chức |
| Thay chính sách hiện tại | Không tự làm thay đổi danh sách kỳ cũ |

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Lấy trạng thái đăng ký hiện tại cho mọi buổi trong kỳ | Thiếu lịch sử hiệu lực nên xóa An khỏi buổi trước khi An rút, hoặc thêm Bình vào buổi trước ngày nhập lớp | Giữ lịch sử quyền học và thuộc lớp; xét từng buổi theo t và k. Sai: trạng thái hôm nay; đúng: khoảng hiệu lực của đúng lần đăng ký tại buổi |
| Dùng ngày cập nhật hồ sơ như ngày bắt đầu tác động nghiệp vụ | Trộn thời gian biết thông tin với thời gian hiệu lực; quyết định của Lan nhập 14/09 bị hiểu thành chỉ có hiệu lực từ 14/09 | Lưu riêng effectiveFrom và knownFrom cùng căn cứ quyết định; v1 giữ góc nhìn 12/09, v2 thể hiện hồi tố từ 11/09 |
| Ghép điểm danh chỉ bằng người học và học phần | Bỏ qua kỳ, lớp, buổi và lần đăng ký; kết quả học lại hoặc lần thi bị gộp sai vào nghĩa vụ lên lớp | Truy về sessionId, sectionId và registrationAttemptId; Hà dùng DK-105, không lấy hồ sơ kỳ trước hoặc mã lần thi |
| Tính cả hai đầu khoảng khi chuyển lớp | Tại 08:00 người học vừa thuộc A vừa thuộc B, làm tăng sĩ số hoặc ghi hai nghĩa vụ không có căn cứ | Dùng khoảng nửa mở; A kết thúc tại 08:00 thì loại ở mốc đó, B bắt đầu tại 08:00 thì được xét ở B theo đúng buổi |
| Coi người chờ chỗ hoặc hồ sơ cần xác minh là vắng | Đồng nhất yêu cầu đăng ký với quyền học; tạo nghĩa vụ trước khi có quyết định và có thể ảnh hưởng điều kiện dự thi | Tách kết quả phân loại; chỉ ghi nghĩa vụ theo tập chính thức đã xác định, lưu bằng chứng tham dự ngoài danh sách riêng nếu được phép |
| Thay tệp hoặc bản danh sách đã chốt bằng kết quả tính mới | Mất căn cứ giảng viên từng sử dụng; không giải thích được sự thay đổi mẫu số và chuyên cần sau hồi tố | Giữ mã v1, lập v2 liên kết quyết định, người duyệt, chênh lệch và phạm vi tính lại; không xóa bản ghi vắng/có mặt gốc |
| Dùng DISTINCT hoặc xóa dòng để che quan hệ thuộc lớp chồng nhau | Che lỗi chuyển lớp chưa hoàn tất; sĩ số có vẻ đúng nhưng căn cứ thuộc lớp và phân bổ kết quả vẫn sai | Phát hiện xung đột, đưa hồ sơ vào cần xác minh; sửa quan hệ qua quyết định hợp lệ rồi tái lập bản danh sách có truy vết |

## Bài thực hành

Các bài độc lập, không cộng dồn dữ kiện giữa các bài. Trừ khi nêu khác, dùng HV-MH-2026.1 của Trường Minh Hòa ở mục 4, các mốc là giờ Asia/Ho_Chi_Minh, quyết định đã duyệt và không có hạn chế quyền học khác.

### Bài 1. Xét đầu cuối khoảng và hồi tố

Tiếp tục dùng Trường Minh Hòa và HV-MH-2026.1. Không có hạn chế quyền học nào khác. Xét buổi `BH-1809-A`, CSDL201-A, bắt đầu 08:00 ngày 18/09/2026; bản đầu được lập theo dữ liệu biết đến 07:55 cùng ngày.

| Người học | Dữ kiện |
|---|---|
| Mai | Lần đăng ký DK-201 và quan hệ thuộc A có hiệu lực từ 01/09; kết thúc đúng 18/09 08:00. Quyết định đã nhập 17/09. |
| Nam | Lần đăng ký DK-202 và quan hệ thuộc A bắt đầu đúng 18/09 08:00. Quyết định đã nhập 17/09. |
| Oanh | Đang chờ chỗ lúc 07:55; được xác nhận nhận chỗ lúc 08:10, quyền học và quan hệ thuộc A có hiệu lực từ 08:10, không hồi tố. |
| Phúc | Lần đăng ký DK-204 và quan hệ thuộc A từ 01/09. Ngày 19/09 có quyết định đã duyệt rút hồi tố từ 17/09 00:00, được ghi nhận lúc 19/09 09:00. |

Yêu cầu:

1. Xác định danh sách theo bản đầu và giải thích từng người được đưa vào hoặc loại ra.
2. Xác định danh sách điều chỉnh với dữ liệu biết đến 19/09 10:00.
3. Nếu Phúc đã bị ghi vắng ở bản đầu, cần giữ lại và thay đổi những thông tin nào?
4. Oanh có mặt trong phòng lúc 08:15 thì sự kiện đó có tự làm phát sinh nghĩa vụ tham dự từ 08:00 không?

### Bài 2. Chuyển lớp và hồ sơ chồng khoảng

Buổi `BH-2209-A` của A và `BH-2209-B` của B cùng bắt đầu 08:00 ngày 22/09/2026. Mốc biết thông tin là 22/09 08:00; mọi sự kiện dưới đây đã được ghi nhận ngày 21/09. Ba người đều có quyền học CSDL201 trong HK1-2026, thuộc K26/CNTT-2026.1.

| Người học / lần đăng ký | Quan hệ thuộc lớp |
|---|---|
| Quân / DK-301 | A từ 01/09 đến 22/09 08:00; B từ 22/09 08:00; chuyển lớp đã duyệt và đã kiểm tra không trùng lịch khác |
| Trang / DK-302 | A từ 01/09 đến 22/09 08:30; B từ 22/09 08:30; quyết định chuyển đã duyệt |
| Uyên / DK-303 | Hai quan hệ A và B đều từ 01/09, chưa có mốc kết thúc; không được phép học song song hai lớp, đang thiếu quyết định sửa xung đột |

Đầu ra: lập bảng kết quả cho từng người ở hai buổi, giải thích t và lý do; đề xuất cách xử lý Uyên mà không dùng loại trùng hay tự chọn một lớp. Không suy ra nghĩa vụ giữa buổi cho Trang vì chính sách chỉ xét thời điểm bắt đầu.

### Bài 3. Đối soát tranh suất cuối và nhận chỗ muộn

Buổi `BH-2409-A` bắt đầu 09:00 ngày 24/09/2026; mốc biết thông tin lúc 09:00. Sau khi xét các người học cũ và trừ suất giữ riêng hợp lệ cho Diệp đến 09:10, A chỉ còn một suất chưa phân bổ theo chỉ tiêu. Theo chính sách nhận chỗ minh họa của bài này, giữ suất chưa tạo quyền học trước khi xác nhận. Bảo và Cúc ở danh sách chờ, cùng đủ tiên quyết và không trùng lịch. Hồ sơ nhận chỗ ghi:

- Bảo có một quyết định DK-401 đã xác nhận lúc 08:58, quyền học và thuộc A từ 08:58.
- Cúc cũng có quyết định DK-402 được ghi là đã xác nhận lúc 08:58 cho cùng suất cuối, quyền học và thuộc A từ 08:58. Không có tăng chỉ tiêu hay ngoại lệ chỉ tiêu được duyệt.
- Diệp/DK-403 hoàn tất nhận suất giữ riêng hợp lệ lúc 09:05, quyền học và thuộc A từ 09:05, không hồi tố. Việc xác nhận chỉ được biết sau mốc 09:00 và không dùng suất đang tranh chấp nêu trên.

Đầu ra: viết biên bản đối soát gồm kết luận về xung đột Bảo/Cúc, hành động học vụ cần làm trước khi công bố danh sách cuối và cách đối xử với Diệp tại buổi 09:00. Nêu cách lưu bằng chứng nếu cả ba đã xuất hiện trong phòng; không tự chọn người thắng khi đầu vào không đủ căn cứ.

### Bài 4. Thiết kế bộ hồ sơ điều chỉnh sau học bù

Đây là tình huống độc lập: buổi `BH-2509-A` ngày 25/09/2026 bị hủy trước khi dạy; buổi bù `BH-2709-A` bắt đầu 08:00 ngày 27/09, liên kết tới buổi gốc. Chính sách bổ sung đã duyệt **HV-MH-2026.1-BU** của cùng cơ sở, khóa và chương trình quy định buổi bù xét người có quyền học tại chính thời điểm bắt đầu buổi bù. Bản bù v1 có mốc biết thông tin 27/09 07:55.

| Người học / lần đăng ký | Dữ kiện |
|---|---|
| Giang / DK-501 | Có quyền học và thuộc A từ 01/09, đã rút hiệu lực 26/09 00:00; biết từ 25/09 |
| Huy / DK-502 | Có quyền học và thuộc A từ 26/09 00:00; biết từ 25/09 |
| Liên / DK-503 | Ban đầu có quyền học và thuộc A từ 01/09; ngày 28/09 09:00 mới ghi nhận quyết định đã duyệt rút hồi tố từ 26/09 00:00 |

Ở bản bù v1, Huy được ghi có mặt, Liên được ghi vắng. Tính lại tại mốc biết thông tin 28/09 10:00. Đầu ra: (1) tập v1 và v2 của buổi bù; (2) bộ trường tối thiểu của bản điều chỉnh; (3) tác động chuyên cần của từng người và buổi gốc; (4) bốn tiêu chí nghiệm thu cho việc hủy, học bù, hồi tố và truy vết. Không tự sửa điểm hoặc học phí.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án 4 bài thực hành</summary>

**Bài 1. Xét đầu cuối khoảng và hồi tố**

1. Bản đầu có **Nam và Phúc**, tổng cộng 2 người. Mai đã hết hiệu lực tại đúng mốc 08:00; Nam bắt đầu đúng mốc nên được tính. Oanh chưa có quyền học tại mốc của buổi. Quyết định hồi tố của Phúc chưa được hệ thống biết tại thời điểm lập bản đầu.
2. Bản điều chỉnh có **Nam**, tổng cộng 1 người. Phúc bị loại theo quyết định có hiệu lực từ trước buổi. Oanh vẫn không thuộc danh sách chính thức của buổi bắt đầu lúc 08:00 theo chính sách đang dùng, dù việc nhận chỗ đã được biết ở lần tính lại.
3. Giữ bản danh sách và bản ghi vắng ban đầu để truy vết; lưu quyết định, người duyệt, phiên bản điều chỉnh và hiệu lực của kết quả mới. Loại kết quả vắng của Phúc khỏi phép tính nghĩa vụ của buổi theo quy trình, không xóa lịch sử hoặc tự thay bằng “có mặt”.
4. Không. Có thể ghi bằng chứng tham dự ngoài danh sách nếu quy trình cho phép. Muốn thay đổi quyền học hoặc cách tính nghĩa vụ cần quyết định theo chính sách; sự có mặt không thay thế quyết định đó.

**Bài 2. Chuyển lớp và hồ sơ chồng khoảng**

| Người học | Buổi A lúc 08:00 | Buổi B lúc 08:00 | Giải thích |
|---|---|---|---|
| Quân | Không thuộc | Chính thức | A kết thúc đúng t nên loại; B bắt đầu đúng t nên được xét vào |
| Trang | Chính thức | Không thuộc | Mốc chuyển 08:30 sau t; không đổi danh sách của hai buổi 08:00 chỉ vì chuyển giữa buổi |
| Uyên | Cần xác minh | Cần xác minh | Hai quan hệ cùng hiệu lực nhưng trái quy tắc đã nêu; không có căn cứ ưu tiên một lớp |

Tách Uyên khỏi kết luận nghĩa vụ chính thức và ghi hồ sơ đối soát cùng hai quan hệ nguồn. Bộ phận học vụ phải xác định quyết định hợp lệ, lớp đúng và mốc hiệu lực; sau đó lập bản được duyệt hoặc bản điều chỉnh nếu đã chốt. Không đánh vắng Uyên trong thời gian chưa xác minh, vì thiếu căn cứ không chứng minh vắng một nghĩa vụ đã xác định.

**Bài 3. Đối soát tranh suất cuối và nhận chỗ muộn**

Hai quyết định DK-401 và DK-402 cho cùng một suất chứng tỏ đầu vào vi phạm chỉ tiêu hoặc quy trình xác nhận nhận chỗ; không đủ dữ kiện chọn Bảo hay Cúc là người nhận hợp lệ. Biên bản cần ghi mã hai quyết định, thời điểm, căn cứ chỉ tiêu và trạng thái cần xác minh; yêu cầu thẩm quyền đối soát kết quả nhận chỗ và ban hành xử lý cho từng người trước khi công bố nghĩa vụ. Không mặc nhiên hủy cả hai quyết định hoặc chọn theo thứ tự tên.

Diệp không thuộc danh sách nghĩa vụ buổi 09:00 cả ở bản đầu lẫn bản tính lại vì hiệu lực bắt đầu 09:05, không hồi tố. Nếu có mặt, giữ bằng chứng ngoài danh sách theo quyền được phép; Bảo/Cúc cũng có thể được ghi bằng chứng trong lúc xác minh, nhưng chưa chuyển bằng chứng đó thành căn cứ đăng ký. Sau giải quyết, bảo toàn bản cũ và lý do cập nhật thay vì sửa lặng lẽ. Luồng nhận chỗ cần bảo đảm chỉ một kết quả cho suất cuối được xác nhận nhất quán với quyền học và thuộc lớp, tránh tái diễn xung đột.

**Bài 4. Thiết kế bộ hồ sơ điều chỉnh sau học bù**

1. V1 của BH-2709-A gồm **Huy và Liên**; Giang đã rút trước buổi bù. V2 gồm **Huy** vì đã biết quyết định hồi tố của Liên. Chính sách BU xét tại 27/09 08:00 nên không lấy nguyên tập của buổi gốc.
2. Bản điều chỉnh lưu mã v1/v2, sessionId buổi bù, phiên bản lịch, liên kết buổi gốc bị hủy, cơ sở, khóa, chương trình, chính sách HV-MH-2026.1-BU, t=27/09 08:00, k=28/09 10:00, các lần đăng ký, chênh lệch loại Liên, quyết định nguồn, người duyệt và phạm vi hiệu lực chuyên cần. Có các trường này mới tái dựng được vì sao và theo bản nào kết quả đổi.
3. Giữ có mặt của Huy; Giang không có nghĩa vụ buổi bù nên không tạo vắng. Giữ bản ghi vắng ban đầu của Liên để truy vết nhưng loại nó khỏi tính nghĩa vụ buổi bù theo điều chỉnh đã duyệt. Buổi gốc bị hủy không tạo vắng cho ai; không đếm đồng thời buổi hủy và buổi bù vào mẫu số. Không có dữ kiện để tự tính lại điểm hoặc học phí.
4. Bốn tiêu chí nghiệm thu: buổi gốc hủy không sinh nghĩa vụ; buổi bù dùng mốc và chính sách BU nên v1 đúng Huy/Liên; sau hồi tố được duyệt v2 chỉ có Huy và đúng lý do loại Liên; truy ngược được v1, bản ghi vắng gốc, quyết định và người duyệt mà không ghi đè bằng chứng. Mỗi tiêu chí kiểm tra một rủi ro khác nhau thay vì chỉ kiểm tra tổng sĩ số.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng mã người học và học phần chưa đủ định danh một dòng điểm danh, kể cả khi người đó chỉ đang học một lớp hiện tại?
2. Thời điểm có mặt trong phòng chứng minh được điều gì, và không tự chứng minh được điều gì về quyền học?
3. Vì sao hai bản danh sách của cùng một buổi có thể khác nhau khi mốc hiệu lực t không thay đổi?
4. Một kết quả phúc khảo làm người học đạt học phần tiên quyết có tự thêm người đó vào danh sách các buổi đã học không? Cần căn cứ gì để thay đổi?
5. Tại sao bản danh sách phải giữ phiên bản chính sách theo cơ sở, khóa và chương trình thay vì luôn dùng bản mới nhất?
6. Nếu tỷ lệ chuyên cần của người nhập lớp giữa kỳ được chia cho toàn bộ buổi của lớp, sai lệch có thể nằm ở đâu? Cần kiểm tra đơn vị nào?

<details>
<summary>Mở đáp án 6 câu hỏi tự kiểm tra</summary>

1. Một người có thể học lại cùng học phần ở kỳ khác hoặc chuyển lớp trong một lần đăng ký. Cần truy về buổi, lớp/nhóm và lần đăng ký đúng để không gộp kết quả của kỳ cũ hoặc các lần thi vào chuyên cần hiện tại.
2. Có mặt là bằng chứng về sự tham dự, không thay thế quyết định đăng ký, quan hệ thuộc lớp hay ngoại lệ đã duyệt. Tách hai lớp thông tin giúp vừa giữ bằng chứng thật vừa không tự cấp quyền học cho người ngoài danh sách.
3. Mốc biết thông tin k thay đổi có thể đưa vào một quyết định hồi tố chưa được biết khi lập bản trước. Giữ t không đổi nhưng chọn phiên bản dữ liệu khác làm tập đủ quyền học thay đổi; vì vậy cần cả t, k và liên kết giữa các bản.
4. Không tự thêm. Kết quả phúc khảo có thể thay đổi căn cứ tiên quyết nhưng vẫn cần quyết định học vụ về lần đăng ký, mốc hiệu lực và phạm vi điều chỉnh theo chính sách; có thể chỉ điều chỉnh điểm mà không đổi quyền tham dự buổi cũ.
5. Điều kiện học vụ không nhất thiết giống nhau giữa cơ sở, khóa, chương trình hoặc thời kỳ. Tính lịch sử bằng bản mới nhất có thể thay nghĩa vụ đã xác lập; chỉ áp dụng hồi tố khi có căn cứ chuyển tiếp được duyệt.
6. Mẫu số có thể chứa các buổi trước khi người học có nghĩa vụ tham dự, hoặc cả buổi đã hủy. Trước tiên xác định tập buổi có nghĩa vụ theo chính sách, rồi kiểm tra đơn vị buổi/tiết/giờ và xử lý miễn tham dự, vắng có phép; không tự coi các trạng thái này là tương đương.

</details>

## Checklist nghiệm thu

- [ ] Mỗi dòng chính thức truy về được đúng buổi, phiên bản lịch, lớp/nhóm và lần đăng ký trong kỳ tương ứng.
- [ ] Bản danh sách ghi cơ sở, khóa, chương trình áp dụng và phiên bản chính sách, không mặc định lấy phiên bản mới nhất.
- [ ] Mốc tham chiếu t, mốc biết thông tin k và múi giờ đều có giá trị rõ ràng, đủ tái dựng kết quả.
- [ ] Kiểm thử người bắt đầu đúng t được xét vào và người kết thúc đúng t bị loại theo khoảng nửa mở.
- [ ] Chuyển lớp đóng/mở quan hệ nhất quán; hồ sơ chồng khoảng bị phát hiện và có kết quả cần xác minh thay vì bị che bằng loại trùng.
- [ ] Người chờ chỗ và giữ suất tạm không bị coi là đăng ký đã xác nhận; tranh suất cuối không tạo hai quyền học vượt chỉ tiêu.
- [ ] Học lại dùng lần đăng ký hiện tại; lần thi, phúc khảo và công nhận tín chỉ không tự thay danh sách khi thiếu quyết định xử lý quyền học.
- [ ] Bản đã dùng để điểm danh được giữ nguyên; điều chỉnh hồi tố có liên kết bản cũ, quyết định nguồn, người duyệt và chênh lệch tập người.
- [ ] Hồ sơ cần xác minh và bằng chứng tham dự ngoài danh sách được tách khỏi kết luận vắng hoặc tự cấp quyền đăng ký.
- [ ] Buổi hủy không tạo nghĩa vụ; buổi chuyển lịch/học bù có liên kết và quy tắc xác định tập người được duyệt.
- [ ] Tổng hợp chuyên cần dùng đúng tập buổi có nghĩa vụ và đơn vị đo của từng người, không mặc định toàn bộ lịch lớp.
- [ ] Giảng viên chỉ thấy dữ liệu cần tổ chức giảng dạy; lý do tài chính hoặc hồ sơ nhạy cảm không bị lộ qua danh sách điểm danh.

## Kết luận

Danh sách người học có hiệu lực tại ngày lên lớp là kết quả giao giữa **quyền học của lần đăng ký**, **quan hệ thuộc lớp/nhóm** và **mốc tham chiếu của buổi học**, được giải thích bằng chính sách của đúng cơ sở đào tạo và chương trình áp dụng. Giữ riêng thời gian hiệu lực, thời gian ghi nhận và bản đã sử dụng giúp tổ chức giảng dạy đúng người, không tính vắng sai và vẫn giải trình được khi hồ sơ thay đổi muộn.

## Tài liệu tham khảo

Các nguồn dưới đây hỗ trợ tra thuật ngữ và phạm vi quản lý dữ liệu giáo dục. HV-MH-2026.1 và quy tắc khoảng nửa mở trong bài là thiết kế minh họa; không khẳng định các nguồn này bắt buộc mọi cơ sở sử dụng chính thiết kế đó.

1. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học** — Tra nội dung tổ chức giảng dạy, đăng ký học tập và trách nhiệm ban hành quy định đào tạo của cơ sở; đối chiếu văn bản áp dụng và sửa đổi nếu triển khai thật. Cổng chính thức: https://moet.gov.vn/.
2. **1EdTech, OneRoster 1.2** — Tra mô hình người học, lớp, kỳ học và quan hệ ghi danh để đối chiếu phạm vi danh sách trao đổi; không coi một bản đồng bộ ghi danh là toàn bộ lịch sử nghĩa vụ chuyên cần. Cổng tiêu chuẩn chính thức: https://www.1edtech.org/.
3. **Ed-Fi Alliance, Ed-Fi Data Standard: Enrollment và Attendance** — Tra các khái niệm StudentSectionAssociation và StudentSectionAttendanceEvent để phân biệt quan hệ thuộc lớp với sự kiện tham dự theo buổi/ngày. Tài liệu chính thức: https://docs.ed-fi.org/.
