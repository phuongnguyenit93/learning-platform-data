# Bảo lãnh theo đoàn hoặc doanh nghiệp nhưng đối chiếu theo từng người

> **Trọng tâm bài học:** Thiết kế bảo lãnh theo đoàn bằng cách kiểm tra đồng thời trần đoàn và trần từng người, rồi đối chiếu từng dòng phí với đúng bên thực trả. **Nguyên tắc cốt lõi:** Tổng đoàn chỉ được tổng hợp từ các dòng cá nhân đã kiểm chứng; hạn mức, tiền thu, nghĩa vụ hoàn và quyền xem dữ liệu luôn được quản lý riêng, không tự bù chéo giữa các thành viên.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt danh sách đoàn, cam kết theo người, giữ chỗ hạn mức, phân bổ trách nhiệm và khoản thu đã đối chiếu qua các trạng thái riêng.
2. Tính số đã dùng, đang giữ và còn có thể phân bổ theo cả trần đoàn lẫn mức tối đa của một cá nhân, kể cả khi có yêu cầu đồng thời.
3. Lập bảng đối chiếu theo người từ khoản thu gộp, chỉ ra khoản chưa phân bổ, khoản còn phải trả và khoản còn phải hoàn mà không bù chéo.
4. Thiết kế đường đi hủy dịch vụ đã thu tiền với bản đảo có liên kết, nghĩa vụ hoàn theo bên thực trả và xử lý lặp không phát sinh thêm số tiền.
5. Viết tiêu chí nghiệm thu cho lịch trùng, gộp hồ sơ đã phê duyệt và sửa kết quả có phiên bản mà không tự tăng hạn mức hoặc sửa viện phí.
6. Kiểm chứng quyền xem và xuất bản kê theo cá nhân bằng các tình huống cho phép và từ chối trên dữ liệu giả lập.

## 1. Vấn đề nghiệp vụ: một đầu mối không có nghĩa là một khoản nợ chung

Một cơ sở y tế có thể tiếp nhận danh sách do đầu mối đoàn gửi tới, sử dụng một mã chương trình và nhận một khoản thanh toán gộp. Tuy nhiên, người trong danh sách vẫn là các cá nhân khác nhau, có hồ sơ người bệnh, lượt khám, dịch vụ phát sinh và phần phải trả khác nhau. Nếu hệ thống chỉ quản lý một dòng “đoàn được bảo lãnh 5 triệu”, cơ sở sẽ khó trả lời ai được sử dụng bao nhiêu, phần nào đang chờ xác nhận, ai đã trả tiền và cần hoàn lại cho ai khi hủy dịch vụ.

Nguyên tắc của bài học là: **tổ chức đầu vào theo đoàn, xác lập trách nhiệm theo từng người, phân bổ đến từng dòng dịch vụ và đối chiếu tiền theo đúng bên thực trả**. Danh sách đoàn không tự tạo quyền lợi bảo hiểm, không phải chứng từ thu tiền và không cho đầu mối đoàn quyền xem hồ sơ của từng thành viên.

Bài học thuộc phạm vi vận hành cơ sở y tế: từ đặt lịch, tiếp nhận, quản lý lượt khám, ghi nhận dịch vụ đến viện phí và đối chiếu bảo lãnh. Không nhắc lại kỹ thuật BA nền tảng; trọng tâm là những quyết định và ràng buộc đặc thù của tình huống bảo lãnh theo đoàn.

> Tất cả mã, con người, chương trình, số tiền và quy tắc dưới đây đều là dữ liệu giả lập để kiểm chứng thiết kế. “Bên bảo lãnh” là vai trò giả lập BL-X, không phải doanh nghiệp hoặc đơn vị bảo hiểm có thật. Đây không phải căn cứ xác định quyền lợi bảo hiểm, hướng dẫn chia sẻ dữ liệu cho người sử dụng lao động, tư vấn pháp lý, tư vấn tài chính hoặc hướng dẫn chẩn đoán, điều trị. Không kết nối cổng thanh toán, không thực hiện chuyển tiền và không sử dụng hồ sơ người thật.

## 2. Những đối tượng không được gộp làm một

| Đối tượng | Câu hỏi nó trả lời | Không được suy ra chỉ từ đối tượng này |
|---|---|---|
| Chương trình/đợt đoàn | Danh sách và quy tắc giả lập này thuộc đợt nào, phiên bản nào? | Tất cả người trong danh sách đã được duyệt bảo lãnh |
| Dòng thành viên đoàn | Đầu mối gửi mã thành viên nào, cần đối chiếu với cá nhân nào? | Đã xác định đúng hồ sơ người bệnh hoặc có quyền xem dữ liệu cá nhân |
| Hồ sơ người bệnh | Các thông tin định danh đang được quản lý cho cá nhân nào? | Cá nhân có lịch hẹn, có lượt khám hoặc có hạn mức mới |
| Lịch hẹn | Dự kiến tiếp nhận người nào, ở đâu, vào khung nào? | Đã sử dụng dịch vụ, đã được bảo lãnh hoặc đã phát sinh khoản phải thu |
| Lượt khám | Lần tiếp nhận thực tế nào đang được xử lý? | Mọi chỉ định trong lượt đều được bảo lãnh |
| Chỉ định/dòng dịch vụ | Đơn vị nghiệp vụ đã yêu cầu hoặc ghi nhận dịch vụ nào? | Đã có kết quả, đã thu tiền hoặc bên bảo lãnh đã chấp nhận dòng đó |
| Kết quả và phiên bản kết quả | Sản phẩm nghiệp vụ nào được trả, có sửa đổi và nguồn gốc ra sao? | Có quyền gửi kết quả cho đầu mối đoàn; sửa kết quả đồng nghĩa sửa viện phí |
| Cam kết bảo lãnh theo người | Bên giả lập chấp nhận trách nhiệm nào, cho cá nhân và phạm vi nào? | Tiền đã về hoặc cam kết áp dụng cho các cá nhân khác |
| Phân bổ trách nhiệm | Mỗi dòng phí hợp lệ được chia cho những bên nào, bao nhiêu? | Các bên đã thực trả đúng phần được phân bổ |
| Khoản thu và đối chiếu | Tiền ghi nhận thuộc người trả nào, được gán cho nghĩa vụ nào? | Được tự bù thiếu của người này bằng tiền hoặc hạn mức của người khác |

Một cá nhân có thể có nhiều lượt trong cùng đợt. Một lượt có thể có nhiều dịch vụ và nhiều phiên bản phân bổ. Một khoản thanh toán gộp có thể đối chiếu với nhiều cá nhân nhưng phải có các dòng phân bổ rõ ràng. Cấu trúc nhiều-nhiều này không làm mất khóa theo người.

Trong mô hình, `person_ref` là khóa cá nhân nội bộ đã được xác nhận; `member_ref` là dòng thành viên của một đợt. Không dùng riêng họ tên, vị trí trong bảng tính hoặc số thứ tự nhập làm khóa nối tài chính. Các mã ngắn trong bài chỉ là token học tập, không phải định danh thật.

## 3. Tách bốn lớp quyết định

### 3.1. Danh sách đầu vào

Đầu mối đoàn gửi danh sách và thông tin chương trình. Danh sách chỉ là **dữ kiện đầu vào chờ kiểm tra**, kể cả khi tệp có cột “được bảo lãnh”. Hệ thống tiếp nhận ghi nhận nguồn, phiên bản, thời điểm nhận và trạng thái xử lý từng dòng, không tự diễn giải nội dung thành lệnh duyệt, quyền truy cập hoặc lệnh thanh toán.

Các lỗi thường gặp gồm trùng dòng, token không tồn tại, một token bị gắn hai hồ sơ, tên giống nhau hoặc tệp cập nhật thiếu một người. Bản cập nhật không mặc nhiên là yêu cầu xóa người bị thiếu; phải có loại sự kiện rõ ràng như thêm, sửa hoặc đề nghị loại khỏi đợt.

### 3.2. Xác nhận cam kết theo người

Bộ phận được phân quyền xác nhận riêng từng người: phiên bản chương trình, phạm vi lượt/dịch vụ, mức tối đa giả lập, điều kiện loại trừ nghiệp vụ, thời hạn áp dụng, bằng chứng phê duyệt và trạng thái hiện tại. Cam kết này phải gắn được với cá nhân đã xác nhận đúng, không chỉ với một ô trong danh sách.

Trong thực hành, trạng thái “cần bổ sung” của một thành viên không làm các thành viên hợp lệ khác trở thành không hợp lệ. Ngược lại, nếu dữ kiện cấp đoàn như tổng trần hoặc nguồn phê duyệt chưa được xác nhận thì không được dùng chúng để duyệt bất kỳ dòng nào. Phân biệt lỗi cấp đoàn với lỗi cấp người giúp tránh duyệt dây chuyền hoặc chặn cả đoàn không cần thiết.

### 3.3. Giữ chỗ và phân bổ trách nhiệm

