# Điều chỉnh kế hoạch tuyển sinh sau khi đã nhận hồ sơ

> **Trọng tâm:** Phân tích tác động của một bản điều chỉnh tuyển sinh lên chỗ đã phân bổ, từng nhóm hồ sơ và khả năng đào tạo của đúng khóa. **Nguyên tắc cốt lõi:** Chỉ kích hoạt phương án đã đủ thẩm quyền và điều kiện thực thi; không dùng chỉ tiêu mới để xóa nghĩa vụ cũ hoặc ghi đè lịch sử xét tuyển.

## Mục tiêu học tập

- Phân loại hồ sơ thành các nhóm loại trừ lẫn nhau và tính số chỗ đang phân bổ theo đúng đơn vị chỉ tiêu.
- Lập ma trận chuyển tiếp chỉ rõ nhóm hồ sơ, phiên bản áp dụng, thời điểm và chứng cứ phải giữ.
- Kiểm chứng phương án giảm chỉ tiêu hoặc chuyển lựa chọn bằng điều kiện nguồn, đích, sự đồng ý và đối soát tiền.
- Đặc tả cách xử lý tranh chỗ cuối, yêu cầu gửi lại và sự kiện xác nhận đến trước hạn nhưng được xử lý muộn.
- Đánh giá khả năng tiếp nhận theo chương trình của khóa, chuỗi tiên quyết, lịch lớp, nhu cầu học lại và quyết định công nhận tín chỉ.

## 1. Vấn đề nghiệp vụ

Khi chưa mở nhận hồ sơ, thay đổi một kế hoạch tuyển sinh chủ yếu ảnh hưởng đến công tác chuẩn bị. Sau khi đã nhận hồ sơ, cùng một thay đổi có thể ảnh hưởng đến cơ hội được xét tuyển, khoản phí đã thu, thư mời đã phát hành và chương trình đào tạo mà thí sinh dự kiến theo học.

Ví dụ, cơ sở đào tạo muốn giảm chỉ tiêu một ngành từ 60 xuống 45 vì không còn đủ nguồn lực. Thay số `60` thành `45` trên màn hình chưa giải quyết được các câu hỏi:

- Đã có bao nhiêu người nhập học, xác nhận hoặc đang giữ thư mời còn hiệu lực?
- Hồ sơ nộp trước thay đổi được xét theo điều kiện cũ hay mới?
- Có được chuyển thí sinh sang ngành, cơ sở hoặc khóa khác không? Ai phải đồng ý?
- Danh sách chờ được gọi tiếp theo thứ tự nào?
- Người đã đóng tiền nhưng không thể tiếp tục sẽ được xử lý thế nào?
- Phiên bản nào phải xuất hiện trên cổng tuyển sinh, thông báo, kết quả xét và hồ sơ kiểm tra sau này?

Đích của phân tích nghiệp vụ là tạo ra một phương án thay đổi **thực hiện được, có thẩm quyền và giải trình được cho từng nhóm hồ sơ**, thay vì chỉ cập nhật thông tin quảng bá.

### Phạm vi bài học

Bài tập trung vào điều chỉnh kế hoạch khi hồ sơ đã phát sinh: chỉ tiêu, phạm vi tuyển, phương thức xét, tiêu chí, thời hạn và phương án tiếp tục xử lý hồ sơ. Các kỹ thuật BA cơ bản như cách tổ chức phỏng vấn hoặc viết yêu cầu tổng quát không được trình bày lại.

Các quy tắc và con số trong tình huống dưới đây thuộc **cơ sở đào tạo giả định Minh Sơn**, không phải quy định chung cho mọi trường. Khi áp dụng thực tế phải xác định cơ sở, trình độ, loại hình đào tạo, đợt tuyển, khóa và phiên bản chính sách có hiệu lực. Bài không khẳng định trường hợp nào được phép điều chỉnh theo pháp luật hiện hành.

## 2. Những đối tượng cần phân biệt trước khi phân tích thay đổi

| Đối tượng | Ý nghĩa trong nghiệp vụ | Rủi ro khi nhầm lẫn |
|---|---|---|
| Kế hoạch tuyển sinh | Phạm vi tuyển, chỉ tiêu, phương thức, lịch và các điều kiện áp dụng | Dùng bản mới thay toàn bộ lịch sử xét của bản cũ |
| Đợt tuyển sinh | Một khoảng tổ chức tiếp nhận và xét tuyển trong kế hoạch | Cộng chỉ tiêu các đợt dù chúng dùng chung một tổng chỉ tiêu |
| Đơn vị chỉ tiêu | Phạm vi được cấp số lượng tuyển, chẳng hạn ngành, trình độ, cơ sở, hình thức và khóa | Lấy chỗ trống ở cơ sở khác để bù mà chưa được phép |
| Hồ sơ dự tuyển | Dữ liệu và chứng cứ thí sinh nộp để được xét | Coi một hồ sơ là một người đã nhập học |
| Nguyện vọng | Một lựa chọn của thí sinh, có thể nằm trong cùng hồ sơ | Đếm một thí sinh có ba nguyện vọng thành ba người tuyển được |
| Kết quả xét tuyển | Quyết định đánh giá một hồ sơ/nguyện vọng theo bộ quy tắc xác định | Sửa điểm hoặc kết quả cũ nhưng không lưu căn cứ |
| Thư mời nhập học | Đề nghị nhập học có thời hạn và điều kiện cụ thể | Không tính thư mời còn hiệu lực khi xác định chỗ đã cam kết |
| Xác nhận nhập học | Phản hồi chấp nhận của thí sinh theo quy trình cơ sở | Coi việc bấm xác nhận đương nhiên đã hoàn tất nhập học |
| Hồ sơ nhập học | Việc hoàn tất điều kiện trở thành người học của một khóa | Đổi khóa hoặc chương trình vì kế hoạch tuyển sinh vừa đổi |

Tuyển sinh tạo nguồn người học cho các hoạt động đào tạo sau này nhưng không đồng nhất với chúng:

- **Học phần** là đơn vị học tập trong danh mục và chương trình.
- **Lớp học phần** là một lần tổ chức học phần với kỳ học, lịch, giảng viên và sức chứa cụ thể.
- **Kỳ học** là khoảng tổ chức hoạt động đào tạo.
- **Lần đăng ký học phần** ghi nhận một người học đăng ký một lớp học phần, kể cả học lại theo chính sách.
- **Lần thi** ghi nhận một lần dự thi hoặc xử lý dự thi; không phải một lần đăng ký học phần mới.

Tăng thêm 15 người nhập học không tự động tạo thêm 15 chỗ trong mọi lớp học phần. Giảm chỉ tiêu tuyển sinh cũng không tự động hủy đăng ký học phần, lần thi hoặc kết quả đã phát sinh của người đã nhập học.

## 3. Xác lập đường cơ sở có thể đối chiếu

Trước khi đề xuất điều chỉnh, cần có ảnh chụp nghiệp vụ tại một mốc xác định. Số liệu phải truy ngược được đến hồ sơ và sự kiện gốc, không chỉ là tổng trên báo cáo.

Một đường cơ sở tối thiểu gồm:

1. **Kế hoạch đang có hiệu lực:** mã, phiên bản, quyết định phê duyệt, các đơn vị chỉ tiêu và lịch công bố.
2. **Chính sách áp dụng:** quy chế tuyển sinh của cơ sở, phiên bản tiêu chí xét, chính sách phí/hoàn phí, thẩm quyền thay đổi và xử lý ngoại lệ.
3. **Tình trạng hồ sơ:** bản nháp, đã tiếp nhận, thiếu chứng cứ, đủ điều kiện, đang xét, đã có kết quả, khiếu nại đang mở, đã rút hoặc bị loại.
4. **Nghĩa vụ với thí sinh:** thư mời còn hiệu lực, xác nhận, nhập học, tiền đã nhận và thông báo đã gửi.
5. **Nguồn lực đào tạo:** khả năng đáp ứng theo ngành, cơ sở, hình thức và chương trình của khóa dự kiến tuyển.
6. **Thời điểm chốt số liệu:** có những giao dịch nào đến sau mốc chốt, và chúng sẽ được xử lý theo bản nào.

### 3.1. Không cộng các trạng thái chồng lấn

Một người có thể xuất hiện trong cả báo cáo “đã có thư mời”, “đã xác nhận” và “đã nhập học”. Khi tính số chỗ đã phân bổ, phải phân loại về các nhóm loại trừ lẫn nhau.

Trong tình huống Minh Sơn, chính sách `MS-TS-2027-v1` quy định:

- `N`: đã hoàn tất nhập học.
- `C`: đã xác nhận, chưa hoàn tất nhập học và còn trong thời hạn giữ chỗ.
- `O`: có thư mời còn hiệu lực, chưa xác nhận và chưa nhập học.
- `W`: danh sách chờ, chưa có quyền giữ chỗ.

Với giả định mỗi người có tối đa một chỗ đang giữ trong cùng đơn vị chỉ tiêu:

```text
Số chỗ đang được phân bổ A = N + C + O
Số chỗ còn có thể phân bổ S = Q - A
```

`Q` là chỉ tiêu đã được phê duyệt cho đúng phạm vi đang tính. Nếu `S < 0`, phải thể hiện phần vượt, không được đổi số âm thành 0 rồi coi kế hoạch đã cân bằng.

Đây là công thức của tình huống, không phải cách tính bắt buộc ở mọi cơ sở. Nếu một cơ sở sử dụng cơ chế phát hành thư mời vượt số chỗ dự kiến, phải có mô hình rủi ro và thẩm quyền riêng; không suy ra quyền đó từ công thức trên.

### 3.2. Đếm theo phạm vi và định danh phù hợp

Một người có thể có nhiều hồ sơ hoặc nguyện vọng. Báo cáo cần tách:

- Số hồ sơ nhận được để đo khối lượng xử lý.
- Số người duy nhất để phân tích nhu cầu.
- Số nguyện vọng theo ngành để xét lựa chọn.
- Số chỗ đã phân bổ theo quy tắc giữ chỗ.

Khi chuyển ngành, chỉ tiêu nguồn và đích phải được đối chiếu theo hai phạm vi cụ thể. Không trừ ở ngành nguồn nếu thí sinh mới chỉ được mời cân nhắc chuyển.

## 4. Phân loại thay đổi để tìm đúng tác động

| Loại thay đổi | Nội dung cần xác định | Đối tượng có thể bị ảnh hưởng |
|---|---|---|
| Tăng hoặc giảm chỉ tiêu | Thẩm quyền, nguồn lực, phần đã phân bổ, giới hạn chung và giới hạn thành phần | Người giữ chỗ, danh sách chờ, đợt xét tiếp theo |
| Đổi ngành, cơ sở, hình thức học | Phạm vi cấp chỉ tiêu, điều kiện xét, chương trình và cam kết đã công bố | Hồ sơ có lựa chọn liên quan, người được đề nghị chuyển |
| Đổi phương thức hoặc tiêu chí xét | Điểm, trọng số, điều kiện dự tuyển, cách xử lý đồng hạng | Hồ sơ chưa xét, đã xét hoặc có kết quả đang bị phản ánh |
| Đổi lịch tiếp nhận, bổ sung chứng cứ, xác nhận | Mốc mới, múi giờ, hồ sơ đang dở, sự cố cổng nộp | Người chưa nộp, đã nộp, đang chờ phản hồi |
| Đổi khoản thu hoặc điều kiện tài chính | Khoản nào, thời điểm áp dụng, người đã nộp, chính sách hoàn/đối soát | Người đã thanh toán và người có thư mời |
| Tạm dừng hoặc hủy một phạm vi tuyển | Cơ sở quyết định, phương án thay thế, quyền lựa chọn và xử lý tiền | Toàn bộ hồ sơ và nghĩa vụ chưa kết thúc |
| Sửa lỗi dữ liệu công bố | Dữ liệu đúng đã được phê duyệt, ai đã nhìn thấy bản sai, hậu quả thực tế | Những người đã hành động dựa trên thông tin sai |

Không nên phân loại chỉ theo tên “đính chính”. Nếu thông tin sai đã khiến người dự tuyển chọn ngành hoặc đóng tiền, tác động cần được xử lý như một thay đổi ảnh hưởng đến thí sinh, dù nguyên nhân ban đầu là lỗi nhập liệu.

## 5. Thiết kế phiên bản và quy tắc chuyển tiếp

### 5.1. Bốn mốc không nên dùng thay nhau

Một đề nghị thay đổi thường có ít nhất bốn mốc:

1. Thời điểm tạo đề nghị.
2. Thời điểm người có thẩm quyền phê duyệt.
3. Thời điểm công bố cho đúng nhóm đối tượng.
4. Thời điểm bắt đầu áp dụng nghiệp vụ.

Phê duyệt lúc 10:00 không có nghĩa mọi hồ sơ nộp lúc 10:01 đã được biết và chấp nhận điều kiện mới. Mốc áp dụng phải được nêu rõ trong quyết định và quy tắc chuyển tiếp; không mặc định bằng thời gian lưu bản ghi.

Nếu cần tạm dừng phát hành thư mời để chốt số liệu, lệnh tạm dừng cũng phải có phạm vi, người phê duyệt, thời điểm và cách xử lý giao dịch đang diễn ra. Một bản đề nghị chưa duyệt không được tự đóng cổng tuyển sinh.

### 5.2. Ma trận áp dụng theo nhóm hồ sơ

Ví dụ sau là **phương án đề xuất**, chỉ có hiệu lực khi được Minh Sơn phê duyệt:

| Nhóm tại mốc chuyển đổi | Phương án cần ghi trong quyết định | Chứng cứ cần giữ |
|---|---|---|
| Chỉ lưu nháp, chưa nộp | Hiển thị bản mới trước khi nộp; yêu cầu xác nhận lại nếu trường quan trọng đổi | Bản điều kiện hiển thị và sự kiện xác nhận |
| Đã nộp, chưa đủ chứng cứ | Nêu rõ thời hạn bổ sung và bộ điều kiện tiếp tục xét; không tự coi là hồ sơ mới | Thời điểm tiếp nhận, yêu cầu bổ sung, phiên bản áp dụng |
| Đủ điều kiện, chưa xét | Tiếp tục theo bản cũ hoặc theo cơ chế chuyển tiếp được duyệt | Căn cứ chọn bản và danh sách hồ sơ thuộc nhóm |
| Đã xét, chưa phát hành thư mời | Quyết định có cần xét lại không; không phát hành kết quả cũ nếu đã bị thay thế hợp lệ | Kết quả trước/sau và lý do xét lại |
| Đang giữ thư mời | Xử lý nghĩa vụ giữ chỗ và thời hạn đã thông báo trước khi phân bổ lại | Thư mời, hiệu lực, phản hồi của thí sinh |
| Đã xác nhận hoặc nhập học | Kiểm tra cam kết hiện hữu, chương trình và phương án tiếp tục học | Hồ sơ nhập học, phiên bản chương trình, quyết định riêng nếu có |
| Đã rút hoặc bị loại | Không tự mở lại; chỉ xử lý khi quyết định điều chỉnh xác định rõ nhóm này | Lý do đóng, đề nghị xem xét lại, quyết định mới |
| Có khiếu nại chưa giải quyết | Giữ liên kết với quy tắc và chứng cứ của quyết định bị khiếu nại | Hồ sơ khiếu nại, bản chính sách liên quan, kết quả xử lý |

Cần trả lời cả trường hợp một hồ sơ thay đổi trạng thái ngay tại mốc chuyển đổi. Ví dụ, người giữ thư mời xác nhận trong lúc kế hoạch đang được kích hoạt. Quy tắc phải dựa trên thời điểm tiếp nhận sự kiện hợp lệ, không dựa vào lúc nhân viên mở màn hình.

### 5.3. Không dùng một trường “phiên bản mới nhất” cho mọi việc

Một hồ sơ nên truy ra được:

- Bản kế hoạch và điều kiện đã công bố khi tiếp nhận.
- Bản quy tắc đã dùng cho từng lần xét.
- Quyết định chuyển tiếp hoặc ngoại lệ, nếu có.
- Bản thư mời và cam kết đã gửi.
- Chương trình đào tạo áp dụng khi nhập học vào khóa cụ thể.

Nhờ vậy, một hồ sơ tiếp nhận theo `v1` có thể được xét lại theo `v2` nếu quyết định chuyển tiếp cho phép, nhưng lịch sử lần xét theo `v1` vẫn còn. Đổi phiên bản hiện hành không phải lý do để ghi đè các lần xét cũ.

## 6. Quy trình điều chỉnh từ đề nghị đến có hiệu lực

