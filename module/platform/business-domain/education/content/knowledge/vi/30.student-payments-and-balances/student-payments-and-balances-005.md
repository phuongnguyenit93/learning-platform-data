# Khoản nộp thừa và số dư được chuyển kỳ

> **Trọng tâm bài học:** xác định phần tiền nộp thừa thực sự đủ điều kiện chuyển sang kỳ học khác, thay vì chuyển toàn bộ số dư đang hiển thị. **Nguyên tắc cốt lõi:** mỗi đồng tiền phải giữ được nguồn gốc, người hưởng, giới hạn sử dụng và phiên bản chính sách của cơ sở đào tạo; chuyển kỳ không tạo thêm khoản thu hay tự thanh toán nghĩa vụ mới.

## Mục tiêu học tập

- Phân biệt nộp thừa, số dư chưa phân bổ, số dư bị giới hạn và tiền đang giữ cho hoàn.
- Tính số tiền được chuyển sau khi xử lý nghĩa vụ đến muộn và các khoản giữ chỗ.
- Thiết kế luồng chuyển có liên kết hai phía, bảo toàn nguồn tiền và chống sử dụng trùng.
- Kiểm chứng số dư qua hủy đăng ký, học lại hoặc điều chỉnh nghĩa vụ theo đúng hồ sơ đào tạo.
- Lập tiêu chí nghiệm thu và đối chiếu theo cơ sở, kỳ học, nguồn tiền và phiên bản chính sách.

## 1. Khoản tiền thuộc về người học nhưng chưa gắn hết vào nghĩa vụ

Trong quản lý đào tạo từ tuyển sinh đến tốt nghiệp, một người học có thể nộp nhiều hơn số phải thu đã được xác nhận. Phần tiền chưa dùng cần được quản lý như một quyền lợi tài chính có nguồn gốc, phạm vi sử dụng và trạng thái rõ ràng. Không nên chỉ ghi một con số âm ở cột công nợ rồi để kỳ sau tự xử lý.

Ví dụ, sinh viên nộp 15.000.000 đồng cho một kỳ có nghĩa vụ học phí 12.000.000 đồng. Sau khi khoản thu đã được xác nhận và phân bổ đủ 12.000.000 đồng, còn 3.000.000 đồng chưa phân bổ. Tuy nhiên, trước khi cho phép chuyển toàn bộ sang kỳ sau, cơ sở đào tạo cần biết:

- Đã ghi nhận đủ các khoản phải thu của kỳ hiện tại chưa?
- Tiền do sinh viên, phụ huynh hay tổ chức tài trợ nộp? Ai có quyền nhận lại?
- Phần còn lại được dùng tự do hay chỉ dùng cho một loại phí?
- Có yêu cầu hoàn tiền, tranh chấp hoặc giao dịch ngân hàng đang chờ xử lý không?
- Chính sách nào cho phép chuyển kỳ, áp dụng tại cơ sở nào và có hiệu lực vào thời điểm nào?

Các tình huống và chính sách dưới đây là giả định phục vụ học tập. Quyền chuyển kỳ, hoàn tiền và cách hạch toán thực tế phải được xác định theo quy định đã được cơ sở phê duyệt; bài không giả định một quy tắc chung cho mọi trường.

## 2. Phân biệt những khoản nhìn giống nhau trên màn hình

| Khái niệm | Ý nghĩa nghiệp vụ | Có thể tự động chuyển kỳ? |
|---|---|---|
| Tiền đã báo chuyển nhưng chưa xác nhận | Có thông báo hoặc chứng từ do người nộp cung cấp, chưa đủ căn cứ xác nhận khoản thu | Không |
| Tiền nhận chưa xác định người hưởng | Ngân hàng báo có nhưng chưa ghép được với hồ sơ người học hoặc mục đích nộp | Không; cần đối soát trước |
| Khoản thu đã xác nhận, chưa phân bổ | Đã xác định người hưởng và nguồn tiền, nhưng chưa dùng để thanh toán một nghĩa vụ cụ thể | Chỉ sau kiểm tra quyền sử dụng |
| Nộp thừa | Phần tiền nộp còn lại sau khi xét các nghĩa vụ thuộc phạm vi mà khoản nộp được phép thanh toán | Có thể, theo chính sách |
| Số dư do giảm hoặc hủy khoản phải thu | Quyền lợi phát sinh từ điều chỉnh nghĩa vụ; có thể giải phóng khoản tiền đã phân bổ hoặc tạo quyền khấu trừ | Không mặc nhiên tương đương tiền mặt được hoàn |
| Số dư bị giới hạn | Chỉ được dùng cho loại phí, chương trình, người hưởng hoặc kỳ được chỉ định | Chỉ trong phạm vi cho phép |
| Số dư được giữ cho hoàn tiền | Phần tiền đã dành riêng cho một yêu cầu hoàn đang xử lý | Không được đồng thời chuyển hoặc phân bổ |
| Số dư khả dụng | Phần đã xác nhận, không bị giữ và đủ điều kiện cho hành động cụ thể | Có thể sử dụng cho hành động đã kiểm tra |

“Số dư có” là cách trình bày quyền lợi của người học, không đủ để kết luận nguồn gốc của quyền lợi đó. Một khoản hỗ trợ học phí được khấu trừ và một khoản sinh viên chuyển khoản thừa có thể cùng làm giảm số phải nộp, nhưng khác nhau về quyền hoàn, người nhận hoàn và giới hạn sử dụng.

**Khả dụng phải được hiểu theo hành động.** Một khoản được phép thanh toán học phí kỳ sau có thể chưa được phép hoàn về tài khoản cá nhân. Vì vậy nên phân biệt “khả dụng để phân bổ”, “đủ điều kiện chuyển kỳ” và “đủ điều kiện hoàn”, thay vì dùng một cờ khả dụng cho tất cả.

## 3. Xác định đúng đối tượng và phạm vi số dư

### 3.1. Người học, hồ sơ đào tạo và người nộp tiền

Cùng một người có thể có hồ sơ dự tuyển, hồ sơ sinh viên và hồ sơ học chương trình thứ hai. Đó không mặc nhiên là ba ví tiền có thể gộp, cũng không mặc nhiên là một ví duy nhất.

Cần định danh riêng:

- **Người học hưởng quyền lợi:** người có nghĩa vụ được thanh toán.
- **Hồ sơ hoặc chương trình đào tạo:** nơi nghĩa vụ phát sinh.
- **Người nộp hoặc đơn vị tài trợ:** bên cung cấp tiền.
- **Đơn vị quản lý tiền:** cơ sở hoặc pháp nhân theo cấu hình của trường.
- **Đồng tiền:** phạm vi tính toán và đối soát.