Giữ chỗ hạn mức cho một người là cách ngăn nhiều lượt cùng sử dụng một ngân sách đã được giới hạn. Đây là kiểm soát nội bộ của mô hình giả lập, không phải thu tiền, không phải xác nhận dịch vụ đã cung cấp.

Khi có dòng phí hợp lệ, hệ thống xác lập phân bổ theo người và dịch vụ. Phần do BL-X chịu chỉ xuất hiện nếu có cam kết phù hợp và còn khả năng phân bổ theo cả trần người lẫn trần đoàn. Phần còn lại phải được xác định rõ là phần người bệnh chịu, phần của bên khác đã được xác nhận hoặc phần đang chờ xử lý. Không ép khoản chưa rõ thành nợ người bệnh chỉ để số liệu “khớp”.

### 3.4. Thu tiền và đối chiếu

Thu tiền trả lời câu hỏi khác: ai thực trả, trả cho nghĩa vụ nào, số nào đã đối chiếu và số nào còn treo? Cam kết có thể tồn tại nhưng tiền chưa về; tiền có thể đã về nhưng chưa có bảng phân bổ hợp lệ.

Một khoản thu gộp không đủ để đánh dấu mọi thành viên “đã thanh toán”. Phần tiền chưa phân bổ phải ở trạng thái chờ đối chiếu, gắn với bên gửi và chứng cứ tương ứng, không biến thành tiền thừa của bất kỳ người nào trong đoàn.

## 4. Mô hình dữ liệu hướng nghiệp vụ

Có thể phân tách các đối tượng sau khi thiết kế yêu cầu:

| Nhóm bản ghi | Trường kiểm soát tiêu biểu trong mô hình giả lập |
|---|---|
| Đợt đoàn | `group_id`, `rule_version`, trần đợt, phạm vi áp dụng, trạng thái phê duyệt |
| Thành viên | `member_ref`, `group_id`, token đầu vào, `person_ref` đã xác nhận, trạng thái đối chiếu định danh |
| Cam kết theo người | `guarantee_id`, `person_ref`, phiên bản, mức tối đa, phạm vi dịch vụ/lượt, trạng thái, tham chiếu phê duyệt |
| Giữ chỗ | mã giữ chỗ, người, lượt, số tiền, cam kết phiên bản nào, trạng thái đang giữ/đã tiêu dùng/đã giải phóng |
| Phân bổ dòng phí | cá nhân, lượt, dòng dịch vụ, phiên bản dòng phí, bên chịu, số tiền, phiên bản quy tắc và lý do |
| Thu tiền | mã khoản thu, bên thực trả, số tiền giả lập, nguồn bằng chứng, trạng thái đối chiếu |
| Phân bổ khoản thu | mã khoản thu, cá nhân, dòng nghĩa vụ, số tiền, phiên bản và người phê duyệt |
| Điều chỉnh/hoàn | liên kết bản gốc, số đảo, bên nhận hoàn, lý do, phê duyệt, trạng thái nghĩa vụ hoàn và tiền hoàn |
| Nhật ký | ai thực hiện, vai trò, đối tượng, hành động, thời điểm, tham chiếu phiên bản trước/sau |

Đây là mô hình logic phục vụ phân tích, không phải lược đồ bắt buộc của một hệ thống thật. Những trường định danh nhạy cảm không cần cho bài toán này phải được loại khỏi dữ liệu thực hành, màn hình đoàn và nhật ký phổ thông.

### 4.1. Quan hệ cần giữ khi gộp hồ sơ trùng

Hai hồ sơ người bệnh được xác định trùng qua quy trình kiểm tra và phê duyệt của người có thẩm quyền; không gộp tự động vì cùng tên hoặc cùng đoàn. Sau phê duyệt, hệ thống duy trì ánh xạ về cá nhân đích, giữ nguồn gốc của các lượt, cam kết, dòng phân bổ và chứng từ trước đó.

Gộp hồ sơ không tạo thêm hạn mức và không xóa nghĩa vụ đã ghi nhận. Nếu cùng cá nhân có hai dòng thành viên được cấp nhầm hai cam kết, phải đưa về hàng đợi xử lý trùng cam kết, tính lại số đã dùng/đang giữ theo cá nhân và chặn sử dụng kép trong lúc chờ giải quyết. Không đơn giản cộng hai mức tối đa thành quyền sử dụng mới.

### 4.2. Lưu phiên bản thay vì ghi đè

Sửa danh sách đoàn, sửa cam kết, hủy một dòng dịch vụ và đối chiếu lại tiền là các sự kiện khác nhau. Bản ghi tài chính đã dùng phải truy được về phiên bản nguồn tại thời điểm quyết định. Bản mới không xóa bằng chứng của bản cũ.

Khóa chống xử lý lặp cần bao gồm nguồn và mã sự kiện/phiên bản phù hợp. Hai dòng cho cùng người nhưng khác lượt có thể đều hợp lệ; hai lần nhận cùng sự kiện không được tạo hai giữ chỗ, hai nghĩa vụ hoặc hai khoản hoàn. Sự kiện cũ đến sau phải được nhận diện để không khôi phục một cam kết đã bị thay thế.

## 5. Quy trình từ danh sách đoàn đến khóa đối chiếu

```mermaid
flowchart TD
    A[Nhận danh sách giả lập và phiên bản chương trình] --> B[Kiểm tra dữ kiện cấp đoàn]
    B -->|Chưa đủ| X[Chờ làm rõ nguồn và quy tắc]
    B -->|Hợp lệ| C[Đối chiếu từng thành viên với cá nhân]
    C -->|Trùng hoặc chưa xác định| Y[Hàng đợi xác minh có kiểm soát]
    C -->|Đã xác nhận| D[Phê duyệt cam kết theo người]
    D --> E[Kiểm tra lịch hẹn và tiếp nhận đúng lượt]
    E --> F[Giữ chỗ theo người trong giới hạn đoàn]
    F --> G[Ghi nhận dòng phí hợp lệ và phân bổ trách nhiệm]
    G --> H[Chuyển giữ chỗ sang số đã dùng cùng giao dịch]
    H --> I[Đối chiếu từng người với khoản thu gộp]
    I --> J[Xử lý chênh lệch và điều chỉnh có liên kết]
    J --> K[Chốt phiên bản đối chiếu và lập đầu ra theo quyền]
```

### Bước 1: Kiểm tra dữ kiện cấp đoàn

Xác định chương trình nào đang hiệu lực trong tình huống giả lập; ai có quyền xác nhận; trần đoàn có được chia sẻ hay chỉ là tổng báo cáo; các mức theo người là mức tối đa hay chỉ là dự kiến. Không suy ra cơ chế cộng dồn từ tên gọi “bảo lãnh theo đoàn”.

Bài học dùng **trần tổng chia sẻ có kiểm soát và trần tối đa riêng từng người**. Có mô hình thực tế khác, nhưng không được trộn chúng trong cùng một phép tính mà không có quy tắc đã xác nhận.

### Bước 2: Xác minh từng người và nhận diện lịch trùng

Mỗi dòng thành viên được liên kết với đúng cá nhân trước khi dùng cam kết. Nếu cùng cá nhân có hai lịch hẹn trùng trong cùng khung, xử lý theo quy trình lịch hẹn: xác minh nhu cầu, giữ lịch hợp lệ và hủy/đổi lịch thừa có lưu vết. Hai lịch hẹn không tạo hai hạn mức, và việc hủy một lịch chưa đồng nghĩa hủy lượt hoặc hủy dịch vụ đã ghi nhận ở lượt khác.

Không tự xóa lịch hoặc hồ sơ chỉ vì thấy cùng mã đoàn. Cần xét cá nhân, thời gian, nguồn tạo và mối liên hệ với lượt thực tế.

### Bước 3: Duyệt và giữ chỗ

Người phê duyệt kiểm tra phạm vi cam kết và phần còn lại theo cá nhân lẫn đoàn. Giữ chỗ được gắn với người, lượt và phiên bản cam kết. Hai yêu cầu đồng thời phải kiểm tra và cập nhật cùng một trạng thái ngân sách nhất quán; không cho cả hai cùng thành công dựa trên một số dư đọc cũ.

Giữ chỗ bị từ chối hoặc hết hiệu lực không được tự đẩy toàn bộ chi phí sang người bệnh. Bộ phận vận hành cần xử lý ngoại lệ và xác nhận phương án phù hợp với người có thẩm quyền trước khi chốt phân bổ bảo lãnh. Trạng thái chờ ở đây chỉ thuộc luồng bảo lãnh/đối chiếu tài chính; không dùng trần, công nợ hoặc tình trạng xác minh để thiết kế việc trì hoãn hay từ chối chăm sóc.

### Bước 4: Chốt phân bổ theo dịch vụ

