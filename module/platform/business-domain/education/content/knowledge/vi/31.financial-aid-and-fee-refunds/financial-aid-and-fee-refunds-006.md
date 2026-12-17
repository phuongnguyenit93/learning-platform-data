# Đối trừ miễn giảm sau khi đã phát sinh thông báo thu

> **Trọng tâm bài học:** Xác định đúng nghĩa vụ được miễn giảm sau thông báo thu và tính lại phân bổ tiền đã nộp theo từng dòng phí. **Nguyên tắc cốt lõi:** Quyền lợi phải gắn với cơ sở, phiên bản chính sách và lần đăng ký hoặc lần thi cụ thể; giảm nghĩa vụ không tự tạo một khoản thu mới hay quyền hoàn tiền ngay.

## Mục tiêu học tập

- Phân biệt điều chỉnh nghĩa vụ, phân bổ lại tiền và hoàn tiền sau khi đã phát hành thông báo thu.
- Khoanh tập dòng phí đủ điều kiện theo cơ sở, kỳ, chương trình áp dụng cho khóa và phiên bản chính sách miễn giảm.
- Tính số giảm, nghĩa vụ ròng, tiền giải phóng, số còn nợ và tiền chưa phân bổ mà không sử dụng một khoản tiền hai lần.
- Thiết kế kết quả đối trừ có căn cứ, chống áp dụng trùng và phát hiện dữ liệu thay đổi trước khi ghi nhận.
- Kiểm chứng các nhánh đã trả đủ, tiền tài trợ bị giới hạn và hủy đăng ký sau miễn giảm bằng tiêu chí nghiệm thu cụ thể.

## 1. Bài toán nghiệp vụ

Một cơ sở đào tạo đã phát hành thông báo thu học phí, người học có thể đã nộp một phần hoặc toàn bộ tiền. Sau đó, quyết định miễn giảm mới được phê duyệt, được bổ sung hồ sơ hoặc được xác nhận có hiệu lực cho kỳ đang thu. Hệ thống phải ghi nhận quyền lợi mới mà vẫn giữ được lịch sử: ban đầu đã thu khoản gì, theo quy định nào, người học đã trả bao nhiêu và vì sao số còn phải trả thay đổi.

Trong bài này, **đối trừ miễn giảm** là áp dụng một quyền lợi miễn giảm hợp lệ để giảm nghĩa vụ phí đã phát sinh, sau đó xác định lại việc phân bổ tiền đã thu. Đây không mặc nhiên là hoàn tiền, xóa thông báo cũ hay ghi nhận thêm một khoản tiền người học đã nộp.

Phạm vi là nghiệp vụ quản lý đào tạo từ tuyển sinh đến tốt nghiệp, tại điểm giao giữa đăng ký học, chính sách hỗ trợ và công nợ người học. Các mã cơ sở, chính sách và số tiền trong bài đều là dữ liệu giả định để học nghiệp vụ, không phải quy định áp dụng chung cho mọi trường.

## 2. Tách đúng các sự kiện trước khi tính tiền

| Sự kiện | Ý nghĩa | Không đồng nghĩa với |
|---|---|---|
| Phát sinh nghĩa vụ phí | Người học phải trả cho một hoạt động hoặc dịch vụ đủ điều kiện tính phí | Đã phát hành thông báo hoặc đã thu tiền |
| Phát hành thông báo thu | Cơ sở thông báo các khoản phải trả tại một thời điểm | Một sổ công nợ được phép sửa mất dấu |
| Phê duyệt miễn giảm | Có quyết định chấp thuận quyền lợi | Quyền lợi đã được áp dụng vào đúng khoản phí |
| Ghi nhận điều chỉnh giảm | Miễn giảm đã làm giảm nghĩa vụ phí xác định | Có dòng tiền mới vào tài khoản cơ sở |
| Phân bổ lại tiền thu | Tiền đã thu được gắn lại với nghĩa vụ còn hiệu lực | Thu thêm hoặc hoàn tiền |
| Hoàn tiền | Tiền được trả ra sau một quy trình đủ điều kiện | Cứ có điều chỉnh giảm là phải hoàn ngay |

Ví dụ: một quyết định giảm học phí 1.000.000 đồng có thể chỉ làm nợ còn lại giảm từ 1.300.000 xuống 300.000 đồng. Không có khoản nào cần chuyển ra cho người học trong trường hợp đó.

Ngược lại, nếu người học đã thanh toán đủ, cùng một quyết định có thể tạo ra 1.000.000 đồng chưa phân bổ. Khoản này còn phải được phân loại là được giữ chuyển kỳ, được bù khoản khác hay được hoàn. Không được tự chọn phương án chỉ vì số dư tổng đang có lợi cho người học.

## 3. Xác định đúng đơn vị được miễn giảm

### 3.1. Không dùng một mã “môn học” cho mọi nghĩa vụ

Cần phân biệt các đối tượng đào tạo sau:

- **Học phần**: đơn vị trong chương trình, ví dụ Toán cơ sở, có số tín chỉ và thuộc chương trình nhất định.
- **Lớp học phần**: một đợt tổ chức giảng dạy của học phần, gắn với kỳ, cơ sở, lịch học và nhóm người học.
- **Kỳ đào tạo**: khoảng thời gian quản lý đăng ký và kết quả. Kỳ là ngữ cảnh, không tự nó xác định duy nhất một khoản phí.
- **Lần đăng ký học**: một lần người học đăng ký học phần/lớp học phần. Học lại có thể tạo lần đăng ký khác, kể cả khi mã học phần không đổi.
- **Lần thi**: một lần dự thi hoặc đánh giá. Phí thi lại có thể thuộc một lần thi riêng, không phải học phí của lần đăng ký học.

Nếu chính sách chỉ giảm học phí cho lần học đầu, không được tra cứu mỗi cặp người học–học phần rồi giảm cả khoản học lại hoặc phí thi lại. Nếu học phần chuyển sang lớp khác nhưng vẫn giữ nguyên lần đăng ký và không phát sinh nghĩa vụ mới, cũng không được cấp miễn giảm lần thứ hai chỉ vì mã lớp thay đổi.

### 3.2. Ngữ cảnh tối thiểu của một dòng phí

Một dòng nghĩa vụ cần đủ thông tin để truy ngược về căn cứ đào tạo:

| Nhóm dữ liệu | Ví dụ nội dung cần giữ |
|---|---|
| Chủ thể | Người học, hồ sơ đào tạo/chương trình |
| Đơn vị áp dụng | Cơ sở quản lý nghĩa vụ, đơn vị thu nếu khác |
| Ngữ cảnh thời gian | Kỳ đào tạo, ngày phát sinh, thời điểm chốt dữ liệu |
| Nguồn nghĩa vụ | Lần đăng ký học hoặc lần thi cụ thể; loại dịch vụ nếu không thuộc hai nhóm này |
| Căn cứ giá | Số tín chỉ tính phí, đơn giá, phiên bản biểu phí |
| Dấu vết thông báo | Mã dòng phí gốc, các thông báo đã thể hiện dòng đó |
| Quyền lợi | Quyết định miễn giảm, phiên bản chính sách, phần quyền lợi đã áp dụng và đã đảo |