Chuyển từ hồ sơ dự tuyển sang hồ sơ nhập học phải là nghiệp vụ có liên kết và căn cứ. Chuyển tiền giữa hai sinh viên, hai chương trình hoặc hai đơn vị quản lý không phải “chuyển kỳ” thông thường. Nếu được phép, cần một nghiệp vụ riêng với phê duyệt và dấu vết tương ứng.

### 3.2. Gắn số dư với đúng thực thể đào tạo

| Thực thể | Vai trò đối với khoản phải thu và số dư |
|---|---|
| Học phần | Đơn vị trong chương trình, chẳng hạn Cơ sở dữ liệu; bản thân mã học phần chưa xác định một lần học cụ thể |
| Lớp học phần | Đợt tổ chức giảng dạy của học phần trong một kỳ, tại địa điểm hoặc cơ sở xác định |
| Kỳ đào tạo | Mốc tổ chức và tính nghĩa vụ; không đồng nghĩa với thời điểm tiền thực tế vào ngân hàng |
| Lần đăng ký | Một lần sinh viên đăng ký vào lớp học phần; có thể phát sinh, điều chỉnh hoặc hủy nghĩa vụ theo chính sách |
| Lần thi | Một lần dự thi được định danh riêng; khoản phí thi lại, nếu có, phải gắn với đúng lần thi |

Nếu sinh viên hủy một lần đăng ký rồi đăng ký lại cùng học phần, phải xác định khoản giảm phí thuộc lần đăng ký cũ, còn khoản phải thu mới thuộc lần đăng ký mới. Không xóa hoặc thay đổi lịch sử chỉ vì mã học phần giống nhau.

Tương tự, tiền dư từ học phí không tự động được dùng cho phí của một lần thi lại nếu nguồn tiền bị giới hạn chỉ cho học phí. Hệ thống cần kiểm tra phạm vi khoản tiền và loại nghĩa vụ, không suy từ việc cả hai cùng thuộc một sinh viên.

Hồ sơ nghĩa vụ cần tham chiếu chương trình áp dụng cho **khóa tuyển sinh** của người học và quyết định học vụ liên quan. Tiền dư không thay cho kết quả kiểm tra tiên quyết, trùng lịch, tranh suất cuối hoặc danh sách chờ khi đăng ký lớp học phần. Học lại tạo lần đăng ký mới; phúc khảo gắn với lần thi và quyết định kết quả; công nhận tín chỉ gắn với quyết định công nhận. Chỉ khi chính sách tài chính của cơ sở cho phép và có điều chỉnh nghĩa vụ được duyệt, các sự kiện đó mới giải phóng tiền đã phân bổ; không suy ra quyền chuyển tiền chỉ từ thay đổi điểm hoặc tín chỉ.

## 4. Chính sách chuyển kỳ phải có cơ sở và phiên bản

Không nên dùng quy tắc chung “dư là chuyển” cho toàn hệ thống. Một cơ sở có thể cho chuyển tiền tự nộp, nhưng yêu cầu hoàn trả phần tài trợ chưa dùng; cơ sở khác có thể quản lý nguồn tài trợ theo thỏa thuận riêng.

Một quyết định chuyển cần lưu được:

| Dữ liệu chính sách | Câu hỏi cần trả lời |
|---|---|
| Mã chính sách, phiên bản | Quyết định dựa trên bộ quy tắc nào? |
| Cơ sở và đơn vị quản lý | Quy tắc áp dụng ở đâu, đối với nguồn tiền do đơn vị nào quản lý? |
| Chương trình, đối tượng | Áp dụng cho hệ đào tạo, nhóm người học hoặc nguồn tài trợ nào? |
| Khoảng hiệu lực | Sự kiện nào phải nằm trong thời gian hiệu lực? |
| Căn cứ chọn phiên bản | Theo ngày thu tiền, ngày phát sinh nghĩa vụ, ngày chốt kỳ hay ngày chuyển? |
| Phạm vi được chuyển | Loại tiền, loại phí, kỳ đích và điều kiện người học |
| Điều kiện loại trừ | Hoàn tiền đang xử lý, tranh chấp, hạn chế tài trợ hoặc thiếu đối soát |
| Thẩm quyền và ngoại lệ | Ai được duyệt, hạn mức nào cần duyệt riêng? |

Ví dụ giả định: chính sách CS-A/CK-2027 phiên bản 2 của Cơ sở A cho chuyển phần tiền tự nộp đã xác nhận sang kỳ kế tiếp của cùng chương trình; không cho chuyển tiền đang giữ để hoàn và không cho mở rộng mục đích của nguồn tài trợ.

Cần ghi rõ phiên bản 2 được chọn theo **ngày phê duyệt chuyển**. Không tự dùng ngày này nếu chính sách thật lại quy định theo kỳ phát sinh nghĩa vụ.

Khi chính sách thay đổi, giao dịch đã thực hiện vẫn giữ tham chiếu phiên bản đã dùng. Nếu có quyết định áp dụng hồi tố, lập điều chỉnh có căn cứ và quan hệ với giao dịch cũ, không âm thầm tính lại toàn bộ lịch sử.

## 5. Hai sổ nghiệp vụ phải nhìn cùng nhau

### 5.1. Sổ nghĩa vụ và sổ tiền chưa phân bổ

Nên tách hai câu hỏi:

1. Người học còn phải thanh toán những khoản nào?
2. Người học đang có những nguồn tiền hoặc quyền khấu trừ nào để thanh toán?

Một số dư tiền chưa phân bổ không tự làm tất cả khoản phải thu trở thành đã thanh toán. Việc thanh toán chỉ hoàn tất khi có phân bổ hợp lệ vào đúng nghĩa vụ.

Ví dụ, sinh viên có:

- Học phí quá hạn: 2.000.000 đồng.
- Số dư nguồn tài trợ chỉ dùng cho phí thực hành: 3.000.000 đồng.

Nếu không được phép dùng nguồn tài trợ cho học phí, sinh viên vẫn còn học phí quá hạn 2.000.000 đồng. Báo cáo tổng hợp “dư 1.000.000 đồng” sẽ che mất một nghĩa vụ chưa được thanh toán.

### 5.2. Công thức bảo toàn số dư

Với một ngăn số dư có cùng người hưởng, đơn vị quản lý, đồng tiền, nguồn và phạm vi kỳ, có thể đối chiếu:

```text
Số dư cuối =
    Số dư đầu
  + Khoản thu đã xác nhận đưa vào ngăn
  + Tiền được giải phóng từ phân bổ cũ
  + Điều chỉnh tăng đã được duyệt
  + Chuyển vào
  - Phân bổ thanh toán nghĩa vụ
  - Hoàn tiền đã hoàn tất
  - Điều chỉnh giảm đã được duyệt
  - Chuyển ra
```

Mỗi sự kiện chỉ ghi vào đúng một nhóm tác động để tránh đếm hai lần. “Tiền được giải phóng từ phân bổ cũ” không đồng thời được cộng thêm như một khoản thu mới.