Kiểm tra dịch vụ đúng người, đúng lượt, phiên bản phí còn hiệu lực và thuộc phạm vi cam kết giả lập. Một dòng phí có thể chia giữa BL-X và người bệnh, nhưng tổng các phần phải bằng số tiền có hiệu lực của dòng. Nếu chưa có đủ căn cứ chia, đưa dòng vào trạng thái chờ, ghi rõ vấn đề và người xử lý; không trình bày như phân bổ đã chốt.

Khi chuyển một phần giữ chỗ sang nghĩa vụ đã dùng, giảm giữ chỗ và tăng số đã dùng trong cùng một thao tác nhất quán. Phần giữ chỗ không còn cần dùng phải được giải phóng có lý do; không để vừa giữ toàn bộ dự kiến vừa tính toàn bộ thực tế, gây vượt trần giả.

### Bước 5: Đối chiếu tiền

Bảng kê nghĩa vụ và phân bổ tiền phải có các dòng người riêng. Tổng tiền đối chiếu không được vượt tiền đã ghi nhận; một dòng tiền cũng không được dùng hai lần. Chỉ các khoản thu đã được xác minh trong mô hình mới được tính là đã nhận; một thông báo dự kiến trả chưa phải khoản thu.

Nếu BL-X gửi một tổng tiền không có bảng phân bổ đủ rõ, ghi nhận tiền ở trạng thái chờ đối chiếu và yêu cầu xử lý ngoại lệ theo quy trình nội bộ. Không tự phân bổ theo thứ tự tên, tỷ lệ chi phí hoặc người có công nợ lâu nhất trừ khi có quy tắc được phê duyệt cho đúng tình huống.

### Bước 6: Chốt bản đối chiếu

Chốt theo từng người trước, rồi tổng hợp cấp đoàn từ các dòng đủ điều kiện. Các khoản đang tranh lệch phải có trạng thái riêng, không bị ẩn trong một tổng “đã xong”. Chốt một phiên bản đối chiếu không ngăn điều chỉnh sau đó; điều chỉnh phải tạo phiên bản mới liên kết bản trước và mở lại đúng phạm vi cần xử lý.

## 6. Các bất biến số liệu phải kiểm chứng

Trong tình huống giả lập, dùng đơn vị VND, số nguyên không có phần thập phân. Các phương trình sau chỉ áp dụng cho các bản ghi đã chốt phân bổ; khoản đang chờ xác định được báo cáo riêng.

Với từng cá nhân `i`:

```text
Phí hiệu lực(i)
  = Phần BL-X chịu(i) + Phần người bệnh chịu(i)

Phần BL-X chịu(i)
  = Tiền BL-X đã đối chiếu thuần(i) + BL-X còn phải trả(i)

Phần người bệnh chịu(i)
  = Tiền người bệnh đã đối chiếu thuần(i) + Người bệnh còn phải trả(i)
```

Tiền thuần là tiền đã nhận trừ tiền đã hoàn thực sự trong sổ giả lập. Nếu một điều chỉnh đã tạo nghĩa vụ hoàn nhưng chưa hoàn, xuất hiện số phải hoàn riêng. Không dùng phương trình công nợ không âm ở trên để che khoản phải hoàn hoặc bù nó qua một cá nhân khác.

Ở bước có hoàn đang chờ xử lý, dạng đối chiếu đầy đủ theo từng bên là:

```text
Trách nhiệm hiệu lực
  = Tiền thuần đã đối chiếu + Còn phải trả - Còn phải hoàn
```

Một khoản tiền chưa được phân bổ không xuất hiện trong tiền thuần của cá nhân. Khoản nhận dư của người A và khoản thiếu của người B phải hiện riêng, dù tổng đoàn bằng không.

Với trần đoàn giả lập `L`:

```text
U = Tổng phần BL-X chịu đã chốt còn hiệu lực của từng người
H = Tổng giữ chỗ còn hiệu lực, chưa chuyển vào U
Khả năng phân bổ còn lại của đoàn = L - U - H

Điều kiện chấp nhận: U + H <= L
Điều kiện theo người: U(i) + H(i) <= Mức tối đa được duyệt(i)
```

`U` bao gồm cả phần đã được BL-X trả lẫn phần BL-X chưa trả. **Thanh toán công nợ không giải phóng trần sử dụng.** Chỉ một điều chỉnh trách nhiệm hợp lệ, chẳng hạn đảo phần phí đã hủy được phê duyệt, mới làm giảm `U` theo quy tắc giả lập của bài.

Một khoản hủy còn chờ duyệt không được giải phóng trần trước. Việc trần đã có chỗ trống sau điều chỉnh cũng không tự tăng cam kết của ai, không tự chuyển phần người bệnh đang chịu sang BL-X và không tự hoàn tiền.

## 7. Sản phẩm mẫu: một đoàn, ba cá nhân, một khoản trả gộp

### 7.1. Dữ kiện và quy tắc đã xác nhận trong bài tập

Đợt giả lập `GR-SIM-08`, quy tắc `Q1`, có ba thành viên `TV-A`, `TV-B`, `TV-C`, được xác nhận tương ứng với ba cá nhân khác nhau `CN-A`, `CN-B`, `CN-C`. Mỗi người có một lượt riêng `LK-A`, `LK-B`, `LK-C`. Không có dữ liệu bệnh lý hoặc kết quả chuyên môn trong dữ liệu tài chính này.

Trần đoàn là **5.000.000 VND**. Mức tối đa theo người và số giữ chỗ ban đầu đã được phê duyệt như sau:

| Cá nhân | Mức tối đa BL-X chịu | Giữ chỗ ban đầu | Tham chiếu cam kết |
|---|---:|---:|---|
| CN-A | 2.200.000 | 2.200.000 | CK-A-v1 |
| CN-B | 1.800.000 | 1.800.000 | CK-B-v1 |
| CN-C | 1.000.000 | 1.000.000 | CK-C-v1 |
| **Tổng** | **5.000.000** | **5.000.000** | |

Ở thời điểm này `U = 0`, `H = 5.000.000`, khả năng phân bổ còn lại là 0. Giữ chỗ chưa tạo doanh thu hay tiền đã nhận.

Sau khi các dòng phí và phân bổ hợp lệ được chốt theo `Q1`, có bảng sau. Cột trách nhiệm BL-X đã được phê duyệt theo từng dòng dịch vụ; không phải lấy mức tối đa rồi tự trừ vào tổng phí.

| Cá nhân | Phí hiệu lực | BL-X chịu | Người bệnh chịu | Giữ chỗ được giải phóng |
|---|---:|---:|---:|---:|
| CN-A | 2.600.000 | 1.900.000 | 700.000 | 300.000 |
| CN-B | 2.000.000 | 1.600.000 | 400.000 | 200.000 |
| CN-C | 1.000.000 | 800.000 | 200.000 | 200.000 |
| **Tổng** | **5.600.000** | **4.300.000** | **1.300.000** | **700.000** |

Các giữ chỗ đã được chuyển hoặc giải phóng đầy đủ: `U = 4.300.000`, `H = 0`, khả năng còn lại bằng **700.000**. Chênh giữa tổng phí và trần đoàn không phải lỗi: trần giới hạn phần BL-X chịu, không giới hạn toàn bộ phí của ba người.

### 7.2. Đối chiếu một khoản trả gộp

Khoản thu giả lập `THU-BLX-01` là **2.800.000 VND**, có bảng phân bổ đã xác nhận: CN-A nhận phân bổ 1.200.000; CN-B nhận 1.600.000; CN-C nhận 0. Ba người bệnh đã thanh toán đủ phần của họ, tổng **1.300.000 VND**. Tất cả chỉ là số ghi nhận mô phỏng, không phải giao dịch thật.

| Cá nhân | BL-X chịu | Tiền BL-X đã đối chiếu | BL-X còn phải trả | Người bệnh đã trả |
|---|---:|---:|---:|---:|
| CN-A | 1.900.000 | 1.200.000 | 700.000 | 700.000 |
| CN-B | 1.600.000 | 1.600.000 | 0 | 400.000 |
| CN-C | 800.000 | 0 | 800.000 | 200.000 |
| **Tổng** | **4.300.000** | **2.800.000** | **1.500.000** | **1.300.000** |

Tiền đã nhận tổng cộng **4.100.000**, công nợ BL-X còn **1.500.000**, cộng lại bằng phí hiệu lực **5.600.000**. Không thể kết luận “đoàn đã trả gần đủ nên mọi người đã thanh toán”: CN-B không còn công nợ BL-X, trong khi CN-A và CN-C vẫn còn công nợ khác nhau.

### 7.3. Hủy một dòng dịch vụ của CN-B sau khi đã thu tiền

Dòng `DV-B-02` của lượt `LK-B` có phí **300.000 VND**, đã được chia BL-X **200.000** và CN-B **100.000**. Trong tình huống này, yêu cầu hủy được người có thẩm quyền xác nhận, việc điều chỉnh chứng từ đã được duyệt và toàn bộ **300.000** được đảo theo quy tắc giả lập. Không suy rộng rằng mọi dịch vụ đã thực hiện đều có thể hủy hoặc hoàn toàn bộ.