Không dùng mã thông báo thu làm căn cứ duy nhất để chống áp dụng trùng. Cùng một nghĩa vụ có thể xuất hiện trong thông báo ban đầu, thông báo nhắc nợ và bản tổng hợp sau điều chỉnh.

### 3.3. Đối chiếu chương trình áp dụng cho khóa, không thay quy trình học vụ

Khi quyền lợi phụ thuộc lần học đầu hoặc tín chỉ thuộc chương trình, cần lưu chương trình/phiên bản áp dụng cho khóa của người học và kết luận đủ điều kiện tại mốc chốt. Không lấy chương trình mới nhất của trường để thay căn cứ cho khóa cũ. Kết quả công nhận tín chỉ hoặc phúc khảo chỉ làm thay đổi nghĩa vụ khi có sự kiện học vụ hợp lệ và chính sách phí quy định tác động đó; bản thân yêu cầu đang chờ xét chưa đủ để giảm nợ.

Người đang ở danh sách chờ chưa đương nhiên có lần đăng ký đã xác nhận và nghĩa vụ học phí. Miễn giảm cũng không thay kiểm tra tiên quyết, trùng lịch hay quyền nhận suất cuối: đó là điều kiện của đăng ký theo chương trình áp dụng cho khóa. Sau khi đăng ký được xác nhận hoặc bị hủy hợp lệ, quy trình phí mới đối chiếu đúng sự kiện và chính sách, tránh giảm tiền cho một suất chưa từng được cấp.

## 4. Chốt chính sách theo cơ sở và phiên bản

### 4.1. Hai mốc thời gian khác nhau

Một quyết định được duyệt ngày 20 không có nghĩa là chỉ giảm các khoản phát sinh từ ngày 20. Chính sách có thể cho phép áp dụng hồi tố cho các đăng ký đủ điều kiện đã chốt từ đầu kỳ. Ngược lại, quyết định mới cũng không tự động hồi tố nếu chính sách chỉ áp dụng từ thời điểm được duyệt.

Cần giữ riêng:

1. Thời gian chính sách/quyền lợi có hiệu lực nghiệp vụ.
2. Thời gian tiếp nhận hồ sơ, phê duyệt và thực sự ghi sổ điều chỉnh.

Mọi quyền hồi tố trong ví dụ phải là điều kiện đã được cơ sở quy định, không phải suy luận từ ngày duyệt.

### 4.2. Hồ sơ áp dụng phải trả lời được các câu hỏi

- Chính sách thuộc cơ sở nào? Người học chuyển cơ sở thì nghĩa vụ cũ và mới áp dụng theo cơ sở nào?
- Phiên bản nào chi phối khoản phí: phiên bản tại ngày đăng ký, ngày chốt danh sách hay mốc khác được chỉ rõ?
- Đối tượng hưởng được xác nhận tại thời điểm nào?
- Chỉ giảm học phí hay cả phí thi, phí tuyển sinh, học liệu và dịch vụ?
- Áp dụng cho lần học đầu, học lại hay các lần thi nào?
- Tính theo phần trăm, số tiền cố định, mức trần theo kỳ hay hạn mức toàn chương trình?
- Các quyền lợi có được cộng dồn không? Nếu có, áp dụng theo thứ tự nào và trên cơ sở tính nào?
- Có được bù sang kỳ khác, cơ sở khác hoặc khoản phí khác không? Phần dư thuộc về ai?
- Ai có quyền duyệt ngoại lệ, hồi tố, điều chỉnh sau khóa sổ hoặc thu hồi quyền lợi?

Lưu tham chiếu phiên bản cùng ảnh chụp các tham số đã dùng để tính. Nếu chính sách được sửa sau này, một giao dịch cũ vẫn phải giải thích được theo căn cứ lúc nó được ghi nhận. Không thay tham chiếu của giao dịch cũ sang phiên bản mới để làm cho lịch sử “trông đồng nhất”.

### 4.3. Những trường hợp chưa đủ căn cứ đối trừ

| Tình huống | Xử lý nghiệp vụ |
|---|---|
| Hồ sơ mới nộp, chưa có quyết định | Chưa giảm nợ; thể hiện đang chờ xét nếu cần |
| Quyết định có nhưng chưa xác định phiên bản/cơ sở | Giữ chờ xử lý, không dùng chính sách mặc định |
| Không xác định được dòng phí nguồn | Chưa áp dụng; không trừ một khoản tổng không có đích |
| Quyền lợi chỉ áp dụng cho kỳ sau | Không đối trừ nghĩa vụ kỳ hiện tại |
| Có nhiều chính sách, chưa rõ thứ tự kết hợp | Chưa ghi sổ phần đang tranh chấp |
| Khoản phí đã bị hủy hợp lệ | Không tiếp tục giảm trên nghĩa vụ không còn tồn tại |

Nếu cơ sở cho phép gia hạn thanh toán trong lúc xét duyệt, gia hạn là một quyết định riêng. Nó không làm khoản nợ biến mất và không được trình bày như miễn giảm đã được duyệt.

## 5. Mô hình khoản phải thu và tiền đã nộp

### 5.1. Không ghi đè số tiền trên thông báo gốc

Thông báo thu đã phát hành là bằng chứng về thông tin đã thông báo tại thời điểm đó. Một cách quản lý phù hợp là giữ nguyên bản đã phát hành và ghi thêm điều chỉnh có tham chiếu đến từng dòng nghĩa vụ. Người học có thể xem:

- Số phải thu ban đầu.
- Các khoản giảm hoặc tăng hợp lệ sau đó.
- Tiền đã nộp và cách tiền đó được phân bổ.
- Số còn phải nộp hiện tại.
- Tiền chưa phân bổ và trạng thái xử lý khoản dư, nếu có.

Một cơ sở có thể dùng chứng từ điều chỉnh hoặc bản thông báo thay thế theo quy trình của mình. Dù chọn hình thức nào, phải giữ quan hệ thay thế/điều chỉnh, không đếm nghĩa vụ gốc hai lần và không mất bản đã gửi. Việc xử lý hóa đơn/chứng từ theo quy định thực tế là quy trình liên quan, không được suy ra rằng sửa thông báo thu đã hoàn tất mọi nghĩa vụ chứng từ.

### 5.2. Công thức ở mức dòng nghĩa vụ

Trong một phạm vi đã chốt, đặt:

- `Gᵢ`: nghĩa vụ gốc còn hiệu lực của dòng i sau các điều chỉnh nguồn hợp lệ, chưa trừ miễn giảm đang xét.
- `Wᵢ`: tổng miễn giảm còn hiệu lực đã áp dụng vào dòng i, có xét chính sách kết hợp.
- `Aᵢ`: tiền thu đang được phân bổ hợp lệ cho dòng i.
- `Dᵢ = Gᵢ − Wᵢ − Aᵢ`: số còn phải nộp trên dòng i.

Sau khi hoàn tất điều chỉnh và phân bổ lại, các điều kiện cần giữ là:

```text
0 ≤ Wᵢ ≤ Gᵢ
0 ≤ Aᵢ ≤ Gᵢ − Wᵢ
Dᵢ ≥ 0
```