Trong phạm vi tiền đã xác nhận:

```text
Số dư sổ theo dõi =
    Phần đang tự do
  + Phần bị giới hạn hoặc chặn sử dụng
  + Phần đang giữ cho giao dịch chưa hoàn tất
```

Ba phần này phải là các phần không chồng lấn. Số tiền đủ điều kiện chuyển còn phải lọc theo chính sách kỳ đích, nguồn tiền và trạng thái người học. Một khoản mới đủ điều kiện dùng cho học phí không được tự chuyển thành khoản tự do sau khi chuyển kỳ.

Nếu số dư bất ngờ âm do khoản thu bị đảo sau khi đã sử dụng, cần xử lý ngoại lệ, mở lại nghĩa vụ hoặc lập khoản cần thu hồi theo quyết định phù hợp. Không ép về 0 để che chênh lệch.

## 6. Quy trình xác định và chuyển tiền

### Bước 1: Xác nhận nguồn tiền

Đối soát giao dịch thu với ngân hàng hoặc kênh thanh toán; xác định người hưởng, người nộp, đồng tiền và khoản thu gốc. Chứng từ bị trùng hoặc thông báo lặp không tạo thêm số dư.

Nếu chỉ có tiền nhận chưa xác định người hưởng, giữ ở danh sách chờ đối soát. Không phân bổ thử cho một sinh viên chỉ vì nội dung chuyển khoản gần giống.

### Bước 2: Xác định nghĩa vụ tại thời điểm chốt

Lấy các khoản phải thu đã có hiệu lực trong phạm vi chính sách, bao gồm điều chỉnh được duyệt. Phân biệt:

- Kỳ tổ chức lớp học phần.
- Kỳ được quy định chịu phí.
- Ngày phát sinh hoặc điều chỉnh nghĩa vụ.
- Ngày nhận tiền.
- Ngày hệ thống ghi nhận sự kiện.

Nghĩa vụ có thể đến muộn. Vì vậy báo cáo phải nêu thời điểm chốt và những khoản còn chờ xác nhận, thay vì khẳng định mọi phần dư là cuối cùng.

### Bước 3: Phân bổ theo quy tắc được phép

Xác định thứ tự ưu tiên, chẳng hạn nghĩa vụ đến hạn trước, nhưng phải tôn trọng giới hạn của từng nguồn tiền. Không dùng quy tắc “trả nợ cũ trước” để bỏ qua điều kiện tài trợ.

Nếu trường cho phép sinh viên lựa chọn khoản cần thanh toán, lưu lựa chọn đó và kết quả kiểm tra. Phần chưa phân bổ phải được giải thích bằng lý do cụ thể: chưa đến thời điểm, thiếu nghĩa vụ phù hợp, đang chờ chọn mục đích hoặc bị chặn.

### Bước 4: Tính số tiền đủ điều kiện chuyển

Từ số dư chưa phân bổ, loại phần:

- Đang giữ để hoàn hoặc cho một phân bổ khác.
- Đang tranh chấp, chưa đối soát xong hoặc bị chặn.
- Không được dùng cho kỳ đích.
- Thuộc đơn vị quản lý, chương trình hoặc người hưởng khác ngoài phạm vi cho phép.

Chính sách có thể chỉ cho chuyển một phần. Phần còn lại phải được giữ đúng lý do hoặc đưa sang quy trình hoàn, không được biến mất khỏi báo cáo.

### Bước 5: Giữ chỗ và phê duyệt

Khi đề nghị chuyển đã đi vào xử lý, giữ đúng số tiền dự kiến chuyển để tác vụ hoàn tiền hay phân bổ đồng thời không sử dụng lại. Nếu phê duyệt bị từ chối hoặc đề nghị bị hủy, giải phóng phần giữ chỗ.

Trước khi ghi chuyển, kiểm tra lại số dư và điều kiện. Số tiền đủ tại lúc mở màn hình có thể không còn đủ sau một giao dịch khác.

### Bước 6: Ghi nhận chuyển có liên kết hai phía

Chuyển kỳ làm giảm số dư được quản lý ở kỳ nguồn và tăng ở kỳ đích với cùng mã chuyển. Hai phía phải hoàn tất như một nghiệp vụ thống nhất hoặc nằm trong trạng thái chờ được kiểm soát; không để kỳ nguồn mất tiền mà kỳ đích không nhận.

Trong mô hình quản lý theo kỳ:

```text
Chuyển ra tại kỳ nguồn = Chuyển vào tại kỳ đích
Tổng số dư của người học không đổi do riêng sự kiện chuyển kỳ
```

Chuyển kỳ không phải là một lần nộp tiền mới và không tự làm phát sinh học phí mới. Việc phân bổ vào nghĩa vụ kỳ đích là sự kiện riêng.

Nếu hệ thống dùng một ví xuyên kỳ, có thể không cần tạo hai ngăn vật lý. Vẫn phải lưu việc thay đổi quyền sử dụng hoặc kỳ dự kiến sử dụng để giải thích lịch sử. Không vừa chuyển giữa ngăn kỳ, vừa tăng ví chung như một khoản tiền mới.

### Bước 7: Thông báo và đối chiếu

Hiển thị số được chuyển, kỳ đích, phần không chuyển, lý do và thời điểm hiệu lực. Sau khi chuyển, đối chiếu báo cáo kỳ nguồn, kỳ đích và tổng theo người học.

Một biên nhận thu tiền không thay cho thông báo phân bổ hoặc chuyển kỳ. Mỗi tài liệu phải phản ánh đúng sự kiện nó xác nhận.

## 7. Sản phẩm mẫu: có khoản phát sinh muộn và hoàn tiền một phần

### 7.1. Dữ kiện

Tại Cơ sở A, sinh viên SV-018 thuộc khóa K2026, áp dụng chương trình CT-01 phiên bản 2026.1:

- Kỳ nguồn: K1-2027; kỳ đích: K2-2027.
- Khoản thu TH-101 đã xác nhận: 15.000.000 đồng, do sinh viên tự nộp.
- Nghĩa vụ học phí K1-2027 đã xác nhận và được phân bổ: 12.000.000 đồng.
- Sau đó phát sinh thêm 800.000 đồng thuộc một lần đăng ký lớp học phần ở K1-2027; khoản này được duyệt và tiền tự nộp được phép thanh toán.
- Sinh viên có yêu cầu hoàn 600.000 đồng được duyệt về nguyên tắc, tiền đang được giữ để chờ thực hiện.
- Chính sách CS-A/CK-2027 phiên bản 2 cho chuyển phần tự nộp còn đủ điều kiện sang K2-2027 của cùng chương trình.
- Học phí K2-2027 khi được xác nhận là 8.000.000 đồng.