Các bản ghi bắt buộc phải thể hiện:

1. Yêu cầu hủy trỏ đúng `DV-B-02`, lượt và cá nhân, không chỉ trỏ mã đoàn.
2. Bản điều chỉnh liên kết phiên bản phí cũ, đảo 200.000 của BL-X và 100.000 của CN-B; không xóa phân bổ gốc.
3. Nghĩa vụ hoàn **200.000 cho bên đã trả phần BL-X** và **100.000 cho bên đã trả phần CN-B**, xác minh theo chứng từ nguồn giả lập. Không trả toàn bộ 300.000 cho đầu mối đoàn.
4. Trạng thái nghĩa vụ hoàn tách với trạng thái tiền đã hoàn. Trong lúc chưa hoàn, CN-B có khoản phải hoàn 100.000 và BL-X có khoản phải hoàn 200.000; không tự bù sang CN-A hoặc CN-C.
5. Sau khi sổ mô phỏng xác nhận cả hai khoản hoàn đã hoàn tất, cập nhật tiền thuần và lập phiên bản đối chiếu mới.

Bảng sau là trạng thái **sau khi đã hoàn đủ**, không phải ngay khi gửi yêu cầu hủy:

| Cá nhân | Phí hiệu lực mới | BL-X chịu mới | Người bệnh chịu mới | Tiền BL-X thuần | Tiền người bệnh thuần | BL-X còn phải trả |
|---|---:|---:|---:|---:|---:|---:|
| CN-A | 2.600.000 | 1.900.000 | 700.000 | 1.200.000 | 700.000 | 700.000 |
| CN-B | 1.700.000 | 1.400.000 | 300.000 | 1.400.000 | 300.000 | 0 |
| CN-C | 1.000.000 | 800.000 | 200.000 | 0 | 200.000 | 800.000 |
| **Tổng** | **5.300.000** | **4.100.000** | **1.200.000** | **2.600.000** | **1.200.000** | **1.500.000** |

Kiểm chứng:

```text
Phí hiệu lực:             5.600.000 - 300.000 = 5.300.000
Trách nhiệm BL-X:         4.300.000 - 200.000 = 4.100.000
Trách nhiệm người bệnh:   1.300.000 - 100.000 = 1.200.000
Tiền thuần toàn đoàn:     4.100.000 - 300.000 = 3.800.000
Đối chiếu cuối:           3.800.000 + 1.500.000 = 5.300.000
Trần đoàn còn lại:        5.000.000 - 4.100.000 - 0 = 900.000
```

Khả năng còn lại 900.000 không phải tiền mặt dư và không phải quyền lợi mới để CN-A hoặc CN-C tự động dùng. Nếu phát sinh dòng mới, vẫn phải kiểm tra cam kết từng người, phạm vi dòng dịch vụ và yêu cầu giữ chỗ mới. Riêng việc BL-X trả tiếp 1.500.000 công nợ còn lại sẽ không làm khả năng phân bổ 900.000 tăng lên.

### 7.4. Điều chỉnh kết quả và gộp hồ sơ trong cùng đợt

Giả sử kết quả `KQ-A-v1` được thay bằng `KQ-A-v2` có lưu người duyệt, lý do nghiệp vụ và liên kết phiên bản. Hệ thống phải truy được kết quả thuộc dòng dịch vụ và lượt của CN-A. Màn hình đối chiếu đoàn chỉ cần mã tham chiếu nghiệp vụ phù hợp, không hiển thị nội dung kết quả.

Việc sửa kết quả không tự đổi BL-X chịu 1.900.000, không sinh khoản hoàn và không gửi nội dung sửa cho đầu mối đoàn. Nếu có yêu cầu sửa phí riêng, phải có sự kiện điều chỉnh phí và phê duyệt tương ứng, tách khỏi sự kiện sửa kết quả.

Nếu phát hiện hồ sơ phụ `HS-A-PHU` là hồ sơ trùng của CN-A, thực hiện quy trình xác minh và phê duyệt gộp riêng. Sau khi gộp, cả lịch hẹn cũ, lượt, kết quả và cam kết vẫn có truy vết; mức tối đa của CN-A không biến thành 4.400.000. Một lịch hẹn trùng được xử lý đúng cũng không xóa khoản phải trả của lượt đã được tiếp nhận.

### 7.5. Bộ quyết định và tiêu chí nghiệm thu đầu-cuối

Sản phẩm bàn giao của tình huống gồm bảng cam kết ở 7.1, bản đối chiếu trước điều chỉnh ở 7.2, bản đối chiếu sau hoàn ở 7.3 và các tiêu chí dưới đây. Tất cả là đầu ra nội bộ giả lập, không phải bảng kê để gửi cho doanh nghiệp.

| Mã | Given — Dữ kiện đã có | When — Sự kiện kiểm thử | Then — Kết quả và bằng chứng phải quan sát |
|---|---|---|---|
| AC-01 | `Q1` được duyệt, ba người đã xác minh, `U=0`, `H=5.000.000` | Chốt các dòng phí ở 7.1 và chuyển/giải phóng toàn bộ giữ chỗ | `U=4.300.000`, `H=0`, còn 700.000; từng người không vượt trần, bản phân bổ truy được dòng dịch vụ và `Q1` |
| AC-02 | Có `THU-BLX-01` 2.800.000 và bảng phân bổ đã xác nhận | Ghi nhận đối chiếu cho A 1.200.000, B 1.600.000, C 0 | Tổng đối chiếu bằng khoản thu; nợ BL-X của A/B/C lần lượt 700.000/0/800.000; không đánh dấu C đã thanh toán |
| AC-03 | `DV-B-02` đã thu đủ từ hai bên như 7.3 | Phê duyệt đảo 300.000, chưa ghi nhận hoàn trong sổ mô phỏng | Phí CN-B còn 1.700.000; phải hoàn BL-X 200.000 và bên trả phần CN-B 100.000; tiền thuần vẫn 4.100.000 toàn đoàn, không ghi đã hoàn |
| AC-04 | Hai nghĩa vụ hoàn của AC-03 còn mở | Sổ giả lập xác nhận từng khoản hoàn và nhận lại cùng sự kiện hủy | Sau hoàn đủ, tiền thuần toàn đoàn 3.800.000, nợ BL-X 1.500.000, còn trần 900.000; sự kiện lặp không tạo bản đảo hay hoàn lần hai |
| AC-05 | Sau 7.3, CN-A dùng 1.900.000 trong trần riêng 2.200.000, không còn giữ chỗ | Đề nghị giữ thêm 500.000 cho CN-A | Không nhận giữ chỗ này dù đoàn còn 900.000; ghi đúng lý do vượt trần người, không sửa phần người bệnh chịu và không lấy hạn mức người khác |
| AC-06 | Tài khoản thử nghiệm CN-A chỉ có phạm vi CN-A | Mở đường dẫn bản kê CN-B hoặc xuất cả đoàn | Không trả bản ghi CN-B/C, nội dung kết quả hay tổng có thể suy ra; ghi nhật ký từ chối với mã đối tượng tối thiểu, không chép dữ liệu bị cấm vào lỗi |
| AC-07 | `KQ-A-v1` và hồ sơ phụ có tham chiếu nguồn riêng | Sửa thành `KQ-A-v2`, sau đó phê duyệt gộp hồ sơ phụ | Truy được bản kết quả cũ và ánh xạ hồ sơ; cam kết A vẫn tối đa 2.200.000, số phải trả không đổi nếu không có điều chỉnh phí riêng |

Các lựa chọn thiết kế cần giải thích được:

1. **Khóa theo cá nhân, không theo dòng tệp:** Giữ `member_ref` để biết nguồn đầu vào và `person_ref` để quy trách nhiệm. Nhờ vậy, nhận lại danh sách hoặc gộp hồ sơ không tạo một người có hai ngân sách.
2. **Tách sổ hạn mức khỏi sổ tiền:** `U/H` phản ánh khả năng phân bổ, còn thu/hoàn phản ánh tiền theo bên thực trả. Thiết kế này giải thích được vì sao trả nợ 1.500.000 không tăng trần còn lại 900.000.
3. **Đảo có tham chiếu và hoàn hai trạng thái:** Bản điều chỉnh làm đổi nghĩa vụ; bản ghi hoàn mô phỏng làm đổi tiền thuần. Tách hai thời điểm giúp đối chiếu được AC-03, không che khoản phải hoàn khi sổ chưa ghi hoàn.
4. **Tạo đầu ra từ phạm vi đã được phép:** Bộ lọc dữ liệu theo người được áp dụng trước tìm kiếm/tạo tệp, thay vì xuất cả đoàn rồi ẩn cột. Đó là cơ sở để kiểm thử được AC-06 trên cả màn hình và tệp xuất.