Phần tiền được giải phóng vì nghĩa vụ giảm trở về số tiền chưa phân bổ, không tồn tại như một “dòng nợ âm” bị bỏ quên trên học phần cũ.

Trong phạm vi tiền có thể dùng chung:

```text
Nghĩa vụ ròng = tổng Gᵢ − tổng Wᵢ
Tiền thu giữ lại = tổng Aᵢ + tiền chưa phân bổ
Nợ còn phải nộp = tổng Dᵢ
```

“Tiền thu giữ lại” ở đây là tiền đã ghi nhận hợp lệ sau các giao dịch hoàn/đảo liên quan, không phải tổng mọi lần từng chuyển tiền vào. Một khoản thanh toán được phân bổ lại không làm tăng tổng tiền thu.

Không gộp mọi khoản dư của người học thành một số tự do sử dụng. Tiền tài trợ bị giới hạn học phí, khoản thu hộ hoặc tiền tại cơ sở khác có thể không được bù sang phí thi. Khi đó, nợ còn phải nộp và tiền chưa phân bổ có thể đồng thời tồn tại. Chỉ được bù trong phạm vi tương thích mà chính sách cho phép.

### 5.3. Cách tính miễn giảm phải tách khỏi cách dùng tiền

Miễn giảm 25% tính trên học phí không có nghĩa là giảm 25% số đang còn nợ. Người đã trả sớm và người chưa trả phải nhận cùng quyền lợi nếu có cùng điều kiện hưởng.

Ví dụ, học phí gốc 4.000.000 đồng và quyền lợi 25% tạo mức giảm 1.000.000 đồng, dù người học đã trả 0, 3.000.000 hay 4.000.000 đồng. Lịch sử thanh toán chỉ thay đổi phần còn nợ/phần tiền dư, không thay đổi cơ sở tính quyền lợi.

Với nhiều chính sách, cần quy định rõ “25% trên học phí gốc” khác “25% trên phần còn lại sau khoản giảm cố định”. Không thể chọn công thức thuận tiện cho hệ thống rồi coi đó là ý định của cơ sở. Hạn mức đã sử dụng cũng phải bao gồm các lần áp dụng hợp lệ trước đó trong đúng kỳ/chương trình mà chính sách xác định.

## 6. Luồng đối trừ sau thông báo thu

```mermaid
flowchart TD
    A["Tiếp nhận quyết định miễn giảm"] --> B{"Đủ cơ sở, phiên bản và hiệu lực?"}
    B -->|Không| C["Giữ chờ xác minh, chưa giảm nợ"]
    B -->|Có| D["Chốt dòng phí và hạn mức đủ điều kiện"]
    D --> E["Tính giảm và dự kiến phân bổ lại"]
    E --> F["Phê duyệt phương án đúng thẩm quyền"]
    F --> G{"Dữ liệu nguồn còn khớp?"}
    G -->|Không| D
    G -->|Có| H["Ghi điều chỉnh và phân bổ có chống trùng"]
    H --> I{"Đối soát đầy đủ?"}
    I -->|Không| J["Giữ trạng thái chờ xử lý sai lệch"]
    J --> I
    I -->|Có| K["Cập nhật công nợ và thông tin người học"]
```

Nhánh dữ liệu thay đổi phải tính lại trước khi ghi nhận. Nhánh sai lệch sau ghi nhận dùng hồ sơ phục hồi/đối soát có dấu vết, không chạy lại toàn bộ quyền lợi như một yêu cầu mới.

### Bước 1: Tiếp nhận và xác nhận quyết định

Đối chiếu quyết định, người hưởng, cơ sở, kỳ, thời hạn và phiên bản chính sách. Kiểm tra quyền lợi còn hiệu lực, chưa bị thu hồi và chưa dùng hết hạn mức.

Một quyết định có thể được áp dụng nhiều đợt cho các nghĩa vụ khác nhau. Vì vậy, không chỉ có cờ “đã áp dụng” ở cấp quyết định; cần theo dõi phần đã dùng, còn lại và từng dòng áp dụng.

### Bước 2: Chốt tập nghĩa vụ đủ điều kiện

Tìm các dòng theo người học, cơ sở và căn cứ đào tạo. Xác định từng lần đăng ký học/lần thi được hưởng, loại trừ dòng ngoài phạm vi hoặc đã hủy.

Nếu một thông báo chứa cả học phí và phí thi lại, việc miễn học phí không cho phép giảm toàn bộ thông báo. Nếu quyết định có hạn mức cho một kỳ, không được mở rộng sang mọi công nợ của người học.

### Bước 3: Tính phương án trước khi ghi sổ

Tạo bảng dự kiến thể hiện:

- Căn cứ giá và số tiền đủ điều kiện.
- Miễn giảm đã áp dụng trước đó, thứ tự kết hợp và hạn mức còn lại.
- Số giảm mới của từng dòng và cách làm tròn.
- Nghĩa vụ ròng sau điều chỉnh.
- Tiền cần giải phóng khỏi dòng đã thu thừa.
- Đích phân bổ lại được phép và tiền dư dự kiến.
- Ảnh hưởng đến hạn thanh toán, trạng thái công nợ và chặn dịch vụ nếu có.

Quy tắc làm tròn phải xác định áp dụng theo dòng hay toàn quyết định. Nếu phân bổ một số tiền cố định cho nhiều dòng tạo sai lệch làm tròn, phải có quy tắc gán phần chênh để tổng chi tiết khớp tổng được duyệt.

### Bước 4: Phê duyệt phương án trong đúng thẩm quyền

Việc duyệt hồ sơ quyền lợi và duyệt thực hiện điều chỉnh công nợ có thể thuộc các vai trò khác nhau. Hồ sơ sau khóa sổ, điều chỉnh hồi tố hoặc xử lý ngoại lệ phải đi đúng luồng đã quy định.

Không lấy quyền sửa thông báo làm quyền sửa quyết định miễn giảm. Cũng không lấy việc người học đồng ý với số tiền làm thay thẩm quyền phê duyệt của cơ sở.

### Bước 5: Ghi nhận điều chỉnh và phân bổ lại

Ghi khoản giảm với quyết định, dòng phí nguồn và phiên bản chính sách. Với dòng đã thu vượt nghĩa vụ mới, giải phóng phần phân bổ vượt rồi phân bổ lại theo thứ tự cho phép.

Về mặt nghiệp vụ, kết quả phải nhất quán: không có miễn giảm đã ghi sổ nhưng phần tiền giải phóng bị mất, và không có tiền vừa được trả về số dư vừa vẫn được tính đã thanh toán cho dòng cũ. Nếu xử lý qua nhiều hệ thống, cần trạng thái trung gian có thể đối soát và cơ chế phục hồi, không thông báo hoàn tất khi một phần quan trọng còn thất bại.

Ngay trước khi ghi nhận, kiểm tra lại số dư và phiên bản hồ sơ đã dùng để dự tính. Trong lúc chờ duyệt, có thể đã phát sinh thêm thanh toán, hủy đăng ký hoặc một quyết định khác. Khi dữ liệu thay đổi, tính lại phương án thay vì ghi tiếp một kết quả cũ.

### Bước 6: Phát hành thông tin sau điều chỉnh