Các số liệu chỉ thuộc một hồ sơ, một đơn vị quản lý và đồng VND. Không có nguồn tài trợ hay tranh chấp.

### 7.2. Diễn biến số dư

Đơn vị trong bảng: đồng.

| Sự kiện | Số dư K1 | Đang giữ để hoàn tại K1 | Khả dụng tự do tại K1 | Số dư K2 |
|---|---:|---:|---:|---:|
| Nhận TH-101 | 15.000.000 | 0 | 15.000.000 | 0 |
| Phân bổ học phí K1: 12.000.000 | 3.000.000 | 0 | 3.000.000 | 0 |
| Phân bổ khoản phát sinh: 800.000 | 2.200.000 | 0 | 2.200.000 | 0 |
| Giữ tiền cho yêu cầu hoàn: 600.000 | 2.200.000 | 600.000 | 1.600.000 | 0 |
| Chuyển CK-201: 1.600.000 sang K2 | 600.000 | 600.000 | 0 | 1.600.000 |
| Hoàn 600.000 thành công | 0 | 0 | 0 | 1.600.000 |
| Phân bổ 1.600.000 vào học phí K2 | 0 | 0 | 0 | 0 |

Lưu ý:

- Giữ tiền để hoàn chưa làm giảm số dư sổ theo dõi; nó chỉ giảm số có thể dùng cho hành động khác.
- Ngay sau chuyển CK-201, tổng số dư vẫn là 2.200.000 đồng: 600.000 ở K1 và 1.600.000 ở K2.
- Sau hoàn thành công, tổng số dư còn 1.600.000 đồng.
- Sau phân bổ kỳ đích, số dư chưa phân bổ bằng 0 nhưng học phí K2 vẫn còn phải nộp 6.400.000 đồng.
- Báo cáo thu tiền mới không cộng CK-201 thêm lần nữa.

Kiểm tra toàn chuỗi:

```text
Tiền thực nhận 15.000.000 =
    Đã dùng cho K1                 12.800.000
  + Đã hoàn                          600.000
  + Đã dùng cho K2                  1.600.000
  + Tiền chưa phân bổ                       0
```

Nếu yêu cầu hoàn thất bại trước khi được ngân hàng thực hiện, không ghi nhận “đã hoàn”. Phần 600.000 đồng vẫn ở K1, đang được giữ hoặc được giải phóng theo kết quả xử lý. Nó không tự động nhập vào CK-201 đã hoàn tất.

### 7.3. Bộ tiêu chí nghiệm thu cho hồ sơ CK-201

Đây là sản phẩm đầu ra để nghiệp vụ và đội kiểm thử cùng xác nhận, không phải quy chế áp dụng ngoài tình huống giả định:

| Mã | Cho trước | Khi | Kết quả phải có |
|---|---|---|---|
| A1 | TH-101 đã đối soát đúng SV-018, Cơ sở A, CT-01/K2026 và VND | Xác nhận khoản thu | Chỉ một khoản thu 15.000.000; thông báo ngân hàng lặp không tăng tiền |
| A2 | Hai nghĩa vụ K1 đã được duyệt, nguồn tự nộp được phép thanh toán | Phân bổ 12.000.000 và 800.000 | Còn 2.200.000 chưa phân bổ; từng dòng phân bổ liên kết nghĩa vụ và TH-101 |
| A3 | Yêu cầu hoàn có 600.000 đã giữ | Đề nghị chuyển toàn bộ phần đủ điều kiện | Chỉ cho giữ 1.600.000 cho CK-201; không dùng lại 600.000 đang giữ để hoàn |
| A4 | Chính sách CS-A/CK-2027 v2 có hiệu lực theo ngày duyệt, kỳ đích hợp lệ | Duyệt và ghi CK-201 | K1 giảm 1.600.000, K2 tăng 1.600.000, cùng mã CK-201 và nguồn TH-101; không tăng thu tiền mới |
| A5 | CK-201 đã ghi nhưng yêu cầu hoàn chưa thành công | Ngân hàng báo hoàn thất bại trước thực hiện | K1 vẫn còn 600.000, trạng thái giữ theo kết quả xử lý; không sửa CK-201 hoặc báo đã hoàn |
| A6 | Nhánh chính có hoàn 600.000 thành công và học phí K2 là 8.000.000 | Phân bổ 1.600.000 tại K2 | Số dư chưa phân bổ bằng 0; học phí K2 còn nợ 6.400.000; toàn chuỗi khớp 15.000.000 |

Hồ sơ quyết định chuyển phải trả được tối thiểu: mã CK-201, người học/hồ sơ, cơ sở, khóa và chương trình áp dụng, kỳ nguồn/đích, TH-101, số tiền 1.600.000 VND, chính sách v2, căn cứ ngày duyệt, người duyệt và kết quả ghi hai phía. Khi mới giữ tiền mà chưa ghi xong, chưa hiển thị kết quả “đã chuyển”.

### 7.4. Vì sao chọn thiết kế này?

1. **Tách giữ tiền khỏi chi tiền:** giữ 600.000 cho hoàn chỉ hạn chế quyền sử dụng, chưa chứng minh tiền đã ra khỏi ngân hàng. Nhờ vậy nhánh hoàn thất bại không làm mất số dư hoặc phải tạo một khoản thu giả để bù.
2. **Tách chuyển khỏi phân bổ:** CK-201 đưa 1.600.000 sang phạm vi K2; sự kiện phân bổ mới làm giảm học phí 8.000.000. Màn hình vì thế không được báo học phí K2 đã trả đủ chỉ vì chuyển kỳ thành công.
3. **Giữ nguồn và phiên bản quyết định:** liên kết TH-101, chương trình theo khóa và chính sách v2 giúp truy ngược khi có hủy đăng ký hoặc thu hồi khoản thu. Thay chính sách sau này không âm thầm đổi CK-201 đã đối soát.

## 8. Khi nghĩa vụ và khoản thu thay đổi sau chuyển

### 8.1. Hủy lần đăng ký làm giải phóng tiền

Giả sử một khoản học phí 1.200.000 đồng đã được thanh toán cho lần đăng ký DK-501 trong lớp học phần LHP-31. Quyết định hủy đăng ký chỉ cho giảm 900.000 đồng theo chính sách đang áp dụng.

Cần ghi giảm nghĩa vụ 900.000 đồng và giải phóng đúng phần phân bổ tương ứng. Không giải phóng toàn bộ 1.200.000 đồng. Phần 300.000 đồng còn lại vẫn là nghĩa vụ đã được thanh toán nếu quyết định quy định như vậy.

Khoản 900.000 đồng được giải phóng phải giữ dấu vết đến nguồn tiền gốc. Nếu nguồn gốc là tài trợ có giới hạn, nó không trở thành tiền tự nộp chỉ vì đăng ký đã bị hủy.