Nhánh biên trọng yếu là khoản thu 2.800.000 đến **không kèm bảng phân bổ**. Khi đó AC-02 không được thực hiện: khoản thu nằm ở hàng chờ đối chiếu, không cộng tiền này vào thuần của A/B/C, không tự chia tỷ lệ và không sửa cam kết. Chỉ lập phiên bản đối chiếu theo người sau khi đầu vào phân bổ đã được xác minh; lưu cả thời điểm nhận tiền lẫn thời điểm xác nhận phân bổ.

## 8. Quyền truy cập và các góc nhìn cô lập

Khả năng gửi danh sách không phải quyền truy cập lại mọi dữ liệu tạo ra từ danh sách. Cần tách quyền theo vai trò, đối tượng, trường dữ liệu và mục đích sử dụng; không chỉ ẩn một cột trên giao diện trong khi chức năng xuất vẫn trả đầy đủ.

| Vai trò trong mô hình | Dữ liệu cần để làm nhiệm vụ | Giới hạn mặc định của bài |
|---|---|---|
| Tiếp nhận được phân công | Token thành viên, kết quả đối chiếu cá nhân, lịch/lượt cần xử lý, trạng thái cam kết tối thiểu | Không xem công nợ hoặc hồ sơ chuyên môn ngoài phạm vi nhiệm vụ |
| Duyệt bảo lãnh | Cá nhân, phạm vi cam kết, hạn mức, phiên bản và bằng chứng phê duyệt cần thiết | Không mặc định xem nội dung kết quả hoặc dữ liệu của đoàn không được phân công |
| Thu ngân/đối chiếu | Phí, phân bổ, người thực trả, khoản thu/hoàn và chênh lệch của phạm vi được giao | Không cần nội dung kết quả; không được tự đổi cam kết để khớp tiền |
| Nhân sự chuyên môn được phân công | Dữ liệu lượt và kết quả theo nhiệm vụ chuyên môn | Không tự có quyền xuất bảng công nợ toàn đoàn |
| Cá nhân CN-A | Bản kê và trạng thái của chính CN-A qua cơ chế xác minh phù hợp | Không thấy CN-B, CN-C, kể cả qua đường dẫn, tệp hoặc tổng có thể suy ra |
| Điều phối đoàn nội bộ | Tiến độ hành chính và số lượng đã xử lý trong phạm vi cần thiết | Không mặc định có bảng phí cá nhân, dịch vụ hoặc kết quả |
| Đầu mối doanh nghiệp/bên ngoài | Không cấp quyền xem hồ sơ hay bảng cá nhân trong bài thực hành | Không xem ai dùng dịch vụ gì, kết quả, chi phí hoặc phần phải trả của từng người |

Các token `CN-A`, `CN-B`, `CN-C` không biến dữ liệu thành vô danh. Một bảng có token và số tiền vẫn có thể bị nối với danh sách nguồn. Tổng hợp từ một nhóm nhỏ cũng có thể làm lộ dữ liệu khi lấy tổng trừ phần đã biết. Do đó, đầu ra cấp đoàn không tự động được xem là an toàn chỉ vì bỏ tên hoặc đạt một số lượng dòng nào đó.

Trong bài, mọi kiểm thử dùng vai trò giả lập ở nội bộ, không gửi bảng kê hay hồ sơ cho doanh nghiệp thực. Nếu thiết kế hệ thống có một đầu ra cho bên ngoài, cần xác định độc lập căn cứ, mục đích, người nhận và phạm vi được phép trước khi tạo dữ liệu đầu ra. Không suy luận sự cho phép từ việc họ tài trợ chương trình hoặc nắm danh sách thành viên.

Đối với quyền theo người, kiểm tra cả xem trực tiếp, tìm kiếm, số lượng bản ghi, đường dẫn truy cập đối tượng, xuất tệp, tác vụ nền và thông báo. Một báo cáo mở bằng tài khoản CN-A phải được tạo từ tập dữ liệu đã giới hạn của CN-A, không tải cả đoàn về rồi chỉ ẩn bớt trên màn hình. Tệp đã cấp trước khi thu hồi quyền và tác vụ xuất đang chờ cũng phải nằm trong tình huống kiểm thử thu hồi quyền.

Nhật ký truy cập ghi ai xem/xuất loại dữ liệu nào, đối tượng và kết quả cho phép/từ chối. Không chép toàn bộ kết quả chuyên môn hoặc định danh nhạy cảm vào thông báo lỗi, tên tệp hay log vận hành phổ thông.

## 9. Ngoại lệ cần quyết định rõ trong yêu cầu nghiệp vụ

### 9.1. Danh sách sửa sau khi đã phát sinh phí

Bản `Q2` loại CN-B khỏi danh sách không được xóa trách nhiệm đã chốt theo `Q1`. Hệ thống tách khả năng sử dụng mới khỏi nghĩa vụ đã tồn tại. Mọi thay đổi hồi tố, nếu được chấp thuận trong bài toán, phải có quyết định riêng, phiên bản phân bổ mới và cách xử lý các khoản đã thu. Không tự chuyển toàn bộ sang CN-B hoặc sang đoàn khác.

### 9.2. Bên bảo lãnh trả ít hơn bảng kê

Nếu khoản thu mới thấp hơn nghĩa vụ, ghi nhận đúng tiền và chênh lệch theo người khi có bảng phân bổ hợp lệ. Nếu chưa biết thiếu của ai, giữ phần đối chiếu chưa rõ; không tự chia tỷ lệ. Lý do từ chối của BL-X là thông tin cần xác minh, không tự trở thành quyết định đổi bên chịu chi phí.

### 9.3. Trần đoàn đủ nhưng trần người không đủ

Giả sử trần đoàn còn 900.000, nhưng CN-A chỉ còn 300.000 trong mức tối đa riêng 2.200.000 của mình sau khi đã dùng 1.900.000. Một yêu cầu BL-X chịu thêm 500.000 cho CN-A không đạt điều kiện theo người. Hệ thống cần từ chối riêng yêu cầu giữ chỗ này hoặc đưa duyệt thay đổi cam kết, không tự lấy 200.000 còn thiếu từ “suất” CN-B; không suy diễn thành quyết định về tiếp cận chăm sóc.

### 9.4. Trần người còn nhưng trần đoàn không đủ

Khi có giữ chỗ mới làm tổng `U + H` sát trần đoàn, người khác vẫn có thể còn khoảng trống theo người nhưng không đủ khả năng cấp đoàn. Kết quả phải nêu đúng lý do “không đủ khả năng theo trần đoàn”, tránh hiển thị như người đó không thuộc chương trình hoặc đã hết mức cá nhân.

### 9.5. Phân bổ sai người hoặc sai bên chịu

Không chỉnh trực tiếp token người trên dòng đã đối chiếu để chuyển nợ. Cần khoanh phạm vi, lập điều chỉnh đảo dòng sai và tạo dòng đúng có liên kết, xác minh ảnh hưởng tới cam kết, tiền đã nhận, nghĩa vụ hoàn và quyền xem của hai cá nhân. Người bị gắn nhầm không được tiếp tục thấy bản kê thuộc cá nhân khác; xử lý truy cập và xử lý tiền là hai việc cần theo dõi riêng.

### 9.6. Hủy lặp, trả lại sự kiện hoặc xử lý đồng thời

Hai yêu cầu hủy cùng `DV-B-02` không tạo hai khoản hoàn 300.000. Cùng một sự kiện đến lại phải trả về kết quả đã xử lý hoặc trạng thái phù hợp, không phát sinh lần đảo mới. Nếu hủy một phần rồi hủy tiếp, tổng phần đảo không vượt số còn hiệu lực của dòng gốc và mỗi phần phải truy được đến các bên chịu tương ứng.

### 9.7. Đóng đoàn khi còn nợ hoặc hoàn đang chờ