Thông tin gửi người học cần phân biệt rõ “được giảm bao nhiêu”, “còn phải nộp bao nhiêu” và “có tiền dư đang chờ xử lý hay không”. Dẫn về quyết định, các dòng phí được giảm và thông báo đã phát hành.

Trạng thái thông báo lịch sử và trạng thái nghĩa vụ hiện tại phải đọc được cùng nhau. Không tiếp tục nhắc nợ theo số cũ chỉ vì thông báo gốc vẫn giữ nguyên nội dung; cũng không xóa dấu việc từng phát hành thông báo đó.

## 7. Sản phẩm mẫu: đối trừ đầu-cuối sau khi đã trả một phần

### 7.1. Dữ kiện

Cơ sở giả định **EDU-BAC**, kỳ **HK1-2027**, đã phát hành thông báo **TB-001**. Người học **SV-024** có các nghĩa vụ sau. Số tiền tính bằng đồng, không có khoản điều chỉnh nào khác:

Hồ sơ SV-024 thuộc khóa **K2026**, chương trình áp dụng **CT-K2026.1**. Bộ phận đào tạo đã xác nhận DK-101 và DK-102 là các lần học đầu thuộc chương trình này tại mốc chốt; thông tin đó là căn cứ xét quyền lợi, không phải kết quả suy từ mã học phần.

| Dòng phí | Căn cứ đào tạo | Số tiền gốc |
|---|---|---:|
| PHI-01 | Học phần HP-101, lớp LHP-101-A, lần đăng ký DK-101, 3 tín chỉ × 800.000 | 2.400.000 |
| PHI-02 | Học phần HP-102, lớp LHP-102-B, lần đăng ký DK-102, 2 tín chỉ × 800.000 | 1.600.000 |
| PHI-03 | Lần thi THI-201, lần thi thứ hai thuộc DK-103; phí thi lại | 300.000 |
| **Tổng** | | **4.300.000** |

Người học đã nộp **3.000.000 đồng** từ nguồn tiền cá nhân, được phép dùng cho cả ba loại nghĩa vụ trong ví dụ. Tiền đã phân bổ:

- PHI-01: 2.400.000 đồng.
- PHI-02: 600.000 đồng.
- PHI-03: 0 đồng.

Sau đó, quyết định **QD-MG-024** được phê duyệt theo **MG-BAC-2027.1**. Trong tình huống giả định này, chính sách quy định:

- Áp dụng tại EDU-BAC cho HK1-2027, cho các lần đăng ký đủ điều kiện tại mốc chốt đầu kỳ.
- Cho phép áp dụng sau khi đã phát hành thông báo thu và hồi tố về tập đăng ký đủ điều kiện đó.
- Giảm 25% học phí gốc; DK-101 và DK-102 đủ điều kiện.
- Không giảm phí thi lại; không có quyền lợi miễn giảm trước đó hay giới hạn bổ sung.
- Tiền cá nhân được giải phóng có thể bù cho nghĩa vụ còn nợ trong cùng cơ sở và kỳ. Theo thứ tự giả định: học phí trước, phí thi sau.
- Một khoản dư chỉ được xử lý hoàn sau khi xác nhận không còn khoản được phép bù và hoàn tất quy trình hoàn riêng.

### 7.2. Tính miễn giảm

| Dòng | Cơ sở được giảm | Tỷ lệ | Giảm mới | Nghĩa vụ sau giảm |
|---|---:|---:|---:|---:|
| PHI-01 | 2.400.000 | 25% | 600.000 | 1.800.000 |
| PHI-02 | 1.600.000 | 25% | 400.000 | 1.200.000 |
| PHI-03 | 0 | Không thuộc diện | 0 | 300.000 |
| **Tổng** | **4.000.000** | | **1.000.000** | **3.300.000** |

Khoản giảm không phải 25% × 1.300.000 đồng còn nợ trước đó. Cũng không phải 25% × 4.300.000 đồng của toàn thông báo vì phí thi lại không thuộc phạm vi.

### 7.3. Phân bổ lại tiền đã thu

PHI-01 trước đây được phân bổ 2.400.000 đồng, nay chỉ còn nghĩa vụ 1.800.000 đồng. Giải phóng **600.000 đồng** rồi dùng khoản đó bổ sung cho PHI-02 theo thứ tự được phép.

| Dòng | Nghĩa vụ sau giảm | Phân bổ sau điều chỉnh | Còn phải nộp |
|---|---:|---:|---:|
| PHI-01 | 1.800.000 | 1.800.000 | 0 |
| PHI-02 | 1.200.000 | 1.200.000 | 0 |
| PHI-03 | 300.000 | 0 | 300.000 |
| **Tổng** | **3.300.000** | **3.000.000** | **300.000** |

Kết quả:

- Tổng tiền đã thu vẫn là 3.000.000 đồng.
- Số phải nộp giảm từ 1.300.000 xuống 300.000 đồng.
- Không còn tiền chưa phân bổ và không phát sinh hoàn tiền.
- 600.000 đồng được giải phóng ở PHI-01 không phải số tiền phải hoàn, vì đã được bù hợp lệ sang PHI-02.

Thông báo TB-001 vẫn chứng minh đã từng thông báo 4.300.000 đồng. Thông tin sau điều chỉnh phải thể hiện thêm giảm 1.000.000 đồng theo QD-MG-024 và số phải nộp hiện tại là 300.000 đồng.

### 7.4. Nhánh độc lập: nếu đã thanh toán đủ từ đầu

Đây là một nhánh thay thế, không cộng dồn với dữ kiện thanh toán 3.000.000 đồng ở trên. Giữ nguyên nghĩa vụ và quyết định, nhưng giả sử người học đã nộp đủ **4.300.000 đồng**, phân bổ hết cho ba dòng.

Sau miễn giảm, nghĩa vụ còn 3.300.000 đồng. Khi thu hồi phần phân bổ vượt ở hai dòng học phí:

```text
Tiền giữ lại:            4.300.000
Phân bổ cho nghĩa vụ:    3.300.000
Tiền chưa phân bổ:       1.000.000
Nợ còn phải nộp:                 0
```

Cơ sở cần xác định phương án cho 1.000.000 đồng theo chính sách và lựa chọn hợp lệ: giữ chuyển kỳ, bù khoản khác được phép hoặc hoàn. Nếu đã có hồ sơ hoàn được phê duyệt nhưng chưa chuyển tiền, số tiền phải được giữ chỗ để không bị đồng thời dùng cho đăng ký mới.

Nếu quy trình hoàn đã thực hiện thành công 1.000.000 đồng, tiền thu giữ lại còn 3.300.000 đồng, phân bổ vẫn là 3.300.000 đồng và tiền chưa phân bổ còn 0. Hoàn thất bại không được ghi là đã trả tiền cho người học.

### 7.5. Phiếu kết quả và tiêu chí nghiệm thu của nhánh thanh toán một phần

Sau khi đối chiếu dữ liệu chưa thay đổi và người có thẩm quyền duyệt phương án, lập phiếu áp dụng **AD-MG-024-01**. Đây là sản phẩm nghiệp vụ mẫu hoàn chỉnh, dùng cùng các bảng tính ở mục 7.2 và 7.3:

| Thành phần phiếu | Giá trị sau ghi nhận |
|---|---|
| Người hưởng và phạm vi | SV-024; EDU-BAC; HK1-2027; K2026; CT-K2026.1 |
| Căn cứ | QD-MG-024; MG-BAC-2027.1; thông báo nguồn TB-001 |
| Chi tiết điều chỉnh | Giảm PHI-01/DK-101: 600.000; giảm PHI-02/DK-102: 400.000; không giảm PHI-03/THI-201 |
| Phân bổ lại | Giải phóng 600.000 từ PHI-01, phân bổ đúng 600.000 sang PHI-02; giữ nguyên tổng tiền thu 3.000.000 |
| Tổng kiểm soát | Gốc 4.300.000; giảm 1.000.000; nghĩa vụ ròng 3.300.000; phân bổ 3.000.000; nợ 300.000; chưa phân bổ 0 |
| Trạng thái | Lần áp dụng đã ghi nhận; đối soát khớp; không tạo hồ sơ hoàn |
| Dấu vết bắt buộc | Tham chiếu người yêu cầu, người duyệt, thời điểm thực tế, dữ liệu trước–sau và phiên bản nguồn được chốt; không dùng tên hay thời điểm giả làm nhật ký thật |
| Thông tin cho người học | TB-001 đã thông báo 4.300.000; được giảm 1.000.000 theo QD-MG-024; hiện còn phải nộp 300.000 phí thi lại |

Các tiêu chí nghiệm thu cho cùng phiếu:

| Mã | Given: điều kiện | When: hành động | Then: kết quả phải quan sát được |
|---|---|---|---|
| AC-01 | Đúng dữ kiện mục 7.1, chưa có lần áp dụng | Ghi nhận phiếu đã duyệt | Chỉ hai dòng học phí giảm tổng 1.000.000; phí thi lại không đổi |
| AC-02 | PHI-01 đã được phân bổ 2.400.000 | Phân bổ lại sau giảm | PHI-01 giữ 1.800.000, PHI-02 nhận thêm 600.000; tổng phân bổ vẫn 3.000.000 |
| AC-03 | Phiếu đã ghi nhận nhưng phản hồi kết nối bị mất | Gửi lại cùng yêu cầu | Trả phiếu đã có, không thêm lần giảm và không giải phóng thêm tiền |
| AC-04 | Có thanh toán hoặc hủy đăng ký hợp lệ sau bản tính, trước ghi nhận | Kiểm tra lại dữ liệu nguồn | Chưa ghi phương án cũ; tính lại và xin duyệt lại nếu vượt phạm vi phương án được duyệt |
| AC-05 | Nhánh độc lập mục 7.4 đã nộp 4.300.000 | Ghi nhận cùng mức miễn giảm | Có 1.000.000 chưa phân bổ; chỉ giữ chỗ/hoàn qua quy trình riêng, không tự báo đã hoàn |

**Vì sao chọn thiết kế này:**

1. Gắn giảm với dòng nguồn và lần đăng ký giúp loại đúng phí thi lại, đồng thời không giảm lần hai khi thông báo được phát hành lại.
2. Tách khoản giảm khỏi tiền thu giữ cho người đã trả sớm và người chưa trả cùng hưởng 25% trên cùng căn cứ, không tạo tiền thu giả.
3. Lưu phiên bản chính sách và chương trình theo khóa giúp giải thích được tại sao DK-101/DK-102 được hưởng, kể cả sau khi trường thay chương trình hoặc mức hỗ trợ.
4. Kiểm tra phiên bản dữ liệu trước ghi nhận và chống trùng bảo vệ hạn mức khi có thanh toán đến muộn hoặc hai người cùng xử lý; đối soát là điều kiện hoàn tất chứ không chỉ là kiểm tra giao diện.

## 8. Trạng thái và kiểm soát chống áp dụng trùng

Không gom tất cả vào một trạng thái “đã miễn giảm”. Có ít nhất ba vòng đời liên quan:

| Hồ sơ | Các trạng thái nghiệp vụ điển hình | Ý nghĩa cần giữ |
|---|---|---|
| Quyết định quyền lợi | Chờ duyệt, được duyệt, hết hiệu lực, bị thu hồi | Người học có quyền lợi hay không |
| Lần áp dụng | Dự kiến, chờ ghi nhận, đã ghi nhận, đã đảo một phần/toàn bộ | Quyền lợi đã tác động vào những dòng nào |
| Xử lý tiền dư | Chưa phân bổ, được giữ chỗ, đã bù, chờ hoàn, đã hoàn | Tiền thực tế đang được sử dụng ra sao |

Một quyết định được duyệt nhưng chưa có lần áp dụng đã ghi nhận thì chưa làm giảm số phải nộp. Một lần áp dụng bị đảo không có nghĩa là hồ sơ quyền lợi ban đầu chưa từng tồn tại.

Khóa chống trùng cần nhận diện ít nhất quyết định hoặc phần quyền lợi, dòng nghĩa vụ nguồn và loại lần áp dụng. Với quyền lợi phân kỳ/phân đợt, phải kiểm soát cả định danh đợt và tổng hạn mức. Chỉ ghép người học–kỳ hoặc chỉ dựa vào số thông báo đều chưa đủ.

Các yêu cầu xử lý quan trọng:

- Gửi lại cùng một yêu cầu sau lỗi kết nối phải trả về kết quả đã có, không tạo thêm khoản giảm.
- Sửa số tiền của lần áp dụng đã ghi nhận phải có điều chỉnh/đảo có dấu vết, không sửa âm thầm bản cũ.
- Hai người xử lý cùng quyết định không được cùng tiêu thụ một phần hạn mức.
- Thanh toán mới đến trong lúc tính miễn giảm phải được phản ánh trước khi chốt phân bổ.
- Chỉ cập nhật trạng thái công nợ hoặc bỏ chặn theo số liệu đã ghi nhận thành công, không theo bản tính dự kiến.
- Khoản tiền đã giữ chỗ cho hoàn không được phân bổ tiếp cho học phần mới.

## 9. Ngoại lệ thường gặp trong nghiệp vụ đào tạo

### 9.1. Hủy đăng ký sau khi đã miễn giảm

Hủy một lần đăng ký có thể làm giảm nghĩa vụ gốc và đồng thời làm mất quyền lợi của lần đăng ký đó. Phải tính hai tác động phối hợp, không hoàn thêm toàn bộ giá gốc rồi vẫn giữ khoản miễn giảm cũ.

Ví dụ độc lập: học phí gốc 2.000.000 đồng, được giảm 500.000 đồng và người học đã trả 1.500.000 đồng. Nếu hủy đăng ký được miễn toàn bộ nghĩa vụ theo chính sách giả định, nghĩa vụ cuối cùng bằng 0. Miễn giảm 500.000 đồng không còn bám vào dòng đó và phải được giải trừ/đảo theo mô hình điều chỉnh. Tối đa chỉ có 1.500.000 đồng tiền thực đã nộp được giải phóng từ dòng này, không phải 2.000.000 đồng.

Việc phần quyền lợi đã giải trừ có được tái sử dụng cho đăng ký khác hay không là quy tắc riêng. Không mặc nhiên trả lại hạn mức nếu chính sách không cho phép.