```mermaid
flowchart TD
    A["Đề nghị và xác định phạm vi"] --> B["Chốt đường cơ sở và nghĩa vụ giữ chỗ"]
    B --> C["Lập phương án và quy tắc chuyển tiếp"]
    C --> D["Thẩm định nguồn lực, chương trình và tài chính"]
    D --> E{"Được phê duyệt đúng thẩm quyền?"}
    E -->|Chưa| C
    E -->|Có| F["Công bố và xử lý từng nhóm hồ sơ"]
    F --> G{"Đủ điều kiện kích hoạt theo dữ liệu mới nhất?"}
    G -->|Chưa| H["Giữ bản hiện hành và xử lý ngoại lệ"]
    H --> C
    G -->|Có| I["Kích hoạt bản mới và đối soát"]
    I --> J["Đóng thay đổi khi chênh lệch đã được xử lý"]
```

Nhánh quay lại không cho phép tự sửa quyết định đã duyệt. Khi phương án đổi về bản chất, phải thẩm định và phê duyệt lại theo thẩm quyền của cơ sở; trong lúc đó chỉ thực hiện biện pháp tạm thời đã được cho phép.

### Bước 1: Tiếp nhận lý do và định phạm vi

Đề nghị phải chỉ ra vấn đề thật: nguồn lực giảm, nhu cầu tăng, sai dữ liệu, thay đổi khả năng tổ chức chương trình hoặc thay đổi điều kiện được phép tuyển. Ghi rõ ngành, cơ sở, hình thức, khóa, đợt và chỉ tiêu nào bị tác động.

“Giảm tuyển năm tới” chưa đủ nếu trong năm có nhiều đợt dùng chung chỉ tiêu và đã có một đợt phát hành thư mời.

### Bước 2: Chốt đường cơ sở và kiểm tra chênh lệch

Đối soát dữ liệu tuyển sinh, nhập học và tài chính ở cùng một mốc. Liệt kê giao dịch đang xử lý, thư mời gần hết hạn, hồ sơ đang chờ giải quyết và thông báo gửi chưa thành công.

Không dùng tỷ lệ “thường chỉ 70% người trúng tuyển sẽ nhập học” để tự xóa nghĩa vụ của 30% còn lại.

### Bước 3: Xây phương án cùng phương án dự phòng

Mỗi phương án cần có:

- Nội dung thay đổi và lý do.
- Số lượng bị ảnh hưởng theo từng trạng thái.
- Khả năng tổ chức đào tạo sau điều chỉnh.
- Quy tắc chuyển tiếp, thời hạn và quyền lựa chọn của từng nhóm.
- Cách xử lý thư mời, tiền, hồ sơ rút/chuyển và khiếu nại.
- Điều kiện kích hoạt, điều kiện phải dừng và phương án nếu không đủ người đồng ý.

Ví dụ, “chuyển ba người sang ngành khác” chưa phải phương án khả thi nếu chưa xác nhận ba người đó đủ điều kiện, ngành đích có chỗ và việc chuyển có sự đồng ý theo chính sách.

### Bước 4: Thẩm định đúng nội dung

| Bộ phận/vai trò | Nội dung cần xác nhận |
|---|---|
| Tuyển sinh | Hồ sơ, thứ tự xét, chỉ tiêu, thông báo và khả năng xử lý theo nhóm |
| Đơn vị đào tạo | Chương trình theo khóa, điều kiện đầu vào và khả năng tổ chức học |
| Đơn vị quản lý nguồn lực | Giảng viên, phòng, phòng thực hành và khả năng tiếp nhận tại cơ sở |
| Tài chính | Khoản đã thu, khoản còn phải thu, hoàn hoặc chuyển tiền đúng chính sách |
| Bộ phận phụ trách tuân thủ | Căn cứ, thẩm quyền và nghĩa vụ thông tin của cơ sở |
| Người có thẩm quyền phê duyệt | Chọn phương án, giới hạn, thời điểm và trách nhiệm thực hiện |

Phân quyền cụ thể phải theo quy chế Minh Sơn hoặc cơ sở thực tế, không mặc định phòng tuyển sinh có quyền quyết định mọi thay đổi.

### Bước 5: Phê duyệt kèm điều kiện thực thi

Quyết định cần nêu chính xác bản nào được thay thế ở phạm vi nào. Một thay đổi của ngành A tại cơ sở X không nên vô tình sửa chỉ tiêu ngành A tại cơ sở Y.

Các điều kiện tiền đề phải kiểm chứng được, chẳng hạn “chỉ kích hoạt mức 45 khi số chỗ đang phân bổ không quá 45 và các nghĩa vụ bị ảnh hưởng đã có phương án hợp lệ”. Nếu chưa đáp ứng, giữ nguyên bản hiện hành hoặc thực hiện biện pháp tạm thời đã được duyệt, không giả định đã hoàn tất.

### Bước 6: Công bố và xử lý theo nhóm

Đồng bộ thông tin công khai, cổng hồ sơ, hướng dẫn nhân viên và thư gửi đối tượng bị ảnh hưởng. Theo dõi riêng:

- Đã công bố.
- Đã gửi đến thí sinh.
- Gửi thành công hoặc thất bại.
- Thí sinh đã xác nhận lựa chọn, nếu nghiệp vụ cần sự đồng ý.

Một thông báo đã gửi không thay thế cho sự đồng ý chuyển ngành. Thí sinh không phản hồi cũng không tự động trở thành người đồng ý, trừ khi một cơ chế áp dụng cụ thể đã được xác lập hợp lệ và được kiểm tra về phạm vi.

### Bước 7: Kích hoạt, đối soát và đóng thay đổi

Khi kích hoạt, kiểm tra lại số chỗ và giao dịch mới nhất. Sau kích hoạt phải đối soát tổng theo đơn vị chỉ tiêu, bản kế hoạch đang hiển thị, hồ sơ còn treo, tiền và kết quả thông báo.

Chỉ đóng yêu cầu thay đổi khi các ngoại lệ đã có chủ xử lý và không còn chênh lệch chưa giải thích. Các hồ sơ khiếu nại có thể tiếp tục mở theo quy trình riêng; không xóa liên kết của chúng chỉ để đóng yêu cầu cho đẹp báo cáo.

## 7. Sản phẩm mẫu: giảm chỉ tiêu khi đã có thư mời

### 7.1. Dữ kiện và chính sách giả định

Cơ sở Minh Sơn tuyển ngành A, hình thức toàn thời gian, cơ sở X, khóa `K2027`, đợt `D1`. Kế hoạch `MS-TS-2027-v1` có chỉ tiêu 60. Theo phiên bản này, thư mời còn hiệu lực được giữ một chỗ; danh sách chờ chưa được giữ chỗ.

Tại 09:00 ngày 15/07/2027, các nhóm loại trừ lẫn nhau như sau:

| Nhóm | Số người | Tính vào chỗ đang phân bổ? |
|---|---:|---|
| Đã nhập học `N` | 28 | Có |
| Đã xác nhận, chưa nhập học `C` | 12 | Có |
| Thư mời còn hiệu lực, chưa xác nhận `O` | 8 | Có |
| Danh sách chờ `W` | 10 | Không |

Nguồn lực thay đổi khiến đơn vị đào tạo đề nghị giảm chỉ tiêu ngành A xuống 45. Ngành B cùng cơ sở có năm chỗ còn có thể phân bổ theo kế hoạch đã duyệt. Minh Sơn có chính sách chuyển lựa chọn `MS-CHUYEN-2027-v1`: chỉ chuyển khi thí sinh đủ điều kiện của ngành đích, đồng ý rõ ràng và có chỗ đích được giữ hợp lệ. Bài tập không giả định mọi người của ngành A đều đủ điều kiện ngành B.

Theo chính sách `MS-TS-2027-v1`, danh sách chờ được sắp theo điểm xét giảm dần; đồng điểm theo kết quả bốc thăm đã lưu của đợt xét. Không xếp lại theo thời gian nhân viên xử lý.

### 7.2. Kiểm tra tính khả thi trước khi chọn phương án

```text
A hiện tại = 28 + 12 + 8 = 48
S theo kế hoạch đang có hiệu lực = 60 - 48 = 12
S nếu lập tức áp dụng chỉ tiêu 45 = 45 - 48 = -3
```

Đề nghị giảm ngay xuống 45 làm thiếu ba chỗ so với số đang phân bổ. Chỉ nhìn 28 người đã nhập học rồi kết luận “còn 17 chỗ” sẽ bỏ qua 20 người đang giữ quyền theo thư mời hoặc xác nhận.

Các phương án cần được thẩm định gồm:

1. Duy trì đủ nguồn lực để thực hiện 48 chỗ đang phân bổ và dừng cấp thêm thư mời theo quyết định phù hợp.
2. Chờ thư mời tự hết hạn theo điều kiện đã công bố, nếu các mốc của phương án cho phép; không giả định trước sẽ có ba người bỏ chỗ.
3. Đề nghị chuyển tự nguyện sang ngành B với kiểm tra điều kiện, chương trình, tài chính và chỗ đích cho từng người.
4. Tìm một phương án nguồn lực hoặc thay đổi phạm vi khác có thẩm quyền nếu các phương án trên không giải quyết được.

Không được tự hủy ba thư mời cuối, đổi tiêu chí để loại ba người hoặc chuyển ba hồ sơ bất kỳ chỉ để phép tính vừa mức 45.

### 7.3. Phương án được chọn trong ví dụ

Giả sử ba người trong nhóm `O` đáp ứng đầy đủ điều kiện ngành B và đồng ý chuyển theo chính sách. Ngành B giữ ba trong năm chỗ trống; quá trình chuyển hoàn tất và được đối soát trước khi kích hoạt kế hoạch giảm.

```text
Ngành A sau chuyển: 28 + 12 + (8 - 3) = 45 chỗ đang phân bổ
Ngành B: số chỗ còn có thể phân bổ giảm từ 5 xuống 2
```

Đường cơ sở mới phải ghi rõ ba định danh chuyển, chỗ nguồn đã giải phóng, chỗ đích đã cấp và xử lý tiền tương ứng. Không cộng “ba người chuyển” vào cả hai bên như người tuyển mới.

Kế hoạch `v2` chỉ được kích hoạt ở chỉ tiêu 45 khi điều kiện phê duyệt được đáp ứng. Năm thư mời còn lại của ngành A tiếp tục có hiệu lực theo phương án chuyển tiếp. Chưa có chỗ để mời người trong danh sách chờ.

Nếu một trong ba người rút lại đề nghị trước khi việc chuyển hoàn tất, số chỗ ngành A vẫn là 46. Phương án giảm xuống 45 chưa đủ điều kiện; không được xem một thư mời “đang chuyển” là chỗ đã trống.

### 7.4. Chỗ cuối và danh sách chờ

Sau khi `v2` có hiệu lực, một trong năm thư mời còn lại hết hạn hợp lệ, không có xác nhận hợp lệ đến trước hạn và không có quyết định gia hạn đang chờ áp dụng. Ngành A còn 44 chỗ đang phân bổ, tức có một chỗ có thể cấp tiếp.

Hai cán bộ đồng thời thao tác mời hai người khác nhau. Nghiệp vụ phải bảo đảm:

- Chỉ một người nhận chỗ cuối.
- Người được gọi phải là người đứng đầu danh sách chờ còn đủ điều kiện theo bản áp dụng.
- Sự kiện thư mời cũ hết hạn và chỗ mới được cấp đều có chứng cứ.
- Lặp lại thao tác hoặc gửi lại yêu cầu không phát sinh thêm thư mời giữ chỗ.
- Nếu gửi thông báo thư mời mới thất bại, xử lý theo chính sách thông báo; không tự cấp cùng chỗ cho người tiếp theo khi quyền giữ chỗ trước vẫn tồn tại.

Đây là tranh chấp một **chỗ tuyển sinh**. Danh sách chờ đăng ký **lớp học phần** là một đối tượng khác, có điều kiện tiên quyết, kỳ học, trùng lịch và sức chứa lớp riêng. Không dùng thứ tự chờ tuyển sinh để ưu tiên vào lớp học phần sau này.

### 7.5. Phiếu phương án hoàn chỉnh và điểm kiểm soát

Sau khi đã xác minh đủ điều kiện tại mục 7.3, bộ phận tuyển sinh lập phiếu sau để trình và thực hiện quyết định. Đây là sản phẩm nghiệp vụ của tình huống giả định, không phải mẫu quyết định pháp lý dùng chung cho mọi trường.

| Trường trên phiếu `MS-DC-01` | Giá trị và hành động phải kiểm chứng |
|---|---|
| Phạm vi | Minh Sơn, ngành A, cơ sở X, toàn thời gian, khóa K2027, đợt D1; không tác động chỉ tiêu cơ sở khác |
| Bản nguồn và bản đích | `MS-TS-2027-v1`, chỉ tiêu 60 → đề xuất `MS-TS-2027-v2`, chỉ tiêu 45 |
| Đường cơ sở | 09:00 ngày 15/07/2027: N=28, C=12, O=8, W=10; A=48, thiếu 3 so với mức đề nghị |
| Phương án được chọn | Chuyển tự nguyện đúng ba người thuộc O sang ngành B theo `MS-CHUYEN-2027-v1`; kiểm chứng B có 5 chỗ hợp lệ trước chuyển |
| Hồ sơ chuyển minh họa | O01, O02, O03 là ba định danh minh họa của chính ba người ở mục 7.3, không phải ba người phát sinh thêm; từng người có chứng cứ đủ điều kiện, đồng ý, chỗ đích và đối soát khoản tiền liên quan |
| Điều kiện kích hoạt | Đủ phê duyệt, công bố và quy tắc chuyển tiếp; ba chuyển đã hoàn tất, số liệu mới nhất A không quá 45, không có giao dịch giữ chỗ chưa được tính |
| Kết quả đối soát trước kích hoạt | A=28+12+5=45; B còn 2 chỗ; không có chỗ mới cho danh sách chờ của A |
| Chuyển tiếp | Giữ hiệu lực năm thư mời còn lại theo điều kiện được phê duyệt; giữ lịch sử xét, phản hồi và chương trình của người đã nhập học |
| Nhánh dừng | Nếu mới hoàn tất hai chuyển thì A=46; chưa kích hoạt mức 45, đưa lại phương án cho người có thẩm quyền, không tự hủy thư mời thứ ba |
| Công bố và tiền | Theo dõi riêng công bố, gửi thông báo, phản hồi lựa chọn, giao dịch hoàn/chuyển và đối soát; không coi lập lệnh hoàn là đã hoàn tiền |
| Kết thúc | Sau kích hoạt đối soát A=45, B còn 2, đúng bản công khai và không còn chênh lệch chưa giải thích; ngoại lệ có chủ xử lý và liên kết hồ sơ |

**Ba điểm phân tích thiết kế:**

1. **Tách phê duyệt khỏi kích hoạt:** quyết định có thể kèm điều kiện, còn số chỗ thay đổi liên tục. Kiểm tra lại ngay trước kích hoạt tránh dùng đường cơ sở đã cũ để hợp thức hóa một mức chỉ tiêu thiếu chỗ.
2. **Chuyển người đi cùng chuyển nghĩa vụ:** chỉ trừ nguồn khi chỗ đích, điều kiện và sự đồng ý đã hợp lệ. Nhờ vậy hồ sơ không mất cả hai chỗ và cũng không bị đếm như hai người tuyển mới.
3. **Lưu chứng cứ theo phiên bản và sự kiện:** phản hồi đồng ý, lần xét và giao dịch tiền có thời điểm, kết quả riêng. Một thông báo lỗi không xóa quyền giữ chỗ, còn thay bản công khai không thay lịch sử người đã được xét.

**Tiêu chí chấp nhận cho phiếu:**

| Mã | Given — dữ kiện đã có | When — thao tác | Then — kết quả bắt buộc |
|---|---|---|---|
| AC-01 | A=48, đề nghị Q=45, ba chuyển mới ở bước đề xuất | Yêu cầu kích hoạt v2 | Từ chối kích hoạt, chỉ ra thiếu 3 và giữ v1 có hiệu lực |
| AC-02 | Ba chuyển hoàn tất, A=45, B còn 2, đủ các điều kiện khác | Kích hoạt v2 | A dùng Q=45; năm thư mời còn lại được bảo toàn, chưa gọi người chờ |
| AC-03 | Hai chuyển hoàn tất, một người chưa đồng ý | Chạy đối soát | Ghi A=46, B còn 3; chặn kích hoạt mức 45 và đưa phương án xử lý tiếp |
| AC-04 | Sau v2, A=44 do một thư mời hết hạn hợp lệ; hai yêu cầu tranh chỗ | Cấp chỗ và gửi lại yêu cầu do lỗi mạng | Tối đa một quyền giữ chỗ mới theo đúng thứ tự chờ; lần gửi lại không tạo quyền thứ hai |

## 8. Kiểm tra tác động đến chương trình và tổ chức đào tạo

Đề xuất tăng tuyển hoặc chuyển ngành phải được kiểm tra theo **chương trình áp dụng cho khóa**, không chỉ theo danh mục tên ngành hiện tại.