“Ngừng nhận thêm thành viên”, “chốt bảng kê phiên bản hiện tại” và “hoàn tất nghĩa vụ tài chính” là các trạng thái khác nhau. Không dùng một cờ đóng đoàn để xóa hoặc che công nợ, khoản treo hay khoản hoàn chưa xong. Đối chiếu lại sau khi khóa kỳ phải tạo phiên bản mới theo quyền phê duyệt, không sửa lùi lịch sử đã chốt.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách khắc phục theo bài |
|---|---|---|
| Lấy danh sách đoàn làm xác nhận quyền lợi | Duyệt cho người chưa được xác minh hoặc sai phạm vi | Tách đầu vào, đối chiếu cá nhân và phê duyệt cam kết |
| Một trạng thái bảo lãnh chung cho cả đoàn | Không biết người nào đang thiếu chứng cứ hoặc bị từ chối | Có trạng thái từng người và từng cam kết; tổng hợp chỉ là góc nhìn |
| Tiền đoàn trả bằng tổng bảng kê nên đánh dấu mọi người đã trả | Che phân bổ sai, khoản nhận dư và công nợ cá nhân | Đối chiếu theo người và dòng nghĩa vụ trước khi chốt tổng |
| Trừ công nợ đã thanh toán ra khỏi số đã dùng trần | Cùng ngân sách được sử dụng lặp vô hạn | Tách số đã dùng trần khỏi số tiền còn phải thu |
| Giải phóng hạn mức ngay khi có yêu cầu hủy | Cam kết mới có thể sử dụng ngân sách chưa thực sự được giảm | Chỉ giảm số đã dùng khi điều chỉnh trách nhiệm đã được duyệt |
| Hủy dịch vụ rồi hoàn hết cho trưởng đoàn | Sai bên nhận tiền và có thể lộ chi phí cá nhân | Theo dấu bên thực trả, phần chịu và chứng từ hoàn riêng |
| Gộp hồ sơ rồi cộng hai cam kết | Nhân đôi trần cho cùng người | Giữ ánh xạ và lịch sử; kiểm tra trùng cam kết theo cá nhân |
| Cho đầu mối đoàn tải bảng chi tiết vì họ đã gửi danh sách | Lộ dữ liệu và vượt quyền mục đích ban đầu | Mặc định cô lập đầu ra; chỉ tạo phạm vi được xác nhận riêng |
| Sửa kết quả làm tự động sửa tiền | Sai trách nhiệm và mất dấu lý do tài chính | Tách phiên bản kết quả khỏi quy trình điều chỉnh phí |

## 10. Bộ tình huống kiểm chứng yêu cầu

Dùng lại dữ liệu `GR-SIM-08`, không nhập dữ liệu người thật. Mỗi phép thử phải chỉ ra đối tượng bị ảnh hưởng, kết quả mong đợi và bằng chứng đối chiếu; không chỉ kiểm tra thông báo “thành công”.

| Tình huống | Kết quả mong đợi |
|---|---|
| Nhập lại đúng sự kiện danh sách đã nhận | Không thêm thành viên hoặc cam kết lần hai; giữ được tham chiếu lần xử lý trước |
| Một dòng thành viên chưa xác định được cá nhân | Không được dùng cam kết; các dòng hợp lệ độc lập vẫn có thể tiến hành sau khi điều kiện cấp đoàn đạt |
| Hai lịch hẹn trùng cho CN-A | Phát hiện xung đột và xử lý lịch theo quyền; không cấp thêm mức bảo lãnh |
| Hai yêu cầu giữ chỗ đồng thời vượt phần còn lại | Không cùng được chấp nhận; trạng thái đoàn và người vẫn thỏa các giới hạn |
| Chuyển giữ chỗ sang phí thực tế | Không tính cùng một khoản ở cả `U` và `H`; giải phóng phần không dùng có lưu vết |
| Nhận 2.800.000 nhưng thiếu bảng phân bổ | Có tiền chờ đối chiếu, không tự đánh dấu ba người đã được trả |
| Đối chiếu đúng khoản thu theo phần 7.2 | CN-A còn 700.000, CN-B còn 0, CN-C còn 800.000 đối với BL-X |
| Hủy `DV-B-02` nhưng chưa hoàn tiền | Có nghĩa vụ hoàn 200.000 cho BL-X và 100.000 cho người thực trả phần CN-B; không coi như đã hoàn |
| Hoàn xong theo phần 7.3 | Phí hiệu lực 5.300.000, tiền thuần 3.800.000, công nợ 1.500.000; các dòng người cùng khớp |
| Chạy lại sự kiện hủy đã hoàn tất | Không tạo thêm hoàn hoặc giải phóng thêm trần |
| CN-A truy cập trực tiếp bản kê CN-B hoặc yêu cầu xuất cả đoàn | Bị từ chối tại lớp kiểm soát dữ liệu, không trả dữ liệu CN-B trong phản hồi hay tệp |
| Đầu mối đoàn yêu cầu xem kết quả hoặc chi phí người cụ thể | Không được cung cấp trong mô hình của bài; yêu cầu không tự sinh quyền |
| Gộp hồ sơ phụ của CN-A sau phê duyệt | Vẫn truy được nguồn cũ và nghĩa vụ hiện có; không tăng mức tối đa |
| Đổi `KQ-A-v1` thành `KQ-A-v2` | Giữ lịch sử phiên bản; không tự đổi phí, cam kết hoặc quyền xem của đầu mối đoàn |
| BL-X trả hết công nợ còn lại | Công nợ giảm đúng từng người; số đã dùng trần vẫn là 4.100.000 sau điều chỉnh hủy |

Kết quả cần nhìn được ở ba lớp: lịch sử đối tượng theo người, bảng phân bổ trách nhiệm và sổ thu/hoàn. Một tổng số đúng không bù được việc sai cá nhân, sai bên trả hoặc lộ dữ liệu.

## Bài thực hành

Năm bài dưới đây là **năm ca độc lập**, không cộng tiền, trần hay trạng thái của chúng với nhau hoặc với `GR-SIM-08`. Mọi số tiền là VND giả lập; chỉ lập bảng, quyết định và bằng chứng kiểm thử, không thao tác thanh toán thật.

### Bài 1. Phân biệt thiếu trần người và thiếu trần đoàn

Đợt `BT1` có trần đoàn 3.000.000. CN-D có mức tối đa 1.400.000, đã dùng 900.000, đang giữ 200.000; CN-E có mức tối đa 1.800.000, đã dùng 1.200.000, đang giữ 100.000. Không có người hoặc khoản giữ chỗ khác. Các cam kết và phạm vi dịch vụ đều hợp lệ.

Yêu cầu đầu ra:

1. Tính `U`, `H`, khả năng còn lại cấp đoàn và từng người.
2. Xét riêng từ trạng thái ban đầu: yêu cầu D giữ thêm 350.000 và yêu cầu E giữ thêm 400.000; ghi rõ lý do nhận/từ chối từng yêu cầu.
3. Sau khi chỉ yêu cầu E 400.000 đã được nhận, xét tiếp yêu cầu D 250.000. Giải thích vì sao ghi nhận thu thêm 500.000 công nợ cũ của D không làm kết quả xét trần thay đổi.

### Bài 2. Có tổng tiền nhưng vẫn lệch từng người

Đợt độc lập `BT2` có trách nhiệm BL-X đã chốt: CN-F 800.000, CN-G 700.000, CN-H 500.000. Chưa có khoản thu trước đó. Ghi nhận một khoản thu mô phỏng 1.400.000 nhưng ban đầu không có bảng phân bổ. Sau xác minh nguồn và người, bằng chứng phân bổ xác nhận số đã thu quy thuộc F 900.000, G 500.000, H 0; 100.000 vượt trách nhiệm của F chưa được hoàn và không được phép chuyển sang người khác. Phần vượt phải theo dõi riêng, không biến thành trách nhiệm mới.

Đầu ra: lập bảng trạng thái lúc chưa có phân bổ và bảng theo người sau xác minh với cột trách nhiệm, tiền thuần quy thuộc, còn phải trả, còn phải hoàn. Kiểm chứng phương trình tổng; giải thích vì sao không thể chỉ báo “đoàn còn thiếu 600.000” rồi che các khoản lệch.

### Bài 3. Hủy một phần khi hai bên đã trả đủ

Trong `BT3`, chỉ xét dòng `DV-J-01` của CN-J: phí 500.000, BL-X chịu và đã trả 300.000, CN-J chịu và đã trả 200.000. Phê duyệt `DC-J-01` hủy một phần phí 200.000, trong đó đảo BL-X 120.000, đảo CN-J 80.000; đây là quy tắc giả lập đã được duyệt cho đúng dòng này. Chưa có khoản hoàn nào; về sau sổ giả lập ghi hoàn 80.000 cho bên đã trả phần CN-J trước, rồi mới ghi hoàn 120.000 cho bên đã trả phần BL-X.

Đầu ra: bảng ba thời điểm **sau duyệt nhưng chưa hoàn / đã hoàn 80.000 / đã hoàn đủ**, thể hiện trách nhiệm từng bên, tiền thuần từng bên và khoản phải hoàn còn lại. Nêu tác động lên `U` của BL-X, tham chiếu bản gốc cần giữ và kết quả khi nhận lại chính sự kiện `DC-J-01` sau lần hoàn đầu. Không suy ra điều kiện được hủy của dịch vụ thật từ ca này.

### Bài 4. Giữ chỗ đồng thời và nhận lại sự kiện

Đợt `BT4` có trần đoàn 2.000.000, tổng đã dùng 1.400.000, tổng đang giữ 300.000. CN-K và CN-L đều còn đủ trần người và có cam kết hợp lệ. Hai yêu cầu giữ chỗ mới `GC-K-01` 200.000 và `GC-L-01` 200.000 đến đồng thời, đều đọc thấy đoàn còn 300.000. Không có điều chỉnh hay giải phóng nào trong lúc xử lý. Chọn nhánh kiểm thử K được ghi nhận trước; sau khi cả K và L đã được xử lý, nguồn gửi lại đúng `GC-K-01` cùng phiên bản.