### 9.2. Học lại hoặc thi lại phát sinh sau quyết định

Một lần đăng ký học lại mới không tự thừa hưởng miễn giảm của lần học đầu. Một lần thi bổ sung cũng không tự trở thành học phí được giảm. Cần đánh giá lại điều kiện, đúng định danh lần đăng ký/lần thi và phạm vi của quyết định.

### 9.3. Chuyển lớp hoặc chuyển cơ sở

Nếu chỉ đổi lớp học phần, giữ nguyên lần đăng ký và nghĩa vụ, cập nhật liên kết tổ chức học nhưng không tạo khoản giảm thứ hai.

Nếu chuyển cơ sở tạo nghĩa vụ mới hoặc căn cứ giá mới, phải làm rõ cách tất toán nghĩa vụ cũ, chuyển tiền và áp dụng chính sách tại cơ sở mới. Không dùng số dư ở cơ sở cũ để tự động giảm nợ tại cơ sở mới khi chưa có quy tắc chuyển và đối soát.

### 9.4. Thu hồi hoặc giảm mức miễn giảm

Nếu quyền lợi bị thu hồi hợp lệ sau khi đã đối trừ, lập điều chỉnh đảo phần giảm liên quan. Nghĩa vụ có thể tăng trở lại. Nếu tiền dư đã được hoàn hoặc chuyển sang nơi khác, không được giả định tiền ấy vẫn còn để phân bổ cho nợ phát sinh lại.

Thông báo mới cần nêu căn cứ, số tiền thay đổi và hạn xử lý theo quyết định tương ứng. Quyền thu hồi và thời điểm phát sinh lại nghĩa vụ phải được quy định, không suy ra từ khả năng kỹ thuật của hệ thống.

### 9.5. Khoản tiền đến từ nhà tài trợ

Miễn học phí do cơ sở cấp khác với nhà tài trợ nộp tiền thay người học. Trường hợp sau có thể là một nguồn thanh toán bị giới hạn mục đích, không phải giảm nghĩa vụ gốc.

Nếu nhà tài trợ chỉ tài trợ học phí, khoản tài trợ dư không được tự bù phí thi hoặc hoàn cho người học. Quy trình cần xác định chủ thể sở hữu khoản dư và người nhận hợp lệ. Trộn lẫn hai loại này làm sai cả nghĩa vụ học phí lẫn nghĩa vụ trả tiền cho bên tài trợ.

## 10. Đối soát để biết quy trình đã hoàn tất

Một lần đối trừ không chỉ hoàn tất khi “số còn nợ trông đúng”. Cần đối chiếu được:

1. **Tập đủ điều kiện**: từng dòng giảm có đúng cơ sở, kỳ, lần đăng ký/lần thi và chính sách không?
2. **Số tiền**: tổng chi tiết bằng số giảm đã ghi nhận; không vượt hạn mức hoặc nghĩa vụ còn hiệu lực.
3. **Phân bổ**: tổng tiền giữ lại bằng tổng phân bổ còn hiệu lực cộng tiền chưa phân bổ; không có khoản tiền được dùng hai lần.
4. **Lịch sử**: thông báo gốc, quyết định và điều chỉnh liên kết đầy đủ; bản trước không bị thay mất.
5. **Trạng thái người học**: công nợ hiện tại, hạn thanh toán, chặn đăng ký hoặc xét tốt nghiệp có phản ánh đúng kết quả không?
6. **Xử lý dư**: đã phân biệt tiền có thể bù, tiền bị giới hạn mục đích, tiền giữ chỗ hoàn và tiền đã hoàn chưa?
7. **Ngoại lệ**: hồ sơ chờ, lỗi ghi nhận hoặc chênh lệch giữa các hệ thống có chủ thể xử lý và trạng thái rõ ràng không?

Nhật ký tối thiểu cần có người/nguồn yêu cầu, người duyệt, thời điểm, lý do, giá trị trước–sau, phiên bản chính sách, các dòng bị tác động và tham chiếu giao dịch đảo nếu có. Bộ phận hỗ trợ phải giải thích được thay đổi mà không phải dựng lại từ các tin nhắn rời rạc.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Tính 25% trên khoản còn nợ thay vì học phí đủ điều kiện | Lẫn quyền lợi với lịch sử thanh toán, người trả sớm bị giảm ít hơn | Chốt căn cứ gốc đủ điều kiện trước; trong mục 7 tính 25% × 4.000.000 = 1.000.000, không tính trên 1.300.000 |
| Sửa TB-001 từ 4.300.000 thành 3.300.000 rồi bỏ bản cũ | Không tách thông báo lịch sử với công nợ hiện tại, không giải thích được số đã gửi | Giữ bản đã phát hành, liên kết phiếu điều chỉnh và trình bày tổng gốc, giảm, đã nộp, còn nợ riêng |
| Giảm mọi phí mang cùng mã học phần, kể cả học lại hoặc thi lại | Khóa dữ liệu quá thô, cấp quyền lợi cho sai lần đăng ký/lần thi | Dùng dòng phí nguồn và định danh DK/THI; đối chiếu chương trình áp dụng cho khóa và phạm vi chính sách |
| Hoàn ngay 600.000 được giải phóng từ PHI-01 | Coi tiền giải phóng là tiền được hoàn, bỏ qua đích bù hợp lệ | Phân bổ lại theo thứ tự được phép; ở mục 7 khoản đó sang PHI-02, số dư hoàn bằng 0 |
| Bù dư tài trợ học phí sang phí thi để công nợ tổng bằng 0 | Bỏ ràng buộc nguồn tiền, có thể dùng tiền sai mục đích | Tách số dư theo nguồn và khoản nợ theo loại; chỉ bù khi tương thích, xác định người nhận hợp lệ trước khi hoàn |
| Gửi lại yêu cầu sau mất kết nối và tạo thêm khoản giảm | Chỉ chống trùng theo thông báo hoặc thiếu kiểm soát phần quyền lợi, làm vượt hạn mức | Kiểm tra khóa quyết định/phần quyền lợi–dòng nguồn–đợt và kết quả đã ghi; trả kết quả cũ cho lần gửi lại |
| Ghi bản tính cũ sau khi đã có hủy đăng ký hoặc thanh toán mới | Không kiểm tra lại dữ liệu nguồn, tiền có thể vừa giữ chỗ hoàn vừa được bù | So phiên bản/số dư tại lúc ghi; khi khác thì tính lại, giữ trạng thái chờ nếu chưa đối soát và chưa cập nhật quyền dịch vụ |

## Bài thực hành

Mỗi bài dưới đây là một tình huống giả định độc lập. Không cộng số tiền hoặc hạn mức giữa các bài; chỉ áp dụng quy tắc đã nêu cho đúng cơ sở và phiên bản.

### Bài 1. Tính nghĩa vụ sau giảm

EDU-NAM, HK2-2027, có hai dòng học phí P1 = 1.500.000 và P2 = 2.500.000 đồng của hai lần đăng ký học đầu đã xác nhận đủ điều kiện theo CT-K2026.1, cùng dòng phí thi lại P3 = 200.000. Chính sách MG-NAM-2027.1 giảm 20% trên học phí gốc, không giảm phí thi, không có quyền lợi khác hay hạn mức bổ sung. Quyết định đã duyệt hợp lệ cho cả P1/P2. Người học đã nộp 1.000.000 tiền cá nhân, phân bổ hết vào P1; không có dòng tiền khác.