Ví dụ, chương trình `A-K2027-v1` quy định học phần `A101` ở kỳ đầu là điều kiện tiên quyết của `A201`. Muốn tăng thêm người không thể chỉ hứa mở thêm một lớp `A201` ở kỳ sau nếu kỳ đầu không có đủ chỗ cho `A101`.

| Câu hỏi kiểm tra | Dữ liệu cần dùng | Ý nghĩa đối với điều chỉnh tuyển sinh |
|---|---|---|
| Có đủ chỗ học kỳ đầu? | Chương trình khóa, dự kiến lớp học phần, sức chứa và nhu cầu của các nhóm người học | Không đồng nhất tổng tuyển với tổng chỗ danh nghĩa của các lớp |
| Có xung đột lịch bắt buộc? | Tổ hợp lớp khả thi, lịch dự kiến, cơ sở và thời gian di chuyển nếu có | Hai lớp còn chỗ nhưng trùng lịch có thể không tạo ra một lộ trình học được |
| Học phần tiên quyết có tổ chức kịp? | Chuỗi tiên quyết của đúng chương trình | Tránh tăng tuyển nhưng không thể học tiếp đúng tiến độ dự kiến |
| Có người học lại dùng chung nguồn lực? | Dự báo học lại, chính sách đăng ký và kế hoạch mở lớp | Không coi toàn bộ chỗ lớp là dành cho người mới |
| Có công nhận tín chỉ cho người chuyển? | Học phần đã học, kết quả, đối sánh và chính sách công nhận của cơ sở | Không cam kết miễn học chỉ vì hai học phần giống tên |
| Có đủ khả năng tổ chức đánh giá? | Kế hoạch đánh giá, nguồn lực thi và quy trình xử lý kết quả | Tăng số người có thể làm tăng khối lượng thi, học lại và xử lý phúc khảo |

Các kiểm tra này là điều kiện khả thi của phương án tuyển sinh, không phải thao tác tự tạo đăng ký hoặc lần thi. Khi người học nhập học, việc đăng ký, học lại, phúc khảo và công nhận tín chỉ tiếp tục theo đúng chính sách học vụ, khóa và phiên bản được chỉ định.

Nếu chuyển thí sinh sang ngành B dẫn đến chương trình khác, thông tin cho thí sinh phải nêu điều đó. Không chỉ sửa nhãn ngành trên hồ sơ rồi giữ mọi cam kết về lộ trình, học phí hoặc công nhận tín chỉ của ngành A.

## 9. Quy tắc nghiệp vụ cần chốt

Các quy tắc sau minh họa cách đặc tả cho tình huống Minh Sơn. Chúng chỉ có giá trị trong phạm vi quyết định và các bản chính sách đã nêu.

| Mã | Quy tắc | Điều cần xác minh |
|---|---|---|
| TS-DC-01 | Bản đề nghị không làm thay đổi kế hoạch có hiệu lực | Người dự tuyển vẫn thấy bản hiện hành cho tới mốc hợp lệ |
| TS-DC-02 | Giảm chỉ tiêu không tự hủy chỗ đã được phân bổ | Danh sách nghĩa vụ còn hiệu lực được giữ và đối soát |
| TS-DC-03 | Không kích hoạt chỉ tiêu mới thấp hơn số chỗ đang phân bổ nếu chưa có phương án xử lý hợp lệ | Tính lại `N + C + O` ngay trước kích hoạt |
| TS-DC-04 | Hồ sơ được gán quy tắc chuyển tiếp theo nhóm và sự kiện tại mốc áp dụng | Không phân nhóm bằng trạng thái hiện tại khi kiểm tra lại lịch sử |
| TS-DC-05 | Chuyển lựa chọn chỉ hoàn tất khi có điều kiện đích, đồng ý và chỗ đích hợp lệ | Trừ nguồn và cấp đích đúng một lần, không để hồ sơ mất cả hai chỗ |
| TS-DC-06 | Chỉ gọi danh sách chờ khi có chỗ phân bổ được và theo thứ tự đã xác định | Không ưu tiên người được cán bộ mở hồ sơ trước |
| TS-DC-07 | Thay đổi điều kiện xét phải xác định có xét lại kết quả cũ hay không | Lưu mỗi lần xét cùng bản quy tắc và lý do |
| TS-DC-08 | Thay đổi chương trình theo khóa cần quyết định riêng nếu vượt phạm vi kế hoạch tuyển sinh | Không tự thay chương trình của người đã nhập học |
| TS-DC-09 | Điều chỉnh phí không tự ghi đè giao dịch đã thu | Mỗi khoản hoàn/chuyển có căn cứ, trạng thái và đối soát |
| TS-DC-10 | Mỗi chỗ chỉ được phân bổ một lần tại một thời điểm | Hai thao tác tranh chỗ cuối không tạo hai quyền giữ chỗ |

Với từng quy tắc, cần xác định người sở hữu, nguồn phê duyệt và điều kiện ngoại lệ. “Cho phép cán bộ xử lý linh hoạt” không đủ để thiết kế một ngoại lệ liên quan đến cơ hội trúng tuyển.

## 10. Hồ sơ thay đổi và dữ liệu truy vết tối thiểu

### 10.1. Bản ghi yêu cầu điều chỉnh

| Nhóm thông tin | Nội dung |
|---|---|
| Định danh | Mã yêu cầu, cơ sở, khóa, kế hoạch nguồn và bản đích |
| Phạm vi | Đơn vị chỉ tiêu, đợt, ngành, cơ sở, hình thức và nhóm hồ sơ |
| Chênh lệch | Giá trị cũ, giá trị đề xuất, lý do và tài liệu chứng minh |
| Đường cơ sở | Mốc chốt, số liệu theo trạng thái, phiên bản dữ liệu đối soát |
| Căn cứ | Chính sách tuyển sinh, chương trình khóa, chính sách tài chính và chuyển lựa chọn liên quan |
| Chuyển tiếp | Điều kiện áp dụng, hồ sơ thuộc nhóm nào, cách xử lý giao dịch đang diễn ra |
| Phê duyệt | Người, vai trò, thời điểm, kết quả và điều kiện kèm theo |
| Thực hiện | Mốc công bố, mốc hiệu lực, thông báo, nhiệm vụ xử lý hồ sơ và đối soát |
| Kết thúc | Ngoại lệ còn mở, kết quả kiểm tra, lý do đóng hoặc rút yêu cầu |

### 10.2. Dòng thời gian phải dựng lại được

Một người kiểm tra độc lập cần trả lời được:

> Với hồ sơ này, tại thời điểm xét, cơ sở đã áp dụng kế hoạch nào, dựa trên dữ liệu nào, kết quả gì và vì sao sau đó kết quả thay đổi?

Do đó, lưu cả thời điểm sự kiện nghiệp vụ và thời điểm ghi nhận. Một xác nhận được tiếp nhận hợp lệ trước hạn nhưng được nhân viên xử lý sau hạn không nên bị đánh đồng với một xác nhận nộp trễ.

Thông tin công khai chỉ cần thể hiện những gì người dự tuyển cần biết. Danh sách hồ sơ, chứng cứ cá nhân và nội dung khiếu nại phải được giới hạn theo quyền truy cập của cơ sở, không đính kèm toàn bộ vào thông báo thay đổi.

## 11. Ngoại lệ dễ làm sai

### Hồ sơ đang thanh toán tại thời điểm đổi hạn

Cần xác định sự kiện nào chứng minh đã nộp hồ sơ hoặc thanh toán đúng hạn: tiếp nhận hồ sơ, ghi nhận giao dịch, xác nhận từ bên thanh toán hay đối soát sau đó. Cách xử lý phải theo chính sách của đợt tuyển. Không tự lấy thời gian kế toán nhìn thấy tiền làm mốc cho mọi trường hợp.

### Cổng nộp bị gián đoạn

Nếu có quyết định gia hạn vì sự cố, phải nêu nhóm được áp dụng và cách chứng minh. Chỉ gia hạn hồ sơ của người đã gửi email khiếu nại có thể tạo cách đối xử khác nhau với những người gặp cùng sự cố.

### Khiếu nại hoặc phúc khảo điểm đầu vào làm đổi thứ tự

Phúc khảo điểm dùng để xét tuyển có thể tạo một phiên bản kết quả đầu vào mới. Cần quyết định cách xét lại hồ sơ và xử lý danh sách chờ trong khi kết quả chưa cuối cùng. Không sửa điểm âm thầm rồi loại người đang giữ thư mời mà không có căn cứ xử lý nghĩa vụ đã phát sinh.