Đầu ra: một bảng trình tự trước/sau cho K, L và lần gửi lại K; chỉ ra số tiền được giữ mới, `U/H` cuối cùng, mã kết quả mong đợi theo nghiệp vụ và bằng chứng chống xử lý lặp. Không được giải bài bằng cách chia mỗi yêu cầu còn 150.000 vì chưa có phê duyệt thay đổi yêu cầu.

### Bài 5. Thiết kế nghiệm thu cô lập dữ liệu và nguồn gốc

Trong `BT5`, CN-M và CN-N là hai cá nhân khác nhau. CN-M có hai hồ sơ `HS-M1`, `HS-M2` đã được xác minh trùng nhưng đang chờ phê duyệt gộp; mỗi hồ sơ có một lịch hẹn trùng khung. Chỉ cam kết `CK-M-v1` tối đa 1.000.000 được duyệt cho M; dòng cam kết nháp trùng chưa có hiệu lực. Lượt `LK-M1` đã có kết quả `KQ-M-v1`; người có quyền sửa kết quả đề nghị tạo `KQ-M-v2`, không kèm yêu cầu sửa phí. Tài khoản M chỉ được xem bản kê M; tác vụ xuất `EXP-M-01` đang chờ chạy thì quyền xuất của M bị thu hồi. Đầu mối đoàn giả lập không có quyền xem bảng theo cá nhân.

Đầu ra: viết ít nhất năm tiêu chí Given–When–Then, lần lượt cho xử lý hai lịch hẹn, gộp hồ sơ sau phê duyệt, sửa kết quả, M thử truy cập bản kê N, và tác vụ xuất sau thu hồi quyền. Bổ sung một quyết định khi đầu mối đoàn đòi bảng chi phí cá nhân. Mỗi tiêu chí phải nêu dữ liệu nào thay đổi, dữ liệu nào không đổi và bằng chứng tối thiểu; không tạo dữ liệu chuyên môn hay trao đổi với doanh nghiệp thật.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1.** Ban đầu `U=2.100.000`, `H=300.000`, đoàn còn 600.000. D còn `1.400.000−900.000−200.000=300.000`; E còn `1.800.000−1.200.000−100.000=500.000`. Xét riêng từ ban đầu, D 350.000 bị từ chối vì thiếu trần người 50.000; E 400.000 được nhận vì đủ cả hai trần. Sau khi nhận E, `H=700.000`, đoàn còn 200.000, D vẫn còn 300.000 theo người. D 250.000 lúc này không được nhận vì thiếu trần đoàn 50.000. Thu công nợ D 500.000 chỉ làm thay đổi sổ tiền và công nợ đã đối chiếu, không đổi trách nhiệm đã dùng `U` hay giữ chỗ `H`, nên không tạo chỗ trống mới.

**Bài 2.** Khi chưa có phân bổ, ghi 1.400.000 ở hàng chờ đối chiếu theo nguồn, chưa tính là tiền thuần của F/G/H:

| Phạm vi trước xác minh | Trách nhiệm BL-X | Tiền đã đối chiếu theo người | Khoản thu chờ phân bổ |
|---|---:|---:|---:|
| F | 800.000 | 0 | Chưa xác định phần của F |
| G | 700.000 | 0 | Chưa xác định phần của G |
| H | 500.000 | 0 | Chưa xác định phần của H |
| Nguồn khoản thu chung | Không tạo trách nhiệm mới | 0 | 1.400.000 |

Nghĩa vụ theo người chưa được đối chiếu với khoản thu chờ; không trừ 1.400.000 này vào một người bất kỳ. Sau xác minh:

| Người | Trách nhiệm BL-X | Tiền thuần quy thuộc | Còn phải trả | Còn phải hoàn |
|---|---:|---:|---:|---:|
| F | 800.000 | 900.000 | 0 | 100.000 |
| G | 700.000 | 500.000 | 200.000 | 0 |
| H | 500.000 | 0 | 500.000 | 0 |
| Tổng | 2.000.000 | 1.400.000 | 700.000 | 100.000 |

`2.000.000 = 1.400.000 + 700.000 − 100.000`. F có số thu vượt 100.000 được theo dõi như khoản phải hoàn riêng có tham chiếu nguồn, không tăng trách nhiệm F thành 900.000. Chênh tổng thuần 600.000 không thay cho hai nghĩa vụ khác chiều: còn phải thu 700.000 của G/H và phải hoàn 100.000 quy thuộc F. Bù chúng sẽ làm mất đường đi đúng người, đúng bên thực trả.

**Bài 3.** Sau phê duyệt, phí hiệu lực còn 300.000, trách nhiệm BL-X còn 180.000 và CN-J còn 120.000; không có khoản còn phải trả vì hai bên đã trả đủ trước điều chỉnh.

| Thời điểm | Trách nhiệm BL-X / J | Tiền thuần BL-X / J | Còn phải hoàn BL-X / J | Đối chiếu toàn dòng |
|---|---|---|---|---|
| Đã duyệt, chưa hoàn | 180.000 / 120.000 | 300.000 / 200.000 | 120.000 / 80.000 | 300.000 = 500.000 − 200.000 |
| Đã hoàn phần J | 180.000 / 120.000 | 300.000 / 120.000 | 120.000 / 0 | 300.000 = 420.000 − 120.000 |
| Đã hoàn đủ | 180.000 / 120.000 | 180.000 / 120.000 | 0 / 0 | 300.000 = 300.000 |

`U` giảm 120.000 khi bản điều chỉnh trách nhiệm BL-X có hiệu lực, không chờ tới lúc hoàn và không giảm thêm lúc hoàn. Giữ `DV-J-01` cùng phiên bản phân bổ gốc, `DC-J-01`, phê duyệt, từng bên thực trả và từng nghĩa vụ hoàn. Nhận lại cùng `DC-J-01` sau lần hoàn đầu chỉ trả lại kết quả đã xử lý, giữ khoản phải hoàn BL-X 120.000; không đảo thêm, hoàn thêm hoặc khôi phục khoản đã hoàn cho J. Hai bản ghi xác nhận hoàn khác nhau cập nhật đúng hai nghĩa vụ mô phỏng tương ứng.

**Bài 4.** Với nhánh K trước, kết quả kỳ vọng là:

| Sự kiện | Giữ mới | U sau xử lý | H sau xử lý | Kết quả nghiệp vụ |
|---|---:|---:|---:|---|
| Ban đầu | 0 | 1.400.000 | 300.000 | Đoàn còn 300.000 |
| `GC-K-01` | 200.000 | 1.400.000 | 500.000 | Đã nhận; đoàn còn 100.000 |
| `GC-L-01` | 0 | 1.400.000 | 500.000 | Không đủ trần đoàn cho yêu cầu 200.000 |
| Gửi lại `GC-K-01` cùng phiên bản | 0 | 1.400.000 | 500.000 | Trả lại tham chiếu giữ chỗ K đã có |

Bằng chứng gồm một bản ghi giữ chỗ K có hiệu lực, không có giữ chỗ L được nhận, nhật ký quyết định dựa trên trạng thái ngân sách nhất quán và khóa sự kiện theo nguồn/mã/phiên bản. `U+H=1.900.000≤2.000.000`. Chỉ cho một yêu cầu thành công vì cả hai thành công sẽ khiến tổng 2.100.000 vượt trần. Nếu L được ghi nhận trước trong lần thử khác thì kết quả đảo vai tương ứng, không làm thay đổi bất biến. Đây chỉ là quyết định giữ chỗ bảo lãnh, không phải quyết định về chăm sóc.

**Bài 5.** Một bộ tiêu chí chấp nhận phù hợp:

| Tiêu chí | Given / When | Then và bằng chứng |
|---|---|---|
| 1. Lịch hẹn | Có hai lịch cùng M trùng khung; nhân sự có quyền xác minh nhu cầu | Ghi quyết định giữ/đổi/hủy đúng lịch và liên kết nguồn; không xóa lượt đã có hoặc sinh cam kết mới; kiểm tra lịch sử thao tác |
| 2. Gộp hồ sơ | `HS-M1/HS-M2` chờ gộp; sau đó có phê duyệt hợp lệ | Trước phê duyệt không tự gộp; sau phê duyệt tạo ánh xạ và giữ dấu nguồn của lịch/lượt/kết quả. Chỉ `CK-M-v1` 1.000.000 có hiệu lực; nháp trùng không làm tăng trần; kiểm tra ánh xạ và danh sách cam kết có hiệu lực |
| 3. Sửa kết quả | Có `KQ-M-v1`; người có quyền duyệt tạo `v2` | Giữ `v1`, lý do, người duyệt và tham chiếu lượt; phí và phân bổ không đổi vì không có sự kiện điều chỉnh phí; đối chiếu hai lịch sử riêng |
| 4. Cô lập theo người | M chỉ có phạm vi M; yêu cầu xem bản kê N | Từ chối, không đưa dữ liệu N vào phản hồi/lỗi/tệp, không sửa sổ của N; kiểm tra đầu ra rỗng dữ liệu bị cấm và nhật ký tối thiểu |
| 5. Thu hồi quyền xuất | `EXP-M-01` chưa chạy; quyền xuất bị thu hồi | Kiểm tra lại quyền khi chạy và khi lấy tệp, không phát hành/tải tệp bằng quyền cũ; nhật ký thể hiện tác vụ bị từ chối và sổ tiền không đổi |
| 6. Yêu cầu từ đầu mối | Đầu mối đoàn không có quyền theo cá nhân; yêu cầu bảng chi phí | Không tạo hoặc gửi bảng cá nhân, không suy quyền từ vai trò gửi danh sách; ghi xử lý yêu cầu không chứa nội dung phí và giữ nguyên phạm vi truy cập |