**Đầu ra:** Bảng từng dòng gồm số giảm, nghĩa vụ ròng, tiền phân bổ và số còn phải nộp; tổng nghĩa vụ ròng, nợ, tiền chưa phân bổ và kết luận có cần giải phóng tiền hay không.

### Bài 2. Có tiền dư nhưng vẫn còn nợ

EDU-TAY, HK1-2027, có học phí T1 = 2.000.000 và phí thi T2 = 300.000 đồng, đều còn hiệu lực. Quyết định theo MG-TAY-2027.1 giảm 25% học phí T1, không giảm T2; không có quyền lợi khác. Nhà tài trợ đã nộp 1.800.000, được phân bổ hết vào T1 trước khi giảm. Thỏa thuận chỉ cho dùng tiền này trả học phí cùng kỳ; phần dư chờ xác nhận phương án với nhà tài trợ, không được bù phí thi hay tự hoàn cho người học. Không có tiền cá nhân.

**Đầu ra:** Tính giảm, phân bổ sau giảm, tiền chưa phân bổ theo nguồn và nợ theo loại; viết một thông báo công nợ hai câu để không khiến người học tưởng đã hết nợ.

### Bài 3. Gửi lại yêu cầu và thanh toán đến trong lúc duyệt

EDU-DONG, HK2-2027, có học phí D1 = 2.000.000 đã được trả đủ bằng tiền cá nhân. Quyết định QD-D theo MG-DONG-2027.2 giảm cố định 600.000 cho D1, hạn mức toàn quyết định là 600.000; chưa có lần áp dụng. Hai nhân viên đồng thời gửi yêu cầu cho cùng phần quyền lợi, một yêu cầu còn được gửi lại sau mất kết nối. Trong khi bản tính đang chờ duyệt, hệ thống ghi nhận thêm 200.000 tiền cá nhân chưa phân bổ. Không có nghĩa vụ khác, chưa yêu cầu hoàn, không có giao dịch đảo.

**Đầu ra:** Nêu cách nhận diện trùng và bước xử lý bản tính cũ; tính tổng tiền giữ lại, nghĩa vụ ròng, phân bổ, dư và nợ sau đúng một lần áp dụng; viết ít nhất ba tiêu chí nghiệm thu cho xử lý đồng thời/gửi lại.

### Bài 4. Hủy đăng ký rồi phát sinh học lại

EDU-BAC, HK1-2027, SV-X thuộc CT-K2026.1 có DK-X1 học lần đầu: học phí 2.000.000, đã được giảm 500.000 và đã nộp 1.500.000 tiền cá nhân, phân bổ hết vào DK-X1. Chính sách MG-BAC-X-2027.1 quy định: hủy đúng hạn làm mất toàn bộ nghĩa vụ DK-X1 và giải trừ toàn bộ miễn giảm trên dòng đó; không tái sử dụng hạn mức và không giảm học lại/phí thi. Chương trình xác định DK-X2 là lần học lại riêng, phát sinh học phí 2.200.000 và lần thi THI-X2 có phí 200.000. Quy chế bù tiền BT-BAC-2027.1 chỉ cho bù từ đăng ký cũ sang mới khi có yêu cầu hợp lệ của người học; hiện chưa có yêu cầu và chưa có lệnh hoàn. Quyết định hủy đã có hiệu lực, các khoản mới đã được xác nhận đúng thủ tục.

**Đầu ra:** Lập bảng nghĩa vụ/miễn giảm/phân bổ còn hiệu lực của ba dòng sau xử lý; tính tiền được giải phóng và tổng nợ; nêu các liên kết phải giữ và giải thích tại sao không hoàn 2.000.000 hoặc tự cấp lại miễn giảm cho DK-X2.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.**

| Dòng | Giảm | Nghĩa vụ ròng | Phân bổ | Còn phải nộp |
|---|---:|---:|---:|---:|
| P1 | 300.000 | 1.200.000 | 1.000.000 | 200.000 |
| P2 | 500.000 | 2.000.000 | 0 | 2.000.000 |
| P3 | 0 | 200.000 | 0 | 200.000 |
| **Tổng** | **800.000** | **3.400.000** | **1.000.000** | **2.400.000** |

Tiền chưa phân bổ bằng 0. Không giải phóng tiền vì 1.000.000 đang phân bổ ở P1 vẫn thấp hơn nghĩa vụ mới 1.200.000. Phí thi không được giảm dù cùng kỳ.

**Bài 2.** Giảm T1 500.000, nghĩa vụ học phí còn 1.500.000. Giải phóng 300.000 khỏi T1, giữ phân bổ học phí 1.500.000; T2 vẫn nợ 300.000. Tiền chưa phân bổ là 300.000 thuộc nguồn tài trợ bị giới hạn, không phải tiền tự do của người học. Tổng giữ lại 1.800.000 = phân bổ 1.500.000 + dư 300.000, trong khi tổng nợ vẫn 300.000 do không tương thích nguồn.

Thông báo mẫu: “Bạn còn phải nộp 300.000 đồng phí thi; học phí đã được thanh toán đủ sau miễn giảm. Có 300.000 đồng dư từ nguồn tài trợ học phí đang chờ xử lý theo thỏa thuận, không dùng để bù phí thi hoặc tự động hoàn cho bạn.”

**Bài 3.** Nhận diện trùng bằng QD-D/phần quyền lợi–D1–đợt áp dụng, đồng thời kiểm soát hạn mức 600.000; hai mã yêu cầu khác nhau không tạo hai quyền lợi. Đọc lại số dư và phiên bản nguồn sau khi nhận thêm 200.000, tính lại phương án thay cho bản dự tính dư 600.000; duyệt lại nếu thay đổi vượt phạm vi được duyệt. Sau một lần áp dụng: giữ lại 2.200.000; giảm 600.000; nghĩa vụ ròng và phân bổ đều 1.400.000; chưa phân bổ 800.000; nợ 0. Không báo đã hoàn vì chưa có quy trình hoàn.

Ba tiêu chí nghiệm thu: (1) hai yêu cầu cạnh tranh chỉ tạo một kết quả giảm 600.000 và tiêu thụ đúng hạn mức đó; (2) gửi lại yêu cầu đã thành công trả cùng kết quả, không giải phóng thêm tiền; (3) thanh toán 200.000 ghi trước lúc chốt được phản ánh trong dư 800.000, tổng tiền không bị tăng do phân bổ lại. Mọi yêu cầu còn chờ phải có trạng thái xử lý, không cùng được coi là đã ghi nhận.

**Bài 4.**

| Dòng nguồn | Nghĩa vụ gốc còn hiệu lực | Miễn giảm còn hiệu lực | Phân bổ | Còn phải nộp |
|---|---:|---:|---:|---:|
| DK-X1 | 0 | 0 | 0 | 0 |
| DK-X2 | 2.200.000 | 0 | 0 | 2.200.000 |
| THI-X2 | 200.000 | 0 | 0 | 200.000 |