Nếu lần đăng ký chưa được thanh toán, giảm khoản phải thu chỉ làm giảm số nợ. Không cộng thêm 900.000 đồng tiền mặt vào số dư.

### 8.2. Thu hồi hoặc đảo khoản thu đã dùng ở kỳ sau

Một giao dịch ngân hàng có thể bị xác định là trùng, ghi sai hoặc bị thu hồi sau khi số dư đã chuyển và phân bổ. Không xóa khoản thu gốc rồi để các phân bổ mất nguồn.

Cần xác định chuỗi:

```text
Khoản thu gốc → số dư nguồn → chuyển kỳ → số dư đích → phân bổ nghĩa vụ
```

Sau đó lập các nghiệp vụ đảo hoặc điều chỉnh liên kết theo thẩm quyền. Nếu tiền đã dùng để thanh toán học phí kỳ đích, nghĩa vụ có thể phải mở lại hoặc phát sinh khoản cần thu hồi theo quyết định của cơ sở. Không tự giảm số dư của một nguồn tài trợ khác để bù.

### 8.3. Khoản phải thu kỳ nguồn đến sau khi chuyển

Khoản phí đến muộn không phải lý do sửa ngược mã chuyển đã hoàn tất. Có thể cần thu bổ sung, đề nghị điều chuyển lại hoặc dùng nguồn khác, tùy chính sách.

Quy trình cần lưu thời điểm chốt cũ, thời điểm nghĩa vụ mới được duyệt và người quyết định cách xử lý. Nếu được chuyển lại, tạo giao dịch mới liên kết giao dịch cũ và kiểm tra số tiền tại kỳ đích còn khả dụng hay đã dùng.

### 8.4. Bảo lưu, thôi học và tốt nghiệp

Trạng thái đào tạo thay đổi có thể làm mất điều kiện chuyển sang kỳ kế tiếp, nhưng không tự xóa quyền lợi tài chính.

- **Bảo lưu:** xác định kỳ đích chưa có hay chỉ chưa mở, thời gian giữ tiền và điều kiện dùng lại.
- **Thôi học:** xác định quyền hoàn hoặc khấu trừ, người nhận tiền và các nghĩa vụ còn lại.
- **Tốt nghiệp:** phân biệt hoàn tất học thuật với hoàn tất đối soát tài chính; tiền dư vẫn cần được xử lý.

Mọi thời hạn, điều kiện chuyển đổi hoặc xử lý tiền chưa nhận phải theo chính sách có căn cứ. Không tự đặt quy tắc “quá một năm thì mất số dư”.

## 9. Dữ liệu và trạng thái cần giữ

### 9.1. Hồ sơ nguồn và dòng phân bổ

Một bản ghi số dư tối thiểu cần có:

| Nhóm | Dữ liệu cần giữ |
|---|---|
| Định danh | Mã người học, hồ sơ đào tạo, cơ sở, đơn vị quản lý, đồng tiền |
| Nguồn gốc | Khoản thu hoặc điều chỉnh gốc, người nộp, kênh nhận, mã đối soát |
| Phạm vi | Kỳ nguồn, chương trình, loại phí được dùng, điều kiện tài trợ |
| Giá trị | Số ban đầu, đã phân bổ, đã chuyển, đã hoàn, đang giữ, còn lại |
| Chính sách | Mã và phiên bản, căn cứ chọn hiệu lực, quyết định ngoại lệ nếu có |
| Truy vết | Mã phân bổ, mã chuyển, mã hoàn, sự kiện đảo và người phê duyệt |

Một giao dịch chuyển có thể sử dụng nhiều nguồn tiền. Khi đó cần dòng chi tiết cho từng nguồn để bảo toàn giới hạn và quyền hoàn. Không gộp tất cả thành một con số không thể truy ngược.

Không đồng nhất “mã khoản thu”, “mã giao dịch ngân hàng” và “mã chuyển kỳ”. Chúng định danh các sự kiện khác nhau.

### 9.2. Trạng thái chuyển kỳ và trạng thái hoàn

Một luồng chuyển kỳ có thể là:

```mermaid
flowchart TD
    A["Đề nghị chuyển kỳ"] --> B["Kiểm tra nguồn, nghĩa vụ và chính sách"]
    B -->|Đủ điều kiện| C["Giữ số tiền dự kiến chuyển"]
    B -->|Không đủ điều kiện| R["Từ chối và lưu lý do"]
    C --> D["Phê duyệt theo thẩm quyền"]
    D -->|Được duyệt| E["Kiểm tra lại số dư và ghi hai phía"]
    C -->|Hủy trước khi ghi| X["Giải phóng đúng khoản giữ"]
    D -->|Từ chối| X
    E -->|Hoàn tất| F["Đã ghi chuyển với cùng mã liên kết"]
    E -->|Chưa hoàn tất| P["Chờ xử lý có kiểm soát, không dùng lại tiền"]
    F --> G["Thông báo và đối chiếu nguồn, đích, tổng"]
```

Thứ tự giữ tiền và phê duyệt có thể khác theo thiết kế, nhưng mọi lần ghi chuyển đều phải bảo đảm tiền chưa bị sử dụng ở nơi khác. Từ chối hoặc hủy phải giải phóng đúng khoản giữ.

“Đã ghi chuyển” là kết quả đã tác động số dư. Nếu cần đảo sau đó, tạo sự kiện đảo liên kết, không chuyển trạng thái về nháp để thực hiện lại tùy ý.

Yêu cầu hoàn có luồng riêng. “Đã duyệt hoàn” không đồng nghĩa “tiền đã rời ngân hàng”, cũng không đồng nghĩa “người nhận đã nhận”. Trạng thái nghiệp vụ phải phản ánh mức xác nhận thực có từ kênh thanh toán.

## 10. Kiểm soát để một đồng tiền không được dùng hai lần

Các điều kiện sau phải được bảo đảm trong mỗi lần ghi sổ nghiệp vụ:

1. Không phân bổ, chuyển hoặc hoàn vượt phần còn lại được phép sử dụng của từng nguồn.
2. Không vừa giữ tiền cho hoàn vừa coi cùng phần tiền đó là khả dụng để chuyển.
3. Mỗi sự kiện từ kênh thanh toán chỉ tạo tác động tiền một lần, kể cả khi thông báo đến lặp.
4. Mỗi lần chuyển có hai phía cân bằng, cùng đồng tiền và cùng mã liên kết.
5. Không cộng các đồng tiền khác nhau thành một số dư; quy đổi, nếu được phép, là nghiệp vụ riêng.
6. Không đổi người hưởng, đơn vị quản lý hoặc giới hạn nguồn chỉ bằng cách đổi kỳ.
7. Điều chỉnh có dấu vết đến bản gốc, lý do và thẩm quyền; không xóa lịch sử.
8. Khoản thu bị đảo sau khi dùng phải tạo ngoại lệ có người xử lý, không tự bỏ qua.
9. Chỉ số dư đã ghi nhận hợp lệ mới được đưa vào kết quả; giao dịch chờ phải được trình bày riêng.