Phúc khảo điểm đầu vào khác với phúc khảo điểm học phần sau nhập học; hai quá trình có đối tượng, chính sách và hệ quả khác nhau.

### Hủy yêu cầu điều chỉnh sau khi đã thực hiện một phần

Nếu mới ở trạng thái đề nghị, có thể rút đề nghị theo thẩm quyền. Nếu đã gửi thư mời mới, hoàn tiền hoặc chuyển người sang ngành B, quay lại `v1` không thể chỉ là đổi cờ “hiện hành”. Cần một quyết định xử lý tiếp có truy vết, đối soát từng nghĩa vụ và thông báo tương ứng.

### Đổi chỉ tiêu thành phần nhưng tổng không đổi

Tổng 100 giữ nguyên không bảo đảm thay đổi vô hại. Giảm 10 ở phương thức X và tăng 10 ở phương thức Y có thể ảnh hưởng người đã được xét theo X. Phải kiểm tra phần đã phân bổ và phạm vi được phép điều chuyển, không chỉ kiểm tra tổng.

## 12. Tiêu chí nghiệm thu theo hành vi nghiệp vụ

| Tình huống | Kết quả mong đợi |
|---|---|
| Đề nghị giảm từ 60 xuống 45 khi còn 48 chỗ đang phân bổ | Chưa được kích hoạt; chỉ rõ thiếu ba chỗ và nghĩa vụ liên quan |
| Ba người chỉ mới nhận đề nghị chuyển ngành | Ngành A vẫn tính đủ 48; không gọi thêm danh sách chờ |
| Ba người chuyển thành công, ngành B có chỗ hợp lệ | Ngành A còn 45; ngành B giảm ba chỗ trống; lịch sử và sự đồng ý còn đủ |
| Một người không đủ điều kiện ngành B | Không chuyển người đó; tính lại phương án thay vì bỏ điều kiện đầu vào |
| Thư mời hết hạn nhưng xác nhận hợp lệ đã đến trước hạn | Không giải phóng chỗ chỉ vì tác vụ kiểm tra chạy sau |
| Một chỗ trống, hai cán bộ mời đồng thời | Chỉ một quyền giữ chỗ được tạo, đúng thứ tự danh sách chờ |
| Yêu cầu mời được gửi lại do lỗi kết nối | Trả kết quả đã có hoặc xử lý tiếp cùng yêu cầu, không cấp thêm chỗ |
| Bản mới có tiêu chí xét khác | Mỗi nhóm hồ sơ nhận đúng quy tắc chuyển tiếp; kết quả cũ không bị xóa |
| Thông báo chuyển ngành gửi thất bại | Hồ sơ chưa được coi là đã đồng ý; có nhiệm vụ xử lý tiếp |
| Người đã nhập học trước thay đổi | Không tự đổi chương trình khóa, lần đăng ký hoặc lần thi của người đó |
| Điều chỉnh có khoản tiền cần hoàn | Theo dõi quyết định và giao dịch hoàn riêng; không báo đã hoàn chỉ vì đã lập yêu cầu |
| Thay đổi bị hủy sau khi đã phát hành thư mời | Có xử lý bù theo nghĩa vụ thực tế, không chỉ phục hồi con số cũ |

Các kiểm tra nên chạy cả ở phạm vi một đơn vị chỉ tiêu và toàn kế hoạch. Một ngành có thể cân bằng nhưng tổng số chỗ cấp cho các phương thức hoặc cơ sở vẫn sai do đếm trùng.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ đếm 28 người đã nhập học rồi báo còn 17 chỗ ở mức 45 | Bỏ qua C và O đang giữ chỗ, có thể phát hành vượt nghĩa vụ | Sai: 45−28=17. Đúng trong tình huống: A=28+12+8=48, chênh lệch là −3 |
| Trừ ba người khỏi ngành A ngay khi gửi lời đề nghị chuyển | Nhầm thông báo với đồng ý và hoàn tất chuyển; chỗ nguồn bị cấp lại khi người cũ còn quyền | Giữ nguyên A cho đến khi có điều kiện đích, chỗ đích, đồng ý và đối soát; mới hoàn tất hai người thì A=46 |
| Gán mọi hồ sơ cho bản kế hoạch mới nhất | Mất căn cứ xét cũ và áp sai quy tắc cho hồ sơ đến trước mốc chuyển đổi | Lưu phiên bản từng lần xét, sự kiện tiếp nhận và quyết định chuyển tiếp; không ghi đè bản v1 trong lịch sử |
| Thấy tổng chỉ tiêu không đổi nên bỏ qua kiểm tra thành phần | Chỗ giữa ngành, cơ sở hoặc phương thức không mặc nhiên hoán đổi được; một nhóm có thể bị thiếu | Đối chiếu nghĩa vụ tại từng đơn vị chỉ tiêu và phạm vi được phép điều chuyển, sau đó mới kiểm tra tổng |
| Hai cán bộ cùng thấy một chỗ trống và đều phát thư mời | Kiểm tra chỗ và cấp chỗ tách rời, thứ tự chờ không được bảo vệ; phát sinh hai quyền giữ chỗ | Quy định cấp chỗ có kiểm tra lại và chỉ một kết quả thắng; lưu mã yêu cầu để gửi lại trả cùng kết quả, người chưa được cấp vẫn ở hàng chờ |
| Dùng một lớp còn mười chỗ để cam kết nhận thêm mười người chuyển ngành | Nhầm sức chứa lớp với năng lực chương trình, bỏ qua trùng lịch, tiên quyết và học lại | Kiểm tra toàn lộ trình theo chương trình khóa, chỗ sau khi trừ nhu cầu khác và các quyết định công nhận tín chỉ thực sự đã có |
| Khôi phục v1 rồi xem như đã hoàn tác toàn bộ điều chỉnh | Thư mời, chuyển ngành hoặc tiền đã xử lý vẫn tạo nghĩa vụ; thay cờ hiện hành không đảo được sự kiện | Lập quyết định xử lý tiếp, đối soát từng quyền giữ chỗ và giao dịch bù, rồi công bố bản phù hợp với kết quả thực tế |

## Bài thực hành

Các bài dưới đây là **những nhánh độc lập**, không cộng dồn kết quả giữa các bài hoặc với mục 7. Quy tắc Minh Sơn chỉ áp dụng trong phạm vi giả định đã nêu.

### Bài 1. Đối soát sau hai lượt chuyển

Dùng đúng các chính sách giả định của Minh Sơn trong bài. Đây là nhánh độc lập với phương án đã chuyển ba người ở mục 7.3. Tại mốc chốt ban đầu, số liệu là:

- Chỉ tiêu hiện hành 60, đề nghị giảm còn 45.
- 28 người đã nhập học.
- 12 người đã xác nhận nhưng chưa nhập học.
- 8 người có thư mời còn hiệu lực, chưa xác nhận.
- 10 người trong danh sách chờ, chưa giữ chỗ.
- Ngành B có năm chỗ trống.

Sau mốc chốt, hai trong tám người có thư mời của ngành A được xác minh đủ điều kiện và đồng ý chuyển sang ngành B; việc chuyển của hai người này đã hoàn tất. Không có thư mời nào khác hết hạn hoặc được rút hợp lệ. Không có quyết định nào cho phép hủy quyền giữ chỗ còn lại.

Hãy thực hiện:

1. Tính số chỗ đang phân bổ của ngành A sau hai lượt chuyển đã hoàn tất.
2. Kết luận đề nghị giảm còn 45 đã đủ điều kiện kích hoạt chưa.
3. Viết hai phương án tiếp tục xử lý mà không tự hủy một thư mời còn hiệu lực.
4. Nêu dữ liệu cần kiểm tra trước khi mời người đầu danh sách chờ.
5. Chỉ ra ít nhất ba dữ kiện phải nói rõ khi đề nghị một thí sinh chuyển sang ngành B.
6. Nêu lý do không được lấy một lớp học phần còn mười chỗ làm bằng chứng duy nhất rằng ngành B có thể nhận thêm mười người.

### Bài 2. Một chỗ cuối và hai yêu cầu đồng thời

Ở một nhánh độc lập sau khi v2 đã có hiệu lực hợp lệ, Q=45, A=44; việc giảm A đã được đối soát, không có xác nhận trước hạn hay gia hạn đang treo. Danh sách chờ có W01 đạt 86 điểm và W02 đạt 84 điểm, cả hai còn đủ điều kiện; không có khiếu nại làm đổi thứ tự. Hai cán bộ cùng gửi yêu cầu cấp chỗ cho W01 và W02. Yêu cầu cho W01 đã hoàn tất nhưng cán bộ không nhận được phản hồi do lỗi kết nối và gửi lại cùng mã yêu cầu.