Giải phóng đúng 1.500.000 tiền thực đã thu, hiện chưa phân bổ; nợ mới 2.400.000 vẫn tồn tại vì chưa có yêu cầu bù hợp lệ. Giữ liên kết học phần/chương trình CT-K2026.1, các lần đăng ký riêng, lần thi, dòng phí, quyết định hủy, khoản giảm gốc và điều chỉnh giải trừ, cùng phân bổ cũ và lần giải phóng tiền. Không có 2.000.000 tiền thật để hoàn: 500.000 là quyền lợi đã mất hiệu lực, không phải tiền người học nộp. DK-X2 là lần học lại không được hưởng theo phiên bản chính sách này, không kế thừa khoản giảm hay hạn mức cũ.

</details>

## Câu hỏi tự kiểm tra

Dùng đúng dữ kiện nhánh thanh toán một phần ở mục 7: TB-001 có 4.300.000 đồng, đã nộp 3.000.000 đồng; chính sách giảm 25% trên hai dòng học phí, không giảm phí thi lại.

1. Vì sao không được tính mức giảm trên số còn nợ 1.300.000 đồng?
2. Nếu một tiến trình gửi lại yêu cầu áp dụng QD-MG-024 sau khi mất kết nối, cần kiểm tra điều gì trước khi tạo điều chỉnh?
3. Có được hoàn ngay 600.000 đồng được giải phóng khỏi PHI-01 không?
4. Nếu PHI-03 thuộc một khoản không được phép bù bằng nguồn tiền đang có, cần thể hiện số dư và khoản phải nộp thế nào thay vì chỉ đưa ra một số ròng?
5. Nếu một phiên bản chính sách khác xuất hiện sau đó, có được đổi căn cứ của lần áp dụng cũ sang phiên bản mới không?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. Quyền lợi tính theo học phí đủ điều kiện, không theo tốc độ thanh toán. Số giảm đúng là 1.000.000 đồng.
2. Kiểm tra lần áp dụng đã ghi nhận theo định danh quyền lợi, dòng phí nguồn và đợt; nếu đã có thì lấy lại kết quả, không ghi giảm lần hai.
3. Không. Trong dữ kiện đã cho, khoản đó được bù sang PHI-02. Kết quả còn nợ phí thi 300.000 đồng, không có tiền dư để hoàn.
4. Phải báo tách khoản phải nộp theo nghĩa vụ và tiền chưa phân bổ theo nguồn/phạm vi sử dụng, rồi chỉ bù phần được phép. Không khấu trừ một nguồn bị giới hạn vào một khoản không tương thích.
5. Không thay mất căn cứ lịch sử. Nếu phiên bản mới có quyền áp dụng hồi tố, cần quy trình đánh giá lại và điều chỉnh có tham chiếu; kết quả cũ vẫn truy vết được.

</details>

## Checklist nghiệm thu

- [ ] Xác định được cơ sở, kỳ, khóa, chương trình áp dụng và phiên bản chính sách tại mốc xét quyền lợi; không dùng mặc định phiên bản mới nhất.
- [ ] Mỗi dòng được giảm truy được về lần đăng ký hoặc lần thi hợp lệ; đã loại dòng ngoài phạm vi, bị hủy hoặc chưa được xác nhận từ danh sách chờ.
- [ ] Căn cứ tính phần trăm, thứ tự kết hợp, hạn mức và quy tắc làm tròn đã được duyệt; tổng chi tiết khớp tổng quyền lợi áp dụng.
- [ ] Bản thông báo đã phát hành còn tra cứu được; các điều chỉnh có tham chiếu, không đếm nghĩa vụ gốc hai lần.
- [ ] Từng dòng sau xử lý có miễn giảm không vượt nghĩa vụ gốc còn hiệu lực và phân bổ không vượt nghĩa vụ ròng; nợ không âm.
- [ ] Tổng tiền giữ lại bằng phân bổ còn hiệu lực cộng tiền chưa phân bổ; phân bổ lại không làm tăng tiền thu.
- [ ] Đã tách nguồn tiền hạn chế mục đích, khoản giữ chỗ hoàn và nợ không thể bù; thông tin cho người học không che nợ bằng số dư không tương thích.
- [ ] Gửi lại hoặc hai yêu cầu cạnh tranh không tạo giảm trùng/tiêu thụ vượt hạn mức; dữ liệu nguồn được kiểm tra lại trước khi ghi nhận.
- [ ] Đã kiểm thử nhánh trả một phần, trả đủ, học lại, hủy đăng ký và thu hồi quyền lợi; mọi nhánh chỉ giải phóng tiền thực còn giữ lại.
- [ ] Chỉ báo hoàn tất, điều chỉnh nhắc nợ hoặc bỏ chặn theo dữ liệu đã ghi nhận và đối soát; hoàn tiền có kết quả riêng và nhật ký đủ thẩm quyền.

## 12. Điểm chốt

Đối trừ miễn giảm sau thông báo thu là **điều chỉnh nghĩa vụ có căn cứ rồi sắp xếp lại tiền đã thu**, không phải sửa một con số trên thông báo. Một thiết kế đúng phải gắn quyền lợi với cơ sở và phiên bản chính sách, gắn từng khoản phí với đúng lần đăng ký hoặc lần thi, giữ lịch sử và tách rõ ba kết quả: còn phải nộp, tiền chưa phân bổ và tiền đủ điều kiện hoàn.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra căn cứ và thuật ngữ khi xây dựng quy định của một cơ sở thực tế. Tỷ lệ, hạn mức, quyền hồi tố, thứ tự bù và mã chính sách trong bài là giả định học tập, không được suy thành mức hưởng theo văn bản; khi triển khai phải đối chiếu phạm vi áp dụng, hiệu lực và các sửa đổi tại kỳ đang xử lý.

1. [Chính phủ — Nghị định 238/2025/NĐ-CP về chính sách học phí, miễn, giảm, hỗ trợ học phí và giá dịch vụ giáo dục, đào tạo](https://vanban.chinhphu.vn/?classid=1&docid=215169&pageid=27160&typegroupid=4). Tra đối tượng, hồ sơ và cách tổ chức thực hiện chính sách học phí để xác định căn cứ quyền lợi trước khi đối trừ; không suy quyền bù/hoàn nội bộ từ một tỷ lệ giả định.
2. [Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học](https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2021/3/33673/35678-1-2021569-57008-2021-tt-bgddt.pdf). Tra chương trình, tổ chức đăng ký học tập, học lại và công nhận kết quả để định danh căn cứ học vụ của dòng phí; đây không phải văn bản quy định công thức miễn giảm của bài. Đối chiếu thêm văn bản đính chính khi dùng tại cơ sở.
3. [Quốc hội — Luật Kế toán 88/2015/QH13, Cơ sở dữ liệu quốc gia về văn bản pháp luật](https://vbpl.moj.gov.vn/botaichinh/Pages/vbpq-toanvan.aspx?ItemID=95924). Tra yêu cầu đối với thông tin, chứng từ, sổ kế toán và sửa chữa để phối hợp lưu dấu điều chỉnh với bộ phận tài chính; đọc cùng các văn bản sửa đổi/hợp nhất có hiệu lực, không dùng thông báo thu thay mọi chứng từ liên quan.