Khi hai tác vụ cùng nhìn thấy 1.000.000 đồng còn lại, một tác vụ muốn hoàn 700.000 đồng và tác vụ kia muốn chuyển 800.000 đồng, không thể cho cả hai thành công. Tại thời điểm giữ hoặc ghi tiền, hệ thống phải kiểm tra và cập nhật như một thao tác thống nhất. Tác vụ đến sau nhận kết quả không đủ tiền, hoặc chuyển sang chờ xử lý lại theo quy định.

Người nhập đề nghị, người duyệt và người đối soát nên được phân quyền phù hợp với mức rủi ro. Ngoại lệ không chỉ là một ô ghi chú; cần biết ai cho phép, căn cứ gì và số tiền nào chịu ảnh hưởng.

## 11. Báo cáo đủ để giải thích với người học

Màn hình không nên chỉ có “công nợ: -1.600.000”. Nên cho thấy:

- Tổng nghĩa vụ còn chưa thanh toán, chia theo khoản và hạn.
- Số dư tiền tự nộp và số dư nguồn có giới hạn.
- Phần đang giữ, lý do và giao dịch liên quan.
- Số đã chuyển, kỳ nguồn, kỳ đích và ngày hiệu lực.
- Số được dùng cho từng loại nghĩa vụ.
- Yêu cầu hoàn đang xử lý và khoản hoàn đã hoàn tất.

Có ít nhất ba góc đối chiếu:

| Góc nhìn | Nội dung cần khớp |
|---|---|
| Thu tiền | Khoản thực nhận, khoản bị đảo và khoản hoàn với kênh thanh toán |
| Sử dụng tiền | Phân bổ, giải phóng, giữ chỗ, chuyển vào và chuyển ra theo nguồn |
| Nghĩa vụ đào tạo | Phải thu, điều chỉnh và thanh toán theo kỳ, lần đăng ký hoặc lần thi |

Chốt kỳ không có nghĩa là ghi thêm một khoản thu giả vào kỳ sau. Báo cáo kỳ đích phải tách số dư nhận chuyển từ kỳ trước với tiền mới nộp trong kỳ.

Cũng cần xác định báo cáo là “tại thời điểm chốt” hay “đã cập nhật các điều chỉnh đến hiện tại”. Hai báo cáo có thể khác số mà đều đúng phạm vi; phải hiển thị thời điểm và căn cứ thay vì sửa im lặng bản đã đối soát.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chuyển tất cả số dư 2.200.000 trong ví dụ CK-201 | Bỏ qua 600.000 giữ để hoàn, khiến cùng tiền được cam kết hai lần | Loại khoản giữ trước khi tính; đề nghị chuyển chỉ 1.600.000 và kiểm tra lại khi ghi |
| Coi ảnh chụp chuyển khoản là tiền khả dụng | Nhầm chứng từ người nộp với xác nhận kênh thu; có thể chuyển tiền chưa thực nhận | Giữ trạng thái chờ đối soát, chỉ tăng số dư sau xác nhận hợp lệ và ghép đúng người hưởng |
| Báo cáo thu K2 cộng thêm 1.600.000 nhận chuyển | Nhầm chuyển nội bộ với lần nộp mới; tổng thu toàn trường tăng giả | Tách cột nhận chuyển và tiền thu mới, đối chiếu mã chuyển ra/vào cùng giá trị |
| Cộng tiền tài trợ vào tiền tự nộp để bù học phí bất kỳ | Mất giới hạn nguồn; vừa che nợ thật vừa dùng sai mục đích tài trợ | Giữ dòng theo nguồn, chỉ phân bổ/chuyển khi loại phí và kỳ đích đều được phép |
| Hủy lần đăng ký chưa trả phí rồi tăng số dư tiền mặt | Nhầm giảm khoản phải thu với giải phóng tiền đã thanh toán; sinh quyền hoàn không có nguồn | Nếu chưa phân bổ tiền thì chỉ giảm nợ; nếu đã trả thì giải phóng đúng số được duyệt, về nguồn gốc |
| Lấy chính sách mới nhất tính lại CK-201 đã hoàn tất | Không lưu phiên bản tại thời điểm quyết định, làm lịch sử không khớp báo cáo đã chốt | Giữ v2 và căn cứ chọn hiệu lực; nếu có hồi tố phải lập điều chỉnh được duyệt, liên kết giao dịch gốc |

## Bài thực hành

Các bài độc lập, không cộng dồn dữ kiện giữa các cơ sở. Mọi chính sách trong đề là giả định đã được cơ sở tương ứng phê duyệt.

### Bài 1. Phân biệt chuyển kỳ với thu tiền và trả nợ

Cơ sở C có SV-101, khóa K2026, chương trình CT-C/2026.1. Khoản tự nộp đã xác nhận là 9.000.000 VND; học phí K1 đã phân bổ 7.000.000. Không có khoản giữ hay giới hạn. Chính sách C/CK v1, chọn theo ngày duyệt, cho chuyển toàn bộ phần còn lại sang K2 cùng chương trình. Học phí K2 đã xác nhận 5.000.000.

**Đầu ra:** tính số chuyển; lập số dư K1/K2 ngay sau chuyển và sau phân bổ hết tiền chuyển vào học phí K2; xác định nợ K2 còn lại và số tiền thu mới của toàn chuỗi.

### Bài 2. Khoản bị giữ, tài trợ và phí phát sinh muộn

Tại Cơ sở B, người học SV-042 thuộc khóa K2026, áp dụng CT-B/2026.1 cho cả hai kỳ; mọi khoản dưới đây cùng đồng VND:

1. Sau mọi phân bổ đã xác nhận của kỳ nguồn, còn 4.000.000 đồng tiền tự nộp chưa phân bổ.
2. Trong phần tự nộp đó, 700.000 đồng đã giữ cho yêu cầu hoàn đang xử lý.
3. Có thêm 1.200.000 đồng từ nguồn tài trợ, chỉ dùng cho phí thực hành kỳ nguồn; thỏa thuận không cho chuyển kỳ.
4. Một khoản phí kỳ nguồn 500.000 đồng mới được duyệt, được phép thanh toán từ tiền tự nộp và phải thanh toán trước khi chuyển.
5. Có ảnh chụp chuyển khoản thêm 900.000 đồng, ngân hàng chưa xác nhận.
6. Chính sách B/CK phiên bản 3 cho chuyển phần tự nộp còn lại sang kỳ kế tiếp của cùng chương trình. Phiên bản được xác định theo ngày phê duyệt chuyển.

**Đầu ra cần xác định:**

