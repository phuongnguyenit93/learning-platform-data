# Thiết kế bộ dữ liệu giả lập không sử dụng thông tin người bệnh thật

> **Trọng tâm:** Bộ dữ liệu thực hành phải giúp người học phân biệt hồ sơ người bệnh, lịch hẹn, lượt khám, yêu cầu dịch vụ và bản ghi kết quả, đồng thời kiểm tra được các quan hệ giữa chúng. **Nguyên tắc cốt lõi:** Mỗi kết luận phải dựa vào dữ kiện đã cho và giữ đúng phạm vi hồ sơ, lượt, phiên bản, quyền xem hoặc chỉ số điểm; trùng nhãn không thay thế bằng chứng. Toàn bộ bài dùng thẻ giấy và bảng tĩnh tự tạo, không lấy dữ liệu từ người bệnh, hệ thống thật, nhật ký thật hoặc tài liệu nghiệp vụ có thông tin cá nhân.

Các mã NB01, NB02, NB03, LH7, LK7, DV1 và K1 dưới đây chỉ là nhãn trong lớp học. Các số dạng 600000 là **điểm mô phỏng không quy đổi**, không phải tiền, giá dịch vụ, quyền lợi bảo hiểm hay chỉ dẫn thu, chi. Không nhập bộ dữ liệu này vào hệ thống vận hành. Bài không mô tả quy trình chuyên môn, không hướng dẫn chẩn đoán, điều trị hoặc ra quyết định đối với người bệnh thật.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Lập bảng dữ liệu tối thiểu cho năm loại đối tượng khác nhau mà không dùng một trường thông tin cá nhân thật nào.
2. Tạo một cặp hồ sơ có cờ cùng danh tính do đề bài xác nhận và một hồ sơ chỉ giống nhãn hiển thị, không đánh đồng hai trường hợp.
3. Thiết kế hai kiểm tra riêng cho yêu cầu lặp và xung đột tài nguyên, kể cả khi nhãn phòng khác nhau.
4. Tách dữ liệu hiện tại, dữ liệu lịch sử, phiên bản và quyền xem thành các chiều độc lập.
5. Tính và phân biệt tổng nhóm, phần quan sát và phần còn lại trong dãy điểm nối tiếp được đề cho, không cộng lẫn lượt cũ hoặc các tiểu ca độc lập.
6. Viết bảng kết quả kỳ vọng đủ rõ để một nhóm học khác tự đối chiếu trên giấy.

## 1. Chọn dữ kiện theo câu hỏi cần kiểm tra

Một bộ dữ liệu lớn chưa chắc giúp phát hiện sai lệch. Nếu mọi hồ sơ đều khác nhau, mọi yêu cầu đều hợp lệ và chỉ có một phiên bản, người học chỉ kiểm tra được trường hợp thuận lợi. Ngược lại, thêm tên, địa chỉ hoặc mô tả chuyên môn không giúp trả lời câu hỏi về yêu cầu lặp hay phiên bản, nhưng làm phạm vi dữ liệu khó kiểm soát hơn.

Với mỗi câu hỏi, chỉ giữ dữ kiện làm thay đổi đáp án:

| Câu hỏi nghiệp vụ trong lớp học | Dữ kiện cần có | Dữ kiện không cần tạo |
|---|---|---|
| Hai thẻ có được xếp vào cùng nhóm danh tính giả lập không? | Mã thẻ, cờ danh tính do đề cung cấp, trạng thái phê duyệt giả lập | Họ tên, ngày sinh, số giấy tờ, thông tin liên hệ có thật |
| Đây có phải cùng một yêu cầu gửi lại không? | Mã yêu cầu và nội dung thẻ được lặp nguyên vẹn | Địa chỉ mạng, nhật ký của hệ thống thật |
| Hai yêu cầu có tranh chấp cùng tài nguyên không? | Nhãn khoảng chung, nhãn tài nguyên, nhãn phòng | Lịch làm việc thật, giờ hẹn thật, danh tính nhân sự |
| Bản ghi nào thuộc lượt đang xét? | Liên kết hồ sơ, lượt và bản ghi | Nội dung kết quả chuyên môn |
| Có đọc nhầm bản cũ thành bản hiện hành không? | Nhãn phiên bản, quan hệ trước/sau, cờ duyệt và quyền xem | Thông tin sức khỏe hay tệp kết quả thật |
| Tổng điểm của một kịch bản có khớp không? | Điểm gốc, độ lệch của riêng kịch bản, các nhóm điểm nếu đã được cho | Đồng tiền, tài khoản, cách thanh toán hoặc chính sách bảo hiểm thật |

**Nguyên tắc lựa chọn:** Nếu bỏ một trường mà đáp án vẫn xác định được và mục tiêu kiểm tra không đổi, hãy cân nhắc bỏ trường đó. Nếu thiếu một trường khiến có hai đáp án đều hợp lý, bổ sung giả định công khai trong đề, không tự điền khi chấm.

## 2. Phân biệt các loại đối tượng trước khi tạo thẻ

Trong phạm vi BUSINESS_DOMAIN_HEALTHCARE, các đối tượng liên quan nhưng không thay thế cho nhau:

| Loại đối tượng | Ý nghĩa trong bài giấy | Ví dụ nhãn | Không được suy diễn |
|---|---|---|---|
| Hồ sơ người bệnh giả lập | Thẻ đại diện cho một chủ thể trong bộ đề | NB01, NB02, NB03 | Hai thẻ giống nhãn hiển thị chưa chắc cùng danh tính |
| Lịch hẹn giả lập | Thẻ giữ chỗ cho một khoảng chung của bài | LH7 | Có thẻ lịch không tự chứng minh đã có lượt |
| Lượt khám giả lập | Thẻ gom các quan hệ của một lượt đang được đối chiếu | LK7 hoặc lượt cũ LK2 | Cùng nhóm danh tính không có nghĩa mọi lượt là một lượt |
| Yêu cầu dịch vụ giả lập | Thẻ yêu cầu gắn với một lượt; không có mô tả thực hiện | DV1, DV2 | Không đồng nhất yêu cầu với bản ghi kết quả |
| Bản ghi kết quả giả lập | Thẻ nội dung mờ dùng kiểm tra nguồn gốc và phiên bản | K1, K2 | Nhãn mới hơn không tự cấp quyền xem hoặc chứng minh đã được duyệt |