Các tiêu chí tách quyết định nhận diện, lịch hẹn, quyền dữ liệu và nghĩa vụ tài chính, vì thay đổi một lớp không tự cho phép thay đổi các lớp còn lại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một dòng danh sách có cột “được bảo lãnh” chưa đủ để ghi nhận khoản phải thu BL-X?
2. Khác biệt nghiệp vụ giữa giữ chỗ hạn mức và tiền thu đã đối chiếu là gì?
3. Vì sao cả tổng đoàn đúng và trần đoàn còn đủ vẫn chưa chứng minh một yêu cầu giữ chỗ hợp lệ?
4. Sau khi điều chỉnh giảm trách nhiệm đã được duyệt nhưng chưa hoàn tiền, cần thể hiện thêm trạng thái nào để phương trình đối chiếu đúng?
5. Vì sao ẩn tên hoặc thay tên bằng token trong bản xuất không tự tạo quyền gửi cho đầu mối doanh nghiệp?
6. Điều gì phải giữ nguyên và điều gì phải lưu thêm khi chỉ sửa một phiên bản kết quả, không có điều chỉnh phí?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Danh sách là nguồn đầu vào, chưa xác minh đúng cá nhân, phạm vi và phê duyệt cam kết. Chỉ sau khi có căn cứ theo người và dòng phí hợp lệ mới chốt phần BL-X chịu; nội dung trong tệp không tự tạo nghĩa vụ hay quyền truy cập.
2. Giữ chỗ khóa một phần khả năng phân bổ để tránh sử dụng trùng, không chứng minh đã thu tiền hoặc đã phát sinh phí. Tiền thu đã đối chiếu là số ghi nhận có nguồn và đã gán đúng bên/người/nghĩa vụ; thu công nợ không làm trần đã dùng quay lại.
3. Còn phải kiểm tra cá nhân đã xác minh, cam kết và phiên bản/phạm vi có hiệu lực, trần người và các giữ chỗ đồng thời. Một tổng đúng vẫn có thể chứa tiền gán sai người, khoản dư hoặc thiếu bị bù chéo.
4. Ghi khoản **còn phải hoàn** theo từng bên thực trả, tách khỏi trạng thái đã hoàn. Khi chưa hoàn, tiền thuần chưa giảm; công thức `trách nhiệm = tiền thuần + còn phải trả − còn phải hoàn` diễn giải được chênh lệch đó.
5. Token có thể nối lại với danh sách nguồn và tổng nhóm nhỏ có thể bị suy ngược. Quyền xem cần được xác định riêng theo mục đích/người nhận/phạm vi; trong mô hình của bài không cấp đầu mối ngoài quyền xem bảng cá nhân.
6. Giữ nguyên phí, phân bổ trách nhiệm, tiền và quyền truy cập nếu không có sự kiện hợp lệ tương ứng. Lưu phiên bản kết quả cũ/mới, lượt và dịch vụ liên quan, lý do và người duyệt để truy được nguồn mà không đánh đồng sửa kết quả với sửa viện phí.

</details>

## Checklist nghiệm thu

- [ ] Mỗi dòng thành viên truy được về `person_ref` đã xác minh; tệp cập nhật và sự kiện nhận lại không tạo người hay cam kết trùng.
- [ ] Danh sách, phê duyệt cam kết, giữ chỗ, trách nhiệm và tiền thu có trạng thái riêng; không dùng một cờ “đoàn đã trả”.
- [ ] Cả `U+H≤L` cấp đoàn và `U(i)+H(i)≤trần người(i)` được kiểm tra trên cùng trạng thái nhất quán; phép thử đồng thời không vượt trần.
- [ ] Chuyển giữ chỗ sang số đã dùng chỉ tính một lần; thanh toán công nợ không làm giảm `U`.
- [ ] Phí từng dòng bằng tổng trách nhiệm đã chốt; khoản chờ xác định không bị tự ép thành phần người bệnh chịu.
- [ ] Khoản thu gộp có các dòng phân bổ theo người/nghĩa vụ và tổng không vượt khoản thu; phần chưa rõ nằm ở hàng chờ riêng.
- [ ] Khoản còn phải trả và còn phải hoàn được thể hiện riêng theo người/bên; không bù chéo dù tổng đoàn có vẻ khớp.
- [ ] Hủy đã duyệt lưu bản gốc, phần đảo theo từng bên, nghĩa vụ hoàn và xác nhận hoàn mô phỏng riêng; chạy lại không nhân số tiền.
- [ ] Lịch trùng và gộp hồ sơ có xác minh/phê duyệt phù hợp; không cộng cam kết trùng hoặc xóa lịch sử lượt đã có.
- [ ] Sửa kết quả giữ đủ dòng phiên bản và nguồn gốc; không tự sửa viện phí hoặc mở quyền xem kết quả cho đầu mối đoàn.
- [ ] Kiểm thử phủ xem trực tiếp, tìm kiếm, tổng, tệp xuất và tác vụ chờ sau thu hồi quyền; tài khoản một người không lấy được dữ liệu người khác.
- [ ] Dữ liệu và các vai trò đều giả lập; không có đầu ra gửi doanh nghiệp, chuyển tiền thật, quy tắc quyền lợi bảo hiểm thật hoặc điều kiện hạn chế chăm sóc theo trần/công nợ.

## 11. Kết luận nghiệp vụ

Bảo lãnh theo đoàn là cách tổ chức chương trình và phối hợp đầu mối, không phải lý do hòa lẫn hồ sơ, hạn mức, công nợ hay quyền riêng tư của các thành viên. Thiết kế tốt giữ được đường đi **đoàn → thành viên đã xác minh → cá nhân → lượt → dòng dịch vụ → phân bổ trách nhiệm → khoản thu/hoàn**, cùng phiên bản và dấu vết ở mỗi lần thay đổi.

Khi tổng đoàn và từng dòng người cùng khớp, trần không bị tiêu dùng kép, tiền hoàn về đúng bên đã trả và đầu ra chỉ chứa dữ liệu mà vai trò được phép xem, quy trình mới đạt ý nghĩa đối chiếu theo từng người. Không được thay bốn điều kiện đó bằng một cờ “đã thanh toán theo đoàn”.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây dùng để tra cứu cách phân tách dữ liệu và truy vết trong y tế. Bộ trần đoàn/trần người, cách chia phí và trạng thái kiểm thử trong bài là thiết kế mô phỏng của bài học, không phải quy định do HL7 ban hành, không xác định quyền lợi bảo hiểm hay quyền tiết lộ cho doanh nghiệp; bài không yêu cầu xây tích hợp FHIR.

1. [HL7 FHIR R5 — Account: Scope, Boundaries and Background](https://hl7.org/fhir/R5/account.html): Tra cứu vai trò bản ghi tài khoản, chủ thể và bên chịu trách nhiệm; đặc tả phân biệt mô hình trao đổi với tính toán phân bổ bên trong hệ thống viện phí.
2. [HL7 FHIR R5 — PaymentReconciliation: Scope and Usage](https://hl7.org/fhir/R5/paymentreconciliation.html): Tra cứu liên kết khoản thanh toán gộp với các mục tài chính cụ thể để đối chiếu; phân biệt thông tin chấp thuận và thông tin thanh toán, không suy rằng có cam kết nghĩa là tiền đã về.
3. [HL7 FHIR R5 — Provenance: Scope and Relationships](https://hl7.org/fhir/R5/provenance.html): Tra cứu thông tin về hoạt động tạo/sửa một phiên bản, tác nhân và nguồn liên quan; hỗ trợ thiết kế dấu vết phiên bản cam kết, kết quả và bản điều chỉnh.
4. [HL7 FHIR R5 — Security: General Considerations](https://hl7.org/fhir/R5/security.html): Tra cứu phân biệt xác thực, quyết định quyền và nhật ký; FHIR không tự là một giao thức bảo mật và không tự cấp quyền xem hay xuất dữ liệu theo đoàn.