- Số tiền tự nộp đủ điều kiện chuyển sau khi xử lý khoản phải thu mới.
- Số dư ở kỳ nguồn ngay sau khi chuyển, trước khi yêu cầu hoàn hoàn tất.
- Những khoản không được tính vào tiền chuyển và lý do.
- Cách truy vết nếu lần đăng ký tạo ra khoản phí 500.000 đồng sau đó được hủy và được giảm toàn bộ phí.

### Bài 3. Hai tác vụ cùng muốn dùng một số dư

Cơ sở D có SV-103, khóa K2026, chương trình CT-D/2026.1, còn 1.000.000 VND tự nộp đã xác nhận, không nợ và không bị giữ. Chính sách D/CK v2 theo ngày duyệt cho chuyển sang K2 cùng chương trình; chính sách D/HT v1 cho hoàn về người nộp sau phê duyệt. Đề nghị hoàn R-01 muốn giữ 700.000, CK-01 muốn giữ 800.000. Quy tắc của cơ sở: tác vụ đến trước giữ đủ số đề nghị như một thao tác thống nhất; tác vụ đến sau bị từ chối nếu không còn đủ, không tự chia nhỏ.

**Đầu ra:** lập bảng cho hai thứ tự R-01 trước và CK-01 trước, ghi khoản giữ thành công, khả dụng còn lại và kết quả tác vụ sau. Nêu cách xử lý nếu đề nghị giữ thành công bị hủy trước khi thực hiện và nếu thông báo kết quả đến lặp.

### Bài 4. Học lại và công nhận tín chỉ không làm mất nguồn tiền

Tại Cơ sở E, SV-104 thuộc khóa K2026, chương trình CT-E/2026.1. Lần đăng ký cũ DK-OLD của học phần HP-10 ở K1 có nghĩa vụ 1.500.000 VND đã được thanh toán đủ bằng nguồn tài trợ TT-01; không có số dư chưa phân bổ khác. Quyết định công nhận tín chỉ CN-01 được duyệt cho đúng chương trình này, kèm quyết định giảm 900.000 phí DK-OLD. Thỏa thuận TT-01 chỉ cho dùng tiền giải phóng cho phí thực hành K1, không cho chuyển kỳ và không cho hoàn về tài khoản sinh viên. Chính sách E/ĐC v3 theo ngày duyệt áp dụng cho quyết định giảm này.

Lần đăng ký học lại DK-NEW, lớp học phần LHP-20 của cùng HP-10 ở K2, đang có học phí được duyệt 1.200.000 và chưa trả. Hồ sơ học vụ đang kiểm tra việc hủy DK-NEW sau công nhận tín chỉ, chưa có quyết định hủy hoặc giảm phí cho DK-NEW. Giữ nguyên trạng thái này khi tính, không tự kết luận học lại còn cần thiết hay không.

**Đầu ra:** lập bảng sau điều chỉnh cho nghĩa vụ/phân bổ DK-OLD, số dư TT-01, số được chuyển sang K2, nợ DK-NEW; đề xuất dữ liệu truy vết tối thiểu và thông báo không gây hiểu lầm cho sinh viên.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án 4 bài thực hành</summary>

**Bài 1.** Còn 9.000.000 − 7.000.000 = **2.000.000 VND** được chuyển. Sau chuyển: K1 bằng 0, K2 có 2.000.000 chưa phân bổ; nợ K2 vẫn 5.000.000 vì chưa phân bổ. Sau phân bổ: K2 không còn tiền chưa phân bổ, nợ K2 còn **3.000.000**. Thu tiền mới của toàn chuỗi chỉ **9.000.000**, không phải 11.000.000; chuyển kỳ không phải thu thêm.

**Bài 2.**

- Tiền tự nộp đủ điều kiện chuyển: 4.000.000 − 700.000 − 500.000 = **2.800.000 đồng**.
- Ngay sau chuyển, kỳ nguồn còn **1.900.000 đồng** trên sổ theo dõi: 700.000 đồng giữ để hoàn và 1.200.000 đồng tài trợ bị giới hạn.
- Ảnh chuyển khoản 900.000 đồng không tạo số dư đã xác nhận.
- Phần tài trợ không chuyển và cũng không tự được hoàn cho sinh viên; phải xử lý theo thỏa thuận tài trợ.
- Nếu khoản phí 500.000 đồng đã thanh toán được giảm toàn bộ, cần ghi giảm nghĩa vụ và giải phóng 500.000 đồng từ phân bổ gắn với đúng lần đăng ký. Đây không phải khoản thu mới.
- Phần được giải phóng quay về nguồn tự nộp tương ứng. Việc chuyển tiếp phần này cần quyết định mới theo chính sách áp dụng, không cộng vào giao dịch 2.800.000 đồng đã hoàn tất.

**Bài 3.**

| Thứ tự | Khoản giữ thành công | Khả dụng sau giữ | Kết quả tác vụ đến sau |
|---|---:|---:|---|
| R-01 trước | 700.000 cho hoàn | 300.000 | CK-01 bị từ chối vì cần 800.000 |
| CK-01 trước | 800.000 cho chuyển | 200.000 | R-01 bị từ chối vì cần 700.000 |

Giữ tiền chưa giảm tổng số dư sổ 1.000.000. Nếu đề nghị đã giữ bị hủy trước thực hiện, giải phóng đúng khoản giữ về khả dụng; tác vụ từng bị từ chối chỉ được xét lại bằng yêu cầu hợp lệ, không tự coi đã thành công. Thông báo lặp phải tra mã đề nghị/sự kiện, không tạo khoản giữ hay ghi chuyển/hoàn lần hai. Hai tác vụ không thể cùng thành công vì tổng 1.500.000 vượt nguồn hiện có.

**Bài 4.**

| Chỉ tiêu sau điều chỉnh | Kết quả |
|---|---:|
| Nghĩa vụ DK-OLD còn hiệu lực | 600.000 |
| Tiền TT-01 còn phân bổ cho DK-OLD | 600.000 |
| TT-01 được giải phóng, chưa phân bổ | 900.000 |
| Đủ điều kiện chuyển sang K2 | 0 |
| Nợ DK-NEW vẫn chưa thanh toán | 1.200.000 |