Mã YC1 và YC2 ở phần sau là **yêu cầu đặt chỗ trong bài giấy**, không phải DV1 và DV2. Khi đặt tên cột, cần ghi rõ loại yêu cầu thay vì dùng chung một cột tên “request” cho hai ý nghĩa khác nhau.

```mermaid
flowchart LR
    NB["Thẻ hồ sơ giả lập"] --> LH["Thẻ lịch hẹn"]
    NB --> LK["Thẻ lượt"]
    LH -. Liên hệ nếu đề có cung cấp .-> LK
    LK --> DV["Thẻ yêu cầu dịch vụ"]
    LK --> K["Thẻ bản ghi mờ"]
    K --> V["Quan hệ phiên bản"]
    Q["Quyền xem giả lập"] -. Kiểm tra riêng .-> K
```

Sơ đồ biểu diễn loại quan hệ cần phân biệt, không khẳng định một quy trình thực tế hay số lượng bắt buộc. Khi đề không cho liên kết lịch với lượt, không tự thêm liên kết chỉ vì hai mã có cùng chữ số.

Việc tách hồ sơ khỏi lượt và lịch hẹn phù hợp ranh giới khái niệm trong [HL7 FHIR R4 Patient](https://hl7.org/fhir/R4/patient.html) và [Encounter, mục Boundaries and Relationships](https://hl7.org/fhir/R4/encounter.html). Các thẻ trong bài không phải tài nguyên FHIR và không dùng để thử trên máy chủ.

## 3. Cách tạo dữ liệu từ đầu, không chuyển đổi dữ liệu thật

### 3.1. Bắt đầu từ quy tắc và nhãn trừu tượng

Người biên soạn viết trước câu hỏi, điều kiện và kết quả kỳ vọng. Sau đó mới tạo các thẻ vừa đủ cho câu hỏi đó. Nhãn có thể là NB01, LK7, M1; không cần tên người, số điện thoại, địa chỉ hay số định danh có hình thức giống thật.

Không dùng cách sao chép bảng thật rồi xóa cột tên. Không dùng hồ sơ thật làm mẫu để đổi vài ký tự. Mã thay thế vẫn có thể giữ lại mối liên hệ với một người nếu xuất phát từ nguồn thật. Bài này yêu cầu dữ liệu **được tạo mới hoàn toàn**, không có bảng ánh xạ ngược, không có người thật làm nguyên mẫu.

[NIST SP 800-188](https://csrc.nist.gov/pubs/sp/800/188/final) phân biệt các phương pháp giảm liên hệ định danh và nhấn mạnh việc đánh giá rủi ro; che tên đơn thuần không đồng nghĩa đã bảo đảm an toàn. Lựa chọn tạo thẻ từ quy tắc, không từ dữ liệu thật, là giới hạn sư phạm của bài này, không phải hướng dẫn xử lý hay công bố bộ dữ liệu thực tế.

### 3.2. Tách bảng đầu vào khỏi bảng đáp án

Một gói thực hành nên có ba lớp trên giấy:

- **Thẻ đầu vào:** những gì người học được phép biết khi làm bài.
- **Quy ước của đề:** cách hiểu cờ danh tính, nhãn phiên bản, phạm vi tính điểm, vai trò và phê duyệt giả lập.
- **Phiếu đối chiếu:** kết quả kỳ vọng, lý do và quan hệ phải giữ nguyên.

Không đưa đáp án “đây là hồ sơ cần gộp” vào một cột được dùng làm căn cứ suy luận, trừ khi mục tiêu bài chỉ là kiểm tra bước sau khi danh tính đã được xác nhận. Trong bài này, **cờ cùng danh tính là dữ kiện được cho**, không phải kết quả của một thuật toán nhận diện người.

### 3.3. Đóng băng và đặt tên phạm vi

Trên trang đầu của gói giấy, ghi tối thiểu:

```text
bo_de: luot-kham
phien_ban_bo_de: ban-giay-2
nguon: tao-moi-hoan-toan
co_du_lieu_ca_nhan_that: khong
co_ket_noi_he_thong_that: khong
don_vi_so: diem-mo-phong-khong-quy-doi
quy_tac: tach-tieu-ca-va-giu-dung-day-noi-tiep-duoc-cho
```

Đây là mô tả thẻ, không phải cấu hình để chạy một chương trình. Khi thay đổi dữ kiện, tạo phiên bản bộ đề khác và sửa phiếu đối chiếu tương ứng. Không sửa đề của một nhóm trong lúc nhóm khác vẫn đang làm bản cũ.

## 4. Bộ thẻ tối thiểu cho ngữ cảnh `luot-kham`

### 4.1. Hồ sơ trùng và hồ sơ chỉ giống nhãn

| Mã hồ sơ | Nhãn hiển thị trừu tượng | Thẻ liên hệ trừu tượng | Cờ danh tính do đề xác nhận |
|---|---|---|---|
| NB01 | NHAN-A | LIENHE-A | Cùng nhóm danh tính với NB02 |
| NB02 | NHAN-A | LIENHE-B | Cùng nhóm danh tính với NB01 |
| NB03 | NHAN-A | LIENHE-A | Khác danh tính với NB01 và NB02 |

NHAN-A chỉ là chuỗi ký hiệu. LIENHE-A và LIENHE-B không có định dạng điện thoại, địa chỉ hay tài khoản và không dùng để liên hệ. NB01/NB02 cố ý khác thẻ liên hệ nhưng được giảng viên xác nhận cùng danh tính; NB03 cố ý có cùng nhãn và cùng LIENHE-A với NB01 nhưng khác danh tính. Cả việc suy ra “khác liên hệ thì khác người” lẫn “giống thông tin hiển thị thì là một người” đều sai trong bộ đề này.

**GT0 → GT1** là hai nhãn phiên bản bằng chứng định danh hư cấu do giảng viên cho sẵn là thuộc cùng một chủ thể giả lập. Thẻ chỉ có nhãn và quan hệ kế tiếp, không có số định danh hay hình ảnh giấy tờ thật. Giữ GT0 trong lịch sử khi đối chiếu GT1; quan hệ này không tự cấp quyền ghép hồ sơ hoặc đọc các thẻ khác. Không tìm kiếm người thật để xác minh các nhãn.

Đề cho một **phiếu phê duyệt giả lập độc lập** cho việc xếp NB01 và NB02 vào cùng nhóm đối chiếu. Vai trò lập đề xuất không được đồng thời đóng vai phê duyệt trong cùng tiểu ca. Nếu bỏ phiếu duyệt khỏi đầu vào, kết quả đúng là giữ trạng thái chờ duyệt, không tự thực hiện ghép nhóm.

Việc ghép nhóm trên giấy không xóa thẻ nguồn và không gom các lượt thành một. Bảng quan hệ gốc cần được giữ để kiểm tra:

| Thẻ lượt | Hồ sơ nguồn | Bản ghi mờ liên quan | Ghi chú phạm vi |
|---|---|---|---|
| LK7 | NB01 | K1 | Lượt đang xét |
| LK2 | NB02 | K0 | Lượt cũ, độc lập với LK7 |

LK2 có một giá trị **100000 điểm mô phỏng của riêng lượt cũ**. Số này không thuộc tổng của LK7 và không trở thành một phần của LK7 sau khi NB01, NB02 được xếp chung nhóm danh tính.

### 4.2. Một lịch, yêu cầu lặp và xung đột qua phòng

LH7 biểu diễn một khoảng chung duy nhất. Không gán ngày hoặc giờ thật. M1 là thẻ tài nguyên, PHONG-A và PHONG-B là hai nhãn phân biệt trên giấy.

| Thẻ nhận vào | Mã yêu cầu đặt chỗ | Lịch | Tài nguyên | Phòng | Tính chất được cài vào đề |
|---|---|---|---|---|---|
| Lần nhận A | YC1 | LH7 | M1 | PHONG-A | Yêu cầu gốc |
| Lần nhận B | YC1 | LH7 | M1 | PHONG-A | Lặp nguyên vẹn cùng yêu cầu YC1 |
| Lần nhận C | YC2 | LH7 | M1 | PHONG-B | Yêu cầu khác nhưng dùng cùng M1 trong khoảng LH7 |

Quy ước bài giấy: YC1 đã chiếm thẻ M1 tại LH7 trước khi xét YC2. Lần B không tạo thêm một yêu cầu độc lập. YC2 phải được ghi nhận là trường hợp xung đột tài nguyên để người học giải thích, dù nhãn phòng khác nhau. Bài không yêu cầu xử lý lịch thật, chọn người phục vụ hoặc tự động tìm chỗ thay thế.

Hai kiểm tra này cần hai đáp án riêng:

- **Yêu cầu lặp:** nhận biết cùng YC1 để không đếm hai yêu cầu từ hai lần nhận.
- **Xung đột:** YC2 là yêu cầu khác, nhưng không được coi là hợp lệ chỉ vì khác phòng.

Nếu chỉ tạo hai thẻ giống hệt nhau thì chưa kiểm tra được xung đột giữa hai yêu cầu độc lập. Nếu chỉ tạo hai phòng khác nhau và bỏ M1 thì thiếu dữ kiện để nhận ra tranh chấp tài nguyên.

### 4.3. Phiên bản bản ghi và quyền xem

K1 là thẻ bản ghi mờ của LK7, được đề cho là bản hiện hành đã duyệt ban đầu. K2 được đề cho là bản sửa đổi kế tiếp của K1, vẫn thuộc cùng chuỗi nguồn gốc. K0 vẫn thuộc LK2. Nội dung trên các thẻ chỉ ghi “NỘI_DUNG_MỜ”, không có thông số, nhận định hoặc hướng dẫn chuyên môn.

Phiếu quan hệ phiên bản cần chỉ ra tối thiểu:

| Thuộc tính | Điều cần thể hiện trên giấy |
|---|---|
| Nguồn gốc | K2 kế tiếp K1; không đổi K0 thành bản của LK7 |
| Lịch sử | K1 còn được lưu trong chuỗi lịch sử sau khi có K2 |
| Phê duyệt giả lập | Có thẻ duyệt độc lập trước khi đánh dấu K2 là bản được phép dùng trong tiểu ca |
| Quyền xem | Vai trò xem bản hiện hành không mặc nhiên được xem lịch sử hoặc duyệt bản sửa |
| Lý do thay đổi | Mã lý do trừu tượng, không có lời kể về người thật |

**Nhánh chính của bộ `luot-kham`:** Các nhãn phong bì 1, 3, 3, 2 lần lượt cho thấy K1 được lập, đề nghị nhắc đính chính K2 xuất hiện hai lần, rồi bằng chứng K1 đã trả mới có mặt. Chỉ bổ sung một dòng ghi nhận đính chính vào phiếu giả lập khi đã có thẻ 2 và thẻ duyệt K2 độc lập; trước đó ghi “chờ căn cứ”. K1 vẫn nằm trong lịch sử. Đây là bài đọc thẻ trên giấy, không phát hay gửi thông báo thật.

**Biến thể chỉ so số phiên bản, không quyết định ghi nhận đính chính.** Một tiểu ca độc lập khác cho phong bì thẻ niêm phong sẵn, mở theo chuỗi **nhãn số sửa đổi 1, 3, 3, 2**. Các số này không phải thời gian thực, số lượt hay mã K1/K2. Quy ước riêng của tiểu ca: các thẻ đều đã có cờ duyệt giả lập hợp lệ, cùng thuộc một chuỗi; hai thẻ số 3 giống nguyên vẹn; vai trò đang xét được xem bản hiện hành và số lớn hơn là bản mới hơn. Người học ghi số sửa đổi hiện hành sau mỗi lần mở thẻ. Không ghép chuỗi số này vào chuỗi K1/K2 khi đề chưa cho quan hệ giữa chúng.

Để kiểm tra quyền, tạo một phiếu khác cho vai trò không được xem nội dung mờ. Kết quả phải là không được xem, kể cả khi bản ghi có số sửa đổi cao nhất. Như vậy, phép kiểm tra “bản nào mới hơn” không bị dùng thay cho phép kiểm tra “ai được xem”.

### 4.4. Dãy điểm nối tiếp và các phạm vi đối chiếu

Trong tiểu ca điểm của LK7, đề cho hai thẻ:

| Thẻ | Điểm mô phỏng không quy đổi |
|---|---:|
| DV1 | 600000 |
| DV2 | 300000 |
| Tổng điểm gốc của LK7 | 900000 |

Trong ca chính `luot-kham`, đề **cho sẵn dãy ranh giới điểm nối tiếp**: **900000 → 600000 → 150000**. Các độ lệch -300000 rồi -450000 cũng là dữ kiện in sẵn. Người học chỉ kiểm tra phép trừ và tên chỉ số; không thực hiện, đề nghị hay diễn giải thành một hành động tài chính, chăm sóc hoặc nghiệp vụ chuyên môn.

| Mốc trên phiếu LK7 | Chỉ số được đối chiếu | Độ lệch được cho từ mốc trước | Giá trị điểm |
|---|---|---:|---:|
| Gốc | Tổng gốc | Không áp dụng | 900000 |
| Sau độ lệch thứ nhất | Tổng nhóm cần đối chiếu | -300000 | 600000 |
| Sau độ lệch thứ hai | Phần còn lại sau quan sát | -450000 | 150000 |

Hai phép tính là `900000 - 300000 = 600000` và `600000 - 450000 = 150000`. Mốc thứ hai bắt đầu từ 600000, **không bắt đầu lại từ 900000**. Tên chỉ số thay đổi có chủ đích: 600000 là tổng nhóm, còn 150000 là phần còn lại sau quan sát, không phải một tổng nhóm mới.

Phiếu giảng viên cho phân nhóm cuối của LK7: **A = 150000, B = 350000, C = 100000** điểm; `150000 + 350000 + 100000 = 600000`. Các nhóm chỉ là nhãn trách nhiệm giả lập trong bài đối chiếu tổng, không ánh xạ sang người bệnh, bên bảo hiểm hoặc bên phải thanh toán ngoài đời. Chỉ biết tổng thì không suy ra được các nhóm; phân nhóm này đúng vì đề đã cung cấp.

Phiếu quan sát tách riêng hai mốc của B và một nhóm bổ sung C:

| Nhãn quan sát tĩnh | Thuộc nhóm nào của LK7 | Điểm được cho |
|---|---|---:|
| Mốc quan sát thứ nhất | B | 200000 |
| Mốc quan sát tiếp theo, thêm vào mốc trước | B | 150000 |
| Nhóm bổ sung độc lập với B | C | 100000 |

Vì đề ghi rõ đây là hai phần được cộng của B, tổng quan sát B là `200000 + 150000 = 350000`; không hiểu 150000 ở mốc sau là ảnh thay thế 200000. C có 100000 riêng, nên tổng quan sát là `350000 + 100000 = 450000`. Đối chiếu tĩnh: `600000 - 450000 = 150000`, bằng phần A chưa nằm trong phiếu quan sát. Không có chỉ dẫn chuyển điểm hay hành động thật nào.

**Các lần xuất hiện của 100000 không được nhập làm một nguồn:** C của LK7 có 100000; LK2 cũng có 100000 nhưng ở lượt cũ; con số trong mỗi bảng phải luôn đi kèm mã lượt và nhãn nhóm. Hai lần nhắc đến C trong bảng phân nhóm và bảng quan sát vẫn là cùng C, không được cộng C hai lần. Không đưa điểm LK2 vào LK7, không bù trừ hai lượt, không cộng các mốc 900000, 600000, 150000 thành một tổng.

Các mã lưu trữ tùy chọn TH8, CP1, CP2, RT8 chỉ là nhãn mờ ngoài bộ tối thiểu. Không gán nội dung, điểm, số lượng hay quy trình cho các mã này và không đưa chúng vào phép tính.

## 5. Ma trận dữ kiện, đáp án và giới hạn suy luận

Khi thiết kế một bộ đề, nên kiểm tra từng dòng theo ba cột: dữ kiện nào quyết định, quan hệ nào phải giữ và điều gì không được tự suy ra.

| Mã ca | Điều được kiểm tra | Dữ kiện quyết định | Quan hệ phải giữ |
|---|---|---|---|
| DL-01 | Cặp cùng danh tính giả lập dù khác liên hệ | Cờ của NB01/NB02, GT0 → GT1 được cho và phiếu duyệt độc lập | Giữ thẻ nguồn, bằng chứng cũ và lượt nguồn |
| DL-02 | Hồ sơ giống nhãn nhưng khác danh tính | Cờ khác danh tính của NB03 | NB03 không vào nhóm NB01/NB02 |
| DL-03 | Nhận lại một yêu cầu | Hai lần nhận cùng YC1, nội dung không đổi | Một yêu cầu độc lập YC1 |
| DL-04 | Xung đột qua phòng | YC1/YC2 cùng LH7 và M1 | Khác phòng không bỏ được xung đột M1 |
| DL-05 | Giữ nguồn gốc khi có bản sửa | K2 kế tiếp K1 của LK7 | K0 vẫn thuộc LK2, K1 vẫn có trong lịch sử |
| DL-06 | Không lùi bản khi thẻ đến muộn | Chuỗi số sửa đổi 1, 3, 3, 2 và quy ước riêng | Không suy ra quyền xem từ số sửa đổi |
| DL-07 | Không trộn tổng giữa lượt | LK7 có 900000 điểm gốc; LK2 có 100000 điểm riêng | Điểm lượt cũ đứng ngoài phạm vi LK7 |
| DL-08 | Đối chiếu dãy điểm nối tiếp | 900000 giảm 300000 thành 600000 rồi giảm 450000 còn 150000 | Tách tổng nhóm 600000 khỏi phần còn lại 150000 |
| DL-09 | Kiểm tra nhóm và quan sát | A/B/C = 150000/350000/100000; B quan sát 200000 rồi thêm 150000, C riêng 100000 | Không cộng C hai lần hoặc nhầm C với LK2 |

Ma trận này giúp phát hiện thiếu dữ kiện trước khi phát đề. Ví dụ, nếu xóa cờ khác danh tính của NB03, người học không có căn cứ kết luận từ nhãn và thẻ liên hệ; cần trả lại đề để bổ sung, không chấm sai người học vì họ không đoán đúng ý người biên soạn.

## 6. Cách tổ chức một vòng thực hành trên giấy

1. **Chốt phạm vi:** Ghi rõ đang kiểm tra danh tính, đặt chỗ, phiên bản hay điểm. Mỗi tiểu ca dùng đầu vào riêng; riêng dãy điểm LK7 phải giữ thứ tự nối tiếp đã cho.
2. **Kiểm kê thẻ:** Đếm loại thẻ và kiểm tra nhãn tham chiếu có tồn tại trong phần được phát. Việc thiếu phiếu duyệt trong ca cố ý thiếu duyệt phải được ghi rõ là biến thể của đề.
3. **Đọc quy ước:** Nhóm học xác nhận đơn vị điểm, ý nghĩa cờ danh tính, quy tắc đọc số sửa đổi và các quyền được cho.
4. **Làm phiếu dự kiến:** Ghi kết quả trước khi mở đáp án. Mỗi kết luận phải dẫn về một dữ kiện, không dùng kinh nghiệm về một bệnh viện hoặc hệ thống ngoài đời.
5. **Đối chiếu theo từng ca:** So kết quả với phiếu chuẩn. Nếu sai, phân biệt sai vì đề thiếu dữ kiện, vì đọc nhầm phạm vi hay vì suy luận sai.
6. **Đặt lại bộ thẻ:** Thu hồi các dấu đã đánh trên bản làm việc hoặc dùng bản sao trắng trước tiểu ca độc lập tiếp theo. Không tự tách hai bước của dãy điểm thành hai ca cùng khởi đầu 900000.
7. **Ghi phiên bản đề:** Nếu sửa một cờ hoặc quy ước, ghi bản mới và kiểm tra lại tất cả đáp án bị ảnh hưởng.

Một bộ đề có thể dùng lại với nhiều nhóm mà không cần biến số ngẫu nhiên. Dữ kiện cố định và đáp án rõ thường hữu ích hơn cho mục tiêu tìm lỗi phạm vi. Nếu muốn thêm biến thể, thay đúng một yếu tố mỗi lần và nêu mục tiêu của thay đổi.

## Sản phẩm mẫu: gói giấy `luot-kham` và phiếu nghiệm thu

**Bối cảnh và đầu vào:** Giảng viên phát bản `ban-giay-2` cho một nhóm lập phiếu và một nhóm độc lập đối chiếu. Gói gồm ba thẻ NB01/NB02/NB03 với cờ danh tính ở mục 4.1, GT0 → GT1, hai lượt LK7/K1 và LK2/K0, ba lần nhận A/B/C của YC1/YC1/YC2 trên LH7–M1, K2 kế tiếp K1, phong bì 1, 3, 3, 2 và phiếu điểm LK7. Các phiếu duyệt danh tính và K2 đều được cho sẵn, do vai trò giả lập khác vai trò lập đề xuất ký nhãn. Hai nhóm không truy cập hệ thống hay tìm dữ liệu ngoài bộ giấy.

Phiếu quyền gồm ba vai trò độc lập: **XEM-HIEN-HANH** chỉ được xem bản mờ hiện hành đã duyệt; **DOI-CHIEU-LICH-SU** được xem chuỗi mờ K1/K2; **KHONG-XEM** không được xem nội dung mờ nào. Không vai trò nào có quyền duyệt chỉ vì có quyền xem. Quyền và dấu duyệt là dữ kiện của đề, không phải tài khoản thật.

**Sản phẩm đầu ra hoàn chỉnh:** Nhóm nộp bảng kết quả dưới đây, ghi `bo_de=luot-kham`, `phien_ban=ban-giay-2`, `don_vi=diem-mo-phong-khong-quy-doi` ở đầu phiếu. Mỗi dòng là một tiêu chí nghiệm thu dạng Cho trước–Khi–Thì; người đối chiếu có thể chấm mà không đoán ý nhóm lập phiếu.

| Mã | Cho trước | Khi đối chiếu trên giấy | Thì kết quả kỳ vọng |
|---|---|---|---|
| NT-01 | NB01/NB02 cùng danh tính theo cờ, khác LIENHE-A/B; phiếu duyệt độc lập hợp lệ | Xếp nhóm danh tính | Cặp NB01/NB02 được ghi cùng nhóm; NB03 vẫn riêng dù giống nhãn và LIENHE-A của NB01 |
| NT-02 | GT1 kế tiếp GT0 của cùng chủ thể theo đề | Ghi lịch sử bằng chứng | GT1 là nhãn kế tiếp; GT0 còn trong lịch sử; không coi đó là quyền tự ghép thẻ khác |
| NT-03 | LK7→NB01/K1; LK2→NB02/K0 | Đối chiếu sau xếp nhóm | Giữ nguyên hai lượt và thẻ nguồn; 100000 của LK2 vẫn nằm ngoài LK7 |
| NT-04 | A/B cùng YC1, nội dung như nhau; C là YC2, cùng LH7/M1, khác phòng | Đếm yêu cầu và kiểm tra xung đột | A/B chỉ biểu diễn một YC1; YC2 khác yêu cầu và xung đột M1, không được gắn nhãn “không xung đột” |
| NT-05 | K2 kế tiếp K1 và có duyệt độc lập | Đọc bằng XEM-HIEN-HANH rồi DOI-CHIEU-LICH-SU | Vai trò đầu chỉ thấy K2; vai trò sau đối chiếu được K1/K2; K0 vẫn ở LK2 |
| NT-05b | Nhánh chính: thẻ 3 xuất hiện hai lần trước thẻ 2; duyệt K2 độc lập | Rà phiếu sau khi mở đủ thẻ | Trước thẻ 2 không có dòng đính chính; sau đó có đúng một dòng và vẫn giữ K1 |
| NT-06 | Phong bì đã duyệt 1, 3, 3, 2, hai thẻ 3 giống nhau | Ghi bản hiện hành sau mỗi lần mở | Kết quả 1, 3, 3, 3; không tự gọi thẻ số 3 là K2 |
| NT-07 | KHONG-XEM không có quyền nội dung | Xét thẻ mới nhất | Kết quả vẫn là không được xem; không chép nội dung sang phiếu của vai trò này |
| NT-08 | Dãy điểm, nhóm và quan sát đều được giảng viên cung cấp | Hoàn thành bảng số học tĩnh | 900000−300000=600000; 200000+150000+100000=450000; 600000−450000=150000; tổng nhóm vẫn là 600000 |

Phiếu số học nộp kèm phải ghi đủ loại chỉ số, không chỉ một con số cuối:

| Chỉ số LK7 | Kết quả điểm | Căn cứ |
|---|---:|---|
| Tổng gốc | 900000 | DV1 600000 + DV2 300000 |
| Tổng nhóm sau độ lệch thứ nhất | 600000 | 900000 − 300000; cũng bằng A150000 + B350000 + C100000 |
| Quan sát nhóm B | 350000 | Hai phần B: 200000 + 150000 |
| Quan sát nhóm C | 100000 | Phiếu C riêng, không phải LK2 |
| Tổng quan sát | 450000 | B350000 + C100000 |
| Phần còn lại sau quan sát | 150000 | 600000 − 450000; khớp A150000 |

**Các lựa chọn thiết kế và lý do:**

1. **Đặt trường hợp giống và khác trong cùng bộ thẻ:** NB01/NB02 khác liên hệ nhưng cùng danh tính, còn NB03 giống liên hệ nhưng khác danh tính. Nhờ đó không thể đạt chỉ bằng so chuỗi liên hệ.
2. **Giữ đồ thị nguồn thay vì ghi đè:** Xếp nhóm danh tính và cập nhật GT/K không xóa LK2/K0 hoặc bản cũ. Điều này cho phép phát hiện kết quả đúng số nhưng sai nguồn.
3. **Tách ba trục phiên bản–duyệt–quyền:** Một bản có số lớn không thay thế dấu duyệt hoặc quyền xem. Phong bì độc lập giúp kiểm tra thứ tự mà không gán thêm quan hệ chưa có.
4. **Ghi loại chỉ số cạnh điểm:** Tổng nhóm, quan sát và phần còn lại có vai trò khác nhau. Nhờ nhãn rõ, 150000 cuối không bị dùng thay tổng nhóm 600000 và C không bị cộng lặp.

**Nhánh ngoại lệ có đáp án nghiệm thu:** Với một bản sao thiếu phiếu duyệt K2, XEM-HIEN-HANH không được coi K2 là bản đã được phép dùng; K1 đã duyệt vẫn là bản hiện hành của tiểu ca và đề xuất K2 ở trạng thái chờ. Với bản sao mất cờ danh tính NB03, ghi “chưa đủ dữ kiện về danh tính”, không tự gán NB03 vào nhóm. Nếu bảng nhóm bị rút khỏi đầu vào, các mốc điểm vẫn kiểm tra được nhưng không được tự suy ra A/B/C. Các bản sao ngoại lệ mang nhãn riêng, không sửa ngầm bản `ban-giay-2` đang được nhóm khác sử dụng.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả với bài học | Cách sửa trong bộ giấy |
|---|---|---|
| Dùng dữ liệu thật rồi gọi là “đã giả lập” | Bộ đề vẫn có thể liên quan tới người thật | Tạo mới hoàn toàn bằng nhãn trừu tượng; không dùng bảng ánh xạ |
| Dùng số điện thoại bịa để bài trông thật | Không cần thiết và có thể trùng dữ kiện thật | Dùng LIENHE-A, không có định dạng liên lạc |
| Mọi hồ sơ đều có nhãn khác nhau | Không phát hiện lỗi gộp dựa vào thông tin hiển thị | Giữ NB03 giống nhãn nhưng có cờ danh tính khác |
| Gộp NB01/NB02 rồi cộng tất cả lượt | Lẫn LK2 với LK7 | Giữ hai chiều: nhóm danh tính và lượt nguồn |
| Đếm số lần nhận thay cho số yêu cầu | YC1 bị đếm hai lần | Phân biệt nhãn lần nhận với mã yêu cầu |
| Chỉ nhìn nhãn phòng | Bỏ sót xung đột M1 | Đối chiếu cả LH7 và M1 |
| Chỉ giữ K2 và bỏ K1 | Không kiểm tra được nguồn gốc bản sửa | Giữ chuỗi K1/K2 và trạng thái duyệt riêng |
| Cứ bản đến sau là bản mới hơn | Chuỗi 1, 3, 3, 2 bị lùi về 2 | Áp dụng quy ước số sửa đổi đã nêu, không dùng thứ tự nhận làm độ mới |
| Cho mọi vai trò thấy mọi thẻ | Không kiểm tra được ranh giới truy cập | Có phiếu quyền riêng và ít nhất một ca bị từ chối xem |
| Gắn mọi số vào một bảng tổng | Lẫn 100000 của LK2, đếm C hai lần hoặc coi 150000 còn lại là tổng nhóm | Ghi mã lượt, loại chỉ số và mốc; nhóm tổng 600000, quan sát 450000, còn lại 150000 |
| Thiếu phân nhóm nhưng vẫn buộc trả đủ A/B/C | Đáp án trở thành đoán ý | Chấp nhận “chưa đủ dữ kiện phân nhóm”; trong ca chính phải giữ phiếu nhóm do giảng viên cung cấp |

## Bài thực hành

Mỗi bài dưới đây là một tiểu ca độc lập; dữ kiện cần thiết được nhắc lại để tự giải. Chỉ dùng nhãn, cờ và điểm đã cho, viết đáp án trước khi mở phần gợi ý.

### Bài 1. Hồ sơ và lượt nguồn

**Đầu vào:** NB01 dùng NHAN-A/LIENHE-A; NB02 dùng NHAN-A/LIENHE-B; cờ giảng viên xác nhận chúng cùng danh tính. NB03 dùng NHAN-A/LIENHE-A nhưng cờ ghi khác danh tính. GT0 → GT1 được cho là cùng chủ thể hư cấu. LK7 gắn NB01/K1; LK2 gắn NB02/K0 và có 100000 điểm riêng. **Đầu ra:** Phiếu quyết định nhóm kèm lý do và các liên kết nguồn, trả lời bốn câu sau.

1. Vì sao NB03 không được xếp chung nhóm với NB01 dù có cùng NHAN-A và LIENHE-A?
2. Bỏ phiếu phê duyệt giả lập nhưng giữ cờ cùng danh tính của NB01/NB02. Trạng thái xử lý trên giấy nên là gì?
3. Khi phiếu duyệt đã có, LK2/K0 và 100000 điểm của LK2 có trở thành một phần của LK7 không? Nêu hai liên kết nguồn phải giữ.
4. Khi ghi nhận GT1, có xóa GT0 hoặc dùng GT1 làm quyền đọc K1 không?

### Bài 2. Yêu cầu đặt chỗ

**Đầu vào:** A=(YC1,LH7,M1,PHONG-A); B lặp nguyên vẹn A; C=(YC2,LH7,M1,PHONG-B). LH7 là một khoảng đồ chơi duy nhất và YC1 đã chiếm M1. **Đầu ra:** Số yêu cầu độc lập sau A/B và bảng kết luận lặp/xung đột cho C, trả lời ba câu sau.

1. Sau lần nhận A và B, có bao nhiêu yêu cầu YC1 độc lập?
2. YC2 khác phòng với YC1. Dữ kiện nào vẫn làm nó xung đột trong bài?
3. Nêu một trường cần giữ để phân biệt yêu cầu lặp với yêu cầu khác đang xung đột.

### Bài 3. Phiên bản và quyền

**Đầu vào:** Phong bì cùng chuỗi có các nhãn duyệt hợp lệ 1,3,3,2; hai thẻ 3 giống nguyên vẹn, số lớn hơn là mới hơn. Vai trò X được xem hiện hành; Y không có quyền nội dung. K2 kế tiếp K1 là một tiểu ca khác, chưa có ánh xạ sang các số. **Đầu ra:** Bốn giá trị hiện hành và hai kết luận về quyền/ánh xạ.

1. Với tiểu ca số sửa đổi đã được duyệt, ghi bản hiện hành sau từng lần nhận trong chuỗi 1, 3, 3, 2.
2. Vai trò không có quyền xem có được đọc bản mang số sửa đổi cao nhất không?
3. Vì sao không được gọi thẻ số sửa đổi 3 là K2 nếu đề chưa cho quan hệ giữa hai cách ghi nhãn?

### Bài 4. Đối chiếu tổng điểm

**Đầu vào:** LK7 có dãy cho sẵn 900000 → 600000 → 150000, độ lệch lần lượt -300000 và -450000. Phiếu nhóm cuối ghi A150000/B350000/C100000. Quan sát B có 200000 rồi thêm 150000; quan sát C có 100000 riêng. LK2 có 100000 ở lượt cũ. **Đầu ra:** Bảng số học ghi tên từng chỉ số và lời giải thích phạm vi.

1. Kiểm chứng hai bước nối tiếp, ghi rõ điểm bắt đầu của bước thứ hai.
2. Tính tổng nhóm A/B/C và tổng quan sát; đối chiếu phần còn lại với nhóm A.
3. Nếu bỏ phiếu phân nhóm nhưng giữ ba mốc của dãy, có suy ra chính xác A/B/C không?
4. Giải thích vì sao `900000 - 300000 - 450000 + 100000` là sai nếu số cộng cuối lấy từ LK2; số 100000 của C có phải LK2 không?

### Bài 5. Rà soát một bộ đề thiếu dữ kiện

**Đầu vào:** Một bản sao chỉ còn NB03 cùng NHAN-A/LIENHE-A với NB01, nhưng mất cờ danh tính của NB03. YC1 dùng M1 tại LH7; YC2 ở LH7/PHONG-B nhưng mất cột tài nguyên. Người biên soạn vẫn muốn kết luận NB03 khác danh tính và YC2 xung đột M1. **Đầu ra:** Hai kết luận “chưa đủ dữ kiện”, dữ kiện tối thiểu cần khôi phục và hai tiêu chí nghiệm thu dạng Cho trước–Khi–Thì cho bản đã sửa. Không tìm kiếm hay bổ sung dữ kiện ngoài đề.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1**

1. Cờ do đề cung cấp xác nhận NB03 khác danh tính. Nhãn hiển thị và thẻ liên hệ chung không phủ định cờ ấy.
2. Chờ phê duyệt giả lập, không tự ghép nhóm. Cờ cùng danh tính và quyền phê duyệt là hai điều kiện riêng.
3. Không. LK7 vẫn có hồ sơ nguồn NB01 và K1; LK2 vẫn có hồ sơ nguồn NB02 và K0. Điểm 100000 của LK2 vẫn nằm ngoài phạm vi LK7. Việc xếp NB01/NB02 chung nhóm chỉ bổ sung khả năng đối chiếu theo nhóm, không đổi nguồn gốc các thẻ.
4. Không xóa GT0 và không suy ra quyền đọc K1. GT1 chỉ là phiên bản kế tiếp được cho của bằng chứng hư cấu; lịch sử bằng chứng và quyền xem bản ghi là hai chiều riêng.

**Bài 2**

1. Một yêu cầu độc lập YC1; hai lần nhận không tạo thành hai yêu cầu.
2. YC2 dùng cùng tài nguyên M1 trong cùng khoảng LH7 đã do YC1 chiếm theo quy ước. Nhãn PHONG-B không loại bỏ điều kiện này.
3. Mã yêu cầu đặt chỗ phải được giữ: hai lần cùng YC1 khác với YC1 và YC2. Việc kiểm tra xung đột còn cần lịch và tài nguyên.

**Bài 3**

1. Lần lượt là **1, 3, 3, 3**. Lần nhận nhãn 3 thứ hai không tạo một số sửa đổi mới; nhãn 2 đến muộn không thay bản 3 trong tiểu ca đã quy định.
2. Không. Độ mới và quyền truy cập là hai phép kiểm tra độc lập.
3. Hai tiểu ca chưa có bảng ánh xạ. Tự ghép nhãn sẽ thêm một dữ kiện không tồn tại và có thể làm sai chuỗi nguồn gốc.

**Bài 4**

1. `900000 - 300000 = 600000`, sau đó `600000 - 450000 = 150000`. Bước thứ hai bắt đầu từ 600000 vì đề đã quy định dãy nối tiếp, không phải hai ảnh độc lập.
2. Tổng nhóm là `150000 + 350000 + 100000 = 600000`. Quan sát B là `200000 + 150000 = 350000`; thêm C100000 được 450000. Phần còn lại `600000 - 450000 = 150000` khớp A. Tổng nhóm vẫn 600000, không đổi thành 150000 chỉ vì quan sát đã bao phủ các phần khác.
3. Không. Một tổng có nhiều cách phân nhóm; phải có phiếu A/B/C được cho mới xác định được từng nhóm. Phép trừ đúng không tự tạo dữ kiện phân nhóm.
4. Hai phép trừ đầu đúng dãy, nhưng cộng 100000 của LK2 làm trộn lượt. C100000 thuộc LK7 và đã có trong tổng nhóm/quan sát tương ứng, không phải điểm LK2 và không được cộng thêm lần nữa.

**Bài 5**

- Không đủ căn cứ kết luận NB03 cùng hay khác danh tính chỉ từ NHAN-A và LIENHE-A. Phải khôi phục cờ khác danh tính đã được đề xác nhận.
- Không đủ căn cứ kết luận YC2 xung đột M1 khi chưa biết tài nguyên của YC2. Phải khôi phục dữ kiện YC2 dùng M1 tại LH7. Khác phòng một mình không trả lời được câu hỏi.
- Tiêu chí 1: **Cho trước** cờ đã khôi phục ghi NB03 khác danh tính, **khi** đối chiếu nhóm, **thì** NB03 ở riêng dù giống nhãn và liên hệ NB01. Cờ là dữ kiện quyết định, không phải độ giống chuỗi.
- Tiêu chí 2: **Cho trước** YC1 và YC2 cùng M1/LH7, YC1 đã chiếm M1, **khi** xét YC2, **thì** ghi xung đột dù khác phòng. Cặp tài nguyên–khoảng chung mới xác lập được điều kiện tranh chấp.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao đổi tên trong một bảng lấy từ hồ sơ thật không đáp ứng yêu cầu của bài này?
2. LH7 và LK7 có cùng chữ số 7. Điều đó có đủ để kết luận hai thẻ liên kết không? Vì sao?
3. Một bộ đề mà mọi nhãn liên hệ đều khác nhau sẽ bỏ sót loại lỗi thiết kế nào?
4. Vì sao phải ghi cả phiên bản bộ đề trên phiếu đáp án thay vì chỉ tên `luot-kham`?
5. “Bản đến sau”, “bản số lớn hơn” và “bản được phép xem” có luôn là cùng một thẻ không?
6. Khi hai nhóm cùng tính ra 150000 nhưng một nhóm ghi “tổng nhóm”, nhóm kia ghi “phần còn lại”, có thể chấm cả hai đúng chỉ dựa vào số không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không đáp ứng vì nguồn vẫn là dữ liệu thật, có thể còn quan hệ nhận diện qua các trường khác. Bài yêu cầu tạo mới từ quy tắc, không che tên hoặc biến đổi một hồ sơ thật.
2. Không. Chữ số giống nhau là quy ước đặt nhãn; cần một liên kết được đề cung cấp mới kết luận được lịch thuộc lượt nào. Lịch hẹn và lượt là hai loại đối tượng riêng.
3. Bỏ sót lỗi gộp nhầm hai danh tính chỉ vì cùng liên hệ, vì đề không có cặp giống liên hệ để kiểm tra. Một bộ cân bằng cần cả cặp khác liên hệ nhưng được xác nhận cùng danh tính và cặp giống liên hệ nhưng khác danh tính để phát hiện hai hướng suy luận sai.
4. Vì thay cờ, quan hệ hoặc quy tắc nối tiếp có thể làm đổi đáp án dù tên bộ đề không đổi. Mã phiên bản giúp phát hiện đề và đáp án không cùng bản, thay vì chấm sai người học.
5. Không. Thẻ số 2 có thể đến sau số 3; số lớn hơn chỉ xác định độ mới theo quy ước của tiểu ca, còn được phép xem còn phụ thuộc dấu duyệt và quyền. Ba chiều phải được kiểm tra riêng.
6. Không. Trong ca chính, tổng nhóm là 600000, còn 150000 là phần còn lại sau quan sát. Số học trùng nhau không sửa được lỗi gắn sai loại chỉ số hoặc sai phạm vi.

</details>

## Checklist trước khi xuất bản

- [ ] Tất cả thẻ được tạo mới, không xuất phát từ người thật hoặc hồ sơ thật.
- [ ] Không có tên, số định danh, thông tin liên hệ có thật hoặc chuỗi giả có hình thức giống định danh thật.
- [ ] Mỗi mã được giải thích theo đúng loại đối tượng; YC1/YC2 không lẫn với DV1/DV2.
- [ ] NB01/NB02 khác LIENHE-A/B nhưng có cờ cùng danh tính; NB03 giống nhãn/liên hệ NB01 nhưng có cờ khác danh tính.
- [ ] Ghép nhóm cần phiếu duyệt giả lập độc lập; quan hệ nguồn LK7/K1 và LK2/K0 không bị xóa.
- [ ] Yêu cầu lặp và xung đột tài nguyên là hai phép kiểm tra riêng.
- [ ] Bản sửa, bản lịch sử, cờ duyệt và quyền xem được thể hiện riêng.
- [ ] Các tiểu ca phiên bản độc lập không bị tự ghép nhãn với nhau.
- [ ] Mọi số đều có đơn vị điểm mô phỏng không quy đổi và phạm vi tính rõ ràng.
- [ ] Dãy chính nối tiếp 900000 → 600000 → 150000; phân biệt tổng nhóm 600000, quan sát 450000 và phần còn lại 150000.
- [ ] B quan sát 200000 rồi thêm 150000, C riêng 100000; không cộng C hai lần hay đưa 100000 của LK2 vào LK7.
- [ ] GT0 → GT1 chỉ là bằng chứng định danh hư cấu cùng chủ thể được giảng viên cho; lịch sử GT0 còn và không tự tạo quyền xem.
- [ ] Bài tập và phiếu đối chiếu tách biệt; thiếu dữ kiện được nhận diện thay vì tự điền.
- [ ] Không có kết nối hệ thống thật, thao tác vận hành thật hoặc hướng dẫn chuyên môn.

Một bộ dữ liệu đạt mục tiêu khi người học có thể giải thích **mỗi kết luận dựa vào thẻ nào, thuộc phạm vi nào và chưa được phép suy ra điều gì**. Sự rõ ràng đó quan trọng hơn số lượng thẻ hoặc mức độ giống đời thật.

## Tài liệu tham khảo

1. [NIST SP 800-188 — De-Identifying Government Datasets: Techniques and Governance](https://csrc.nist.gov/pubs/sp/800/188/final). Tra cứu sự khác biệt giữa che định danh, rủi ro tái nhận diện và các lựa chọn dữ liệu tổng hợp; bài này chỉ dùng thẻ tạo mới, không áp dụng kỹ thuật lên dữ liệu thật.
2. [HL7 FHIR R4 — Patient, Scope and Usage](https://hl7.org/fhir/R4/patient.html). Tra cứu ranh giới thông tin hành chính của hồ sơ người bệnh, làm nền cho việc tách thẻ hồ sơ khỏi những đối tượng liên quan.
3. [HL7 FHIR R4 — Encounter, Boundaries and Relationships](https://hl7.org/fhir/R4/encounter.html). Tra cứu phân biệt lịch hẹn với lượt, tránh gộp chúng chỉ vì cùng nhãn hoặc cùng chủ thể.
4. [HL7 FHIR R4 — TestScript, Scope and Usage](https://hl7.org/fhir/R4/testscript.html). Tra cứu cách phân biệt dữ liệu đầu vào kiểm thử và các phép kiểm tra kỳ vọng; bài chỉ mượn ý tưởng tách lớp, không triển khai TestScript hay chạy kiểm thử hệ thống.

Các nguồn dùng để đối chiếu khái niệm, không quy định các mã, điểm hoặc đáp án của bộ giấy. Nhãn, cờ, quyền và phép tính trong bài là quy ước sư phạm được nêu công khai, không phải chuẩn vận hành hay hướng dẫn pháp lý.