Đầu ra: viết bảng kết quả cho ba thao tác, số chỗ sau cùng và ít nhất ba chứng cứ cần lưu để phát hiện cấp trùng hoặc sai thứ tự. Phân biệt không nhận được phản hồi với chưa cấp chỗ.

### Bài 3. Xác nhận đến trước hạn nhưng xử lý sau hạn

Nhánh độc lập: v1 có Q=60, N=28, C=12, O=5, trong đó có thư mời O88 hết hạn lúc 10:00 ngày 16/07/2027, giờ Việt Nam. Kế hoạch v2 đề nghị Q=45, có mốc áp dụng dự kiến 10:00 cùng ngày và đã được phê duyệt kèm kiểm tra điều kiện kích hoạt. Quy tắc chuyển tiếp giả định của quyết định này bảo toàn xác nhận hợp lệ được cổng tiếp nhận **trước 10:00**. Cổng ghi nhận xác nhận hợp lệ của O88 lúc 09:59; nhân viên xử lý lúc 10:03. Không có sự kiện giữ hoặc giải phóng chỗ nào khác.

Đầu ra: lập bảng dòng thời gian, tính N/C/O trước và sau xử lý, xác định có được tạo chỗ trống do O88 hết hạn không và cần gắn phiên bản nào vào sự kiện xác nhận/lần xét cũ. Chỉ kết luận điều kiện về số chỗ, không suy ra các điều kiện công bố hoặc nguồn lực chưa có dữ liệu.

### Bài 4. Thẩm định tăng tuyển gắn với chương trình khóa

Nhánh độc lập của Minh Sơn: kế hoạch một ngành có Q=40, A=37, đề nghị tăng Q lên 45. Chương trình `MS-C-K2027-v1` yêu cầu cả H101 và H102 ở kỳ đầu; H101 là tiên quyết của H201 ở kỳ sau. Lớp H101 duy nhất có 40 chỗ, hai chỗ dành cho người học lại đã được xác nhận; lớp H102 duy nhất có 45 chỗ và không có nhu cầu khác. Lịch bắt buộc H101 là thứ Hai 08:00–10:00, H102 là thứ Hai 09:00–11:00; chưa có lớp thay thế. Ba người dự kiến chuyển vào đã gửi yêu cầu công nhận H101 nhưng chưa có quyết định. Chưa có lần đăng ký hay lần thi nào được tạo cho người mới.

Đầu ra: lập phiếu thẩm định gồm phép tính chỗ có thể dành cho người mới, điểm nghẽn lịch/tiên quyết, quyết định đối với đề xuất hiện tại, ít nhất ba điều kiện phải kiểm chứng lại và thông tin không được cam kết trước với thí sinh. Không giả định tất cả 37 người đang giữ chỗ đã được công nhận tín chỉ.

## Đáp án gợi ý

<details>
<summary>Đáp án bài thực hành 1–4</summary>

### Bài 1

1. Ngành A còn `28 + 12 + (8 - 2) = 46` chỗ đang phân bổ. Ngành B còn ba trong năm chỗ trống ban đầu.
2. Chưa đủ điều kiện giảm xuống 45; vẫn thiếu một chỗ so với nghĩa vụ hiện hữu.
3. Có thể tìm thêm một chuyển lựa chọn tự nguyện đáp ứng toàn bộ điều kiện; hoặc bảo đảm nguồn lực thực hiện ít nhất 46 chỗ bằng phương án được duyệt. Chờ một thư mời hết hạn hợp lệ cũng là khả năng để xem xét nếu lịch và điều kiện cho phép, nhưng chưa được tính như một sự kiện đã xảy ra.
4. Cần kiểm tra bản kế hoạch có hiệu lực, số chỗ có thể phân bổ, trạng thái thư mời/xác nhận gần hạn, thứ tự chờ, tính đủ điều kiện, khiếu nại hoặc kết quả xét lại có liên quan và các thao tác cấp chỗ đang diễn ra.
5. Cần nói rõ ngành, cơ sở, hình thức, khóa và chương trình đích; điều kiện đủ để chuyển; tác động về học phí/khoản đã nộp; lộ trình hoặc công nhận tín chỉ nếu liên quan; hạn phản hồi và hệ quả đối với chỗ ngành A. Không cam kết công nhận tín chỉ nếu chưa có quyết định theo chính sách.
6. Chỗ lớp học phần thuộc một học phần, kỳ và lịch cụ thể. Khả năng tiếp nhận của chương trình còn phụ thuộc chuỗi tiên quyết, các học phần khác, trùng lịch, người học lại, nguồn lực thực hành và điều kiện học vụ của khóa.

### Bài 2

| Thao tác | Kết quả đúng | A sau xử lý |
|---|---|---:|
| Cấp cho W01 | Được cấp một chỗ, vì đứng trước W02 và còn đủ điều kiện | 45 |
| Cấp cho W02 | Không được cấp chỗ cuối, dù yêu cầu có thể đến sớm hơn; W02 tiếp tục chờ | 45 |
| Gửi lại cùng mã yêu cầu của W01 | Trả kết quả đã cấp cho W01, không sinh thư mời giữ chỗ thứ hai | 45 |

Thứ tự xử lý kỹ thuật không được thay thứ tự ưu tiên nghiệp vụ. Nếu yêu cầu W02 được kiểm tra trước, phải nhận ra W01 còn đứng trước và không cấp sai; sau đó xử lý người đầu hàng theo quy trình. Cần lưu mốc xác định chỗ trống, bản danh sách chờ và điều kiện từng người, mã yêu cầu/kết quả cấp chỗ, định danh thư mời và lịch sử gửi phản hồi. Lỗi phản hồi chỉ là chưa biết kết quả ở phía cán bộ, không chứng minh quyền giữ chỗ chưa tồn tại.

### Bài 3

| Mốc sự kiện / xử lý | Cách ghi nhận và kiểm chứng |
|---|---|
| Trước 09:59 | N=28, C=12, O=5, A=45; O88 giữ một chỗ theo thư mời gắn v1 |
| 09:59 tiếp nhận hợp lệ | Lưu sự kiện xác nhận trước hạn, liên kết thư mời v1 và quy tắc chuyển tiếp của quyết định v2 |
| 10:00 kiểm tra điều kiện số chỗ | Không giải phóng chỗ O88; sự kiện hợp lệ đã đến trước hạn, A vẫn bằng 45 |
| 10:03 xử lý | N=28, C=13, O=4, A=45; thay nhóm O→C, không phát sinh thêm người giữ chỗ |

Đủ điều kiện về số chỗ để xem xét mức 45, nhưng chưa đủ dữ kiện kết luận mọi điều kiện kích hoạt đều đạt. Lần xét cũ vẫn gắn quy tắc v1; sự kiện xác nhận giữ thời điểm nghiệp vụ 09:59 và thời điểm ghi nhận xử lý 10:03, kèm căn cứ chuyển tiếp. Nếu tác vụ đã ghi hết hạn nhầm, phải đối soát và sửa bằng lịch sử xử lý có căn cứ, không xóa xác nhận hay gọi thêm người chờ.

### Bài 4

H101 chỉ dành được `40−2=38` chỗ cho người mới, H102 có 45. Nếu mọi người mới đều cần học hai học phần thì giới hạn sơ bộ do sức chứa là 38, thiếu 7 so với mục tiêu 45. So với 37 chỗ đã phân bổ, chỉ còn một chỗ dự phòng xét riêng sức chứa H101; **đây chưa phải một chỗ có thể tuyển thêm**, vì hai lớp bắt buộc đang trùng lịch và chưa chứng minh được lộ trình học khả thi. Hai người học lại không phải hai chỗ tuyển sinh mới.