Giảm 900.000 ở DK-OLD chỉ giải phóng tiền đã thanh toán từ TT-01, không tạo thu mới và không đổi nó thành tiền tự nộp. Cần lưu SV-104, CT-E/2026.1 và khóa K2026, DK-OLD/LHP cũ/HP-10/K1, CN-01, quyết định giảm phí, nguồn TT-01, phân bổ được giải phóng, chính sách E/ĐC v3, người duyệt và thời điểm hiệu lực; DK-NEW/LHP-20/K2 được giữ riêng. Thông báo nên ghi “Có 900.000 nguồn tài trợ chỉ dùng phí thực hành K1, không chuyển K2; DK-NEW còn phải thanh toán 1.200.000, đang chờ quyết định học vụ”. Không báo “còn nợ ròng 300.000”, vì hai khoản không được bù cho nhau và chưa có quyết định thay đổi DK-NEW.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao có số dư chưa phân bổ mà người học vẫn có thể có học phí quá hạn?
2. Điểm khác nhau giữa giữ tiền để hoàn và hoàn tiền thành công là gì?
3. Khi nào giảm nghĩa vụ không làm tăng tiền chưa phân bổ?
4. Vì sao mã học phần không đủ để truy vết khoản phí được giảm sau hủy đăng ký hoặc học lại?
5. Nếu một khoản phải thu kỳ nguồn đến sau CK-201, có nên sửa số chuyển cũ cho khớp không? Vì sao?
6. Chính sách v3 mới có hiệu lực thì giao dịch đã dùng v2 phải được xử lý thế nào?

### Đáp án gợi ý tự kiểm tra

<details>
<summary>Mở đáp án 6 câu tự kiểm tra</summary>

1. Số dư có thể bị giới hạn mục đích, chưa được phân bổ hoặc đang giữ. Chỉ phân bổ hợp lệ vào đúng nghĩa vụ mới làm giảm nợ; không lấy số tổng để kết luận đã trả đủ.
2. Giữ tiền chỉ giảm khả dụng cho hành động khác, chưa giảm số dư sổ. Hoàn thành công theo xác nhận thực có của kênh chi mới làm giảm số dư, nên hai trạng thái không được ghi nhận như nhau.
3. Khi nghĩa vụ chưa được thanh toán, giảm nghĩa vụ chỉ giảm nợ. Không có phân bổ tiền gốc để giải phóng thì không được tạo ra một số dư tiền mặt.
4. Cùng học phần có thể có nhiều lớp học phần, kỳ, lần đăng ký và lần thi. Cần định danh đúng lần tạo nghĩa vụ cùng chương trình áp dụng cho khóa; nếu chỉ dùng mã học phần có thể giải phóng nhầm tiền của lần học mới.
5. Không sửa im lặng CK-201 đã hoàn tất. Phải ghi nghĩa vụ đến muộn và xử lý bằng thu bổ sung hoặc nghiệp vụ điều chỉnh/chuyển lại mới nếu chính sách cho phép; giữ nguyên thời điểm chốt và dấu vết đối soát trước đó.
6. Giữ tham chiếu v2 đã áp dụng và căn cứ chọn hiệu lực. Chỉ khi có quyết định hồi tố đúng thẩm quyền mới lập điều chỉnh liên kết, vì dùng v3 tính lại lịch sử tự động sẽ làm sai căn cứ của giao dịch cũ.

</details>

## Checklist nghiệm thu

- [ ] Mỗi số dư truy được người hưởng, hồ sơ đào tạo, cơ sở quản lý, nguồn gốc và đồng tiền.
- [ ] Nghĩa vụ theo lần đăng ký/lần thi tham chiếu đúng lớp học phần, kỳ học và chương trình áp dụng cho khóa.
- [ ] Ảnh chuyển khoản, tiền chờ ghép người hưởng và khoản thu chưa đối soát không làm tăng khả dụng đã xác nhận.
- [ ] Bảng tính tiền chuyển loại đúng khoản giữ, tranh chấp và giới hạn tài trợ, không trừ trùng một phần tiền.
- [ ] Giao dịch lưu mã/phiên bản chính sách, căn cứ chọn hiệu lực và thẩm quyền của đúng cơ sở.
- [ ] Hai tác vụ hoàn/chuyển cạnh tranh không thể giữ vượt nguồn, và hủy trước thực hiện giải phóng đúng số đã giữ.
- [ ] Chuyển ra/vào cân bằng theo cùng mã, nguồn và đồng tiền; không báo hoàn tất nếu hai phía chưa khớp.
- [ ] Báo cáo kỳ đích tách tiền mới thu với số nhận chuyển và tách số dư khỏi nghĩa vụ chưa thanh toán.
- [ ] Hủy đăng ký, công nhận tín chỉ hoặc phúc khảo chỉ đổi nghĩa vụ/số dư khi có điều chỉnh tài chính hợp lệ; không sửa nhầm lần học khác.
- [ ] Giao dịch lặp không tăng tiền lần hai; đảo hoặc điều chỉnh giữ liên kết bản gốc, lý do và người duyệt.
- [ ] Thông báo người học tách số bị giới hạn, số đang giữ, số chuyển được và nợ còn lại với thời điểm chốt rõ ràng.

## Kết luận

Khoản nộp thừa chỉ có ý nghĩa khi biết tiền của ai, từ nguồn nào, đã dùng cho nghĩa vụ nào và còn được phép dùng vào đâu. Chuyển kỳ cần bảo toàn nguồn tiền, quyền lợi, giới hạn sử dụng và lịch sử chính sách, không chỉ mang một con số sang cột kỳ mới.

Mô hình tốt cho phép giải thích từng đồng tiền từ lúc nhận đến lúc phân bổ, chuyển hoặc hoàn, đồng thời giữ riêng sự thật về nghĩa vụ đào tạo. Nhờ đó, thay đổi lần đăng ký, phát sinh lần thi hay chuyển trạng thái sinh viên không làm số dư bị dùng hai lần hoặc mất căn cứ.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây dùng để đối chiếu cách các cơ sở quản lý số dư có và tiền nộp thừa, không phải chính sách mặc định cho trường tại Việt Nam. Khi triển khai, phải dùng quy chế đã được cơ sở của người học phê duyệt và lưu phiên bản/ngày hiệu lực; mã chính sách trong các bài tập chỉ là giả định.

1. **Harvard University Student Financial Services – Methods of Payment, mục Overpayments.** Tra cứu cách phân biệt tiền trả dư/trùng, phạm vi chi phí giáo dục và cách xử lý nguồn tiền gốc khi hoàn hoặc dùng cho khoản được lập hóa đơn sau này. [Tài liệu chính thức Harvard](https://sfs.harvard.edu/methods-payment).
2. **Cornell University Office of the Bursar – Direct Deposit and Student Refunds.** Tra cứu điều kiện hoàn số dư có, việc xem xét khoản nợ còn lại và cách xử lý khoản chuyển quốc tế nộp thừa về nguồn ban đầu. [Tài liệu chính thức Cornell](https://bursar.cornell.edu/students-parents/deposit-refunds).
3. **University of Michigan Finance – Refunds.** Tra cứu quy trình kiểm tra số dư có trước khi hoàn, giúp xây dựng bước xác minh quyền hoàn thay vì coi mọi số dư có là tiền được chi ngay. [Tài liệu chính thức Michigan](https://finance.umich.edu/finops/student/refunds).