Chưa chấp nhận phương án tăng trong cấu hình hiện tại; thậm chí phải xử lý khả năng học của nhóm hiện hữu. Cần kiểm chứng lại: (1) lớp/lịch thay thế không trùng; (2) số chỗ thực có sau nhu cầu học lại và các nhóm dùng chung; (3) H101 được hoàn thành kịp để học H201; (4) quyết định công nhận cụ thể theo chính sách của cơ sở và chương trình khóa; (5) phạm vi, nguồn lực và thẩm quyền tăng chỉ tiêu. Ba yêu cầu công nhận đang chờ không phải ba miễn học đã có hiệu lực, nên không tự trừ chúng khỏi nhu cầu. Không cam kết chắc chắn tăng đủ năm chỉ tiêu, miễn H101, tốt nghiệp đúng tiến độ hoặc tạo sẵn đăng ký/lần thi khi chưa có căn cứ.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao hồ sơ dự tuyển, người dự tuyển duy nhất và chỗ đang phân bổ có thể cho ba tổng khác nhau?
2. Quyết định điều chỉnh đã được phê duyệt có đồng nghĩa kế hoạch mới đã được áp dụng cho mọi hồ sơ không?
3. Vì sao giảm chỉ tiêu nhưng giữ nguyên tổng toàn cơ sở vẫn có thể gây thiếu chỗ ở một nhóm?
4. Sự khác nhau giữa đã gửi thông báo chuyển ngành và đã hoàn tất chuyển ngành là gì?
5. Điều gì xảy ra với lịch sử xét tuyển khi quyết định chuyển tiếp cho phép xét lại theo bản mới?
6. Danh sách chờ tuyển sinh và danh sách chờ lớp học phần khác nhau về đối tượng và điều kiện kiểm tra như thế nào?

<details>
<summary>Đáp án câu hỏi tự kiểm tra 1–6</summary>

1. Một người có thể nộp nhiều hồ sơ/nguyện vọng; một hồ sơ chưa chắc tạo quyền giữ chỗ. Do đó cần định danh và quy tắc đếm riêng cho khối lượng hồ sơ, số người và nghĩa vụ đã phân bổ, tránh cộng trùng các trạng thái.
2. Không. Phê duyệt, công bố và hiệu lực là các mốc riêng; kế hoạch có thể kèm điều kiện thực thi chưa đạt. Còn phải xác định nhóm và sự kiện thuộc phạm vi chuyển tiếp, thay vì gán mọi hồ sơ cho bản mới nhất.
3. Chỉ tiêu thành phần có phạm vi và nghĩa vụ riêng. Chỗ trống ở ngành/cơ sở/phương thức khác không mặc nhiên bù được chỗ đã cam kết tại nơi bị giảm; cần kiểm tra thẩm quyền điều chuyển và từng đơn vị trước tổng chung.
4. Thông báo mới chứng minh cơ sở đã cố gắng truyền đạt đề nghị. Hoàn tất chuyển cần điều kiện đích, sự đồng ý theo chính sách, chỗ đích hợp lệ và đối soát chỗ/tiền; vì vậy gửi thành công cũng chưa đủ để trừ chỗ nguồn.
5. Giữ lần xét cũ cùng quy tắc và chứng cứ của nó, thêm lần xét mới có lý do và căn cứ chuyển tiếp. Làm như vậy giải thích được quyết định trước/sau; không ghi đè lịch sử chỉ vì hiện nay v2 có hiệu lực.
6. Chờ tuyển sinh liên quan cơ hội được nhận vào đúng phạm vi tuyển và quyền giữ chỗ; chờ lớp liên quan một lần tổ chức học phần trong kỳ, điều kiện tiên quyết, lịch và sức chứa lớp. Được gọi khỏi hàng chờ tuyển sinh không tự tạo lần đăng ký học phần hay lần thi và không cho quyền ưu tiên hàng chờ lớp.

</details>

## Checklist nghiệm thu

- [ ] Xác định đầy đủ cơ sở, ngành, hình thức, khóa, đợt và đơn vị chỉ tiêu chịu thay đổi.
- [ ] Ghi đúng bản nguồn, bản đích, căn cứ và người có thẩm quyền; tách phê duyệt, công bố và hiệu lực.
- [ ] Đối soát N/C/O/W bằng định danh và trạng thái loại trừ lẫn nhau tại cùng một mốc; thể hiện cả phần vượt nếu có.
- [ ] Ma trận chuyển tiếp bao phủ hồ sơ nháp, đã nộp, đã xét, giữ thư mời, xác nhận/nhập học và khiếu nại.
- [ ] Không tính đề nghị chuyển hoặc thư mời dự kiến hết hạn như một chỗ đã được giải phóng.
- [ ] Mỗi chuyển hoàn tất có điều kiện đích, đồng ý, chỗ đích, đối soát nguồn/đích và tiền tương ứng.
- [ ] Chương trình đúng khóa đã được kiểm tra chỗ lớp, tiên quyết, trùng lịch, nhu cầu học lại và quyết định công nhận tín chỉ.
- [ ] Kiểm tra lại nghĩa vụ mới nhất trước kích hoạt; mức chỉ tiêu không thấp hơn A trong phạm vi chính sách tình huống.
- [ ] Thử ca hai cán bộ tranh chỗ cuối và gửi lại cùng yêu cầu; chỉ một quyền giữ chỗ đúng thứ tự được tạo.
- [ ] Thử ca xác nhận hợp lệ trước hạn nhưng xử lý sau hạn; không giải phóng nhầm chỗ hoặc đổi căn cứ xét cũ.
- [ ] Tách trạng thái gửi thông báo, phản hồi đồng ý và hoàn/chuyển tiền; có chủ xử lý các ngoại lệ còn mở.
- [ ] Đối soát từng đơn vị và toàn kế hoạch sau kích hoạt; thông tin công khai không kèm dữ liệu cá nhân ngoài phạm vi cho phép.

## 14. Kết luận

Một thay đổi kế hoạch tuyển sinh sau khi đã nhận hồ sơ phải đồng thời giải quyết ba việc: **khả năng tổ chức đào tạo, nghĩa vụ đã phát sinh với từng nhóm thí sinh và cách áp dụng phiên bản mới**.

Trước khi chấp nhận phương án, cần dựng lại được đường cơ sở, chứng minh chỉ tiêu sau thay đổi khả thi, chỉ rõ quy tắc chuyển tiếp và kiểm tra được từng quyết định. Không dùng số tổng để che phần thiếu chỗ, không dùng thông báo thay cho sự đồng ý và không dùng bản kế hoạch mới để xóa lịch sử của bản cũ.

## Tài liệu tham khảo

Các nguồn dưới đây để tra cứu căn cứ khi làm việc với cơ sở thực tế, không chứng minh quy tắc giả định Minh Sơn là quy định pháp luật. Phải kiểm tra tình trạng hiệu lực, văn bản sửa đổi/thay thế và quy chế của cơ sở tại thời điểm, trình độ, hình thức và đợt tuyển cần phân tích. Dẫn trang gốc chính thức để tra theo số hiệu, không suy đoán đường dẫn văn bản con.

1. **Bộ Giáo dục và Đào tạo — Thông tư 08/2022/TT-BGDĐT, Quy chế tuyển sinh đại học, tuyển sinh cao đẳng ngành Giáo dục Mầm non.** Tra cứu phạm vi tuyển sinh, trách nhiệm công bố và xử lý quy trình tuyển sinh khi đánh giá phương án thay đổi. Nguồn chính thức: [Cơ sở dữ liệu quốc gia về văn bản pháp luật](https://vbpl.vn/).
2. **Bộ Giáo dục và Đào tạo — Thông tư 03/2022/TT-BGDĐT về xác định chỉ tiêu tuyển sinh đại học, thạc sĩ, tiến sĩ và chỉ tiêu tuyển sinh cao đẳng ngành Giáo dục Mầm non.** Tra cứu căn cứ, phạm vi và điều kiện nguồn lực khi xác định chỉ tiêu; cần đối chiếu cả các sửa đổi đang áp dụng, không mặc định giảm/tăng chỉ tiêu là quyền của phòng tuyển sinh. Nguồn chính thức: [Bộ Giáo dục và Đào tạo](https://moet.gov.vn/).
3. **Bộ Giáo dục và Đào tạo — Thông tư 09/2024/TT-BGDĐT, Quy định về công khai trong hoạt động của các cơ sở giáo dục thuộc hệ thống giáo dục quốc dân.** Tra cứu yêu cầu công khai liên quan để đối chiếu kế hoạch, bản điều chỉnh và thông tin cung cấp cho người dự tuyển. Nguồn chính thức: [Cơ sở dữ liệu quốc gia về văn bản pháp luật](https://vbpl.vn/).
4. **Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học.** Tra cứu nền tảng đào tạo, công nhận kết quả và quy chế cấp cơ sở khi kiểm tra tác động của chuyển ngành/tăng tuyển đến chương trình khóa; không dùng thay quy chế tuyển sinh. Nguồn chính thức: [Bộ Giáo dục và Đào tạo](https://moet.gov.vn/).
