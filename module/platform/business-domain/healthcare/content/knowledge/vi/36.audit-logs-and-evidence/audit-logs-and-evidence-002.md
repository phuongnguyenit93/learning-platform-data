# Ghi nhận ai, lúc nào, vai trò nào và lý do tác động dữ liệu

> **Trọng tâm:** Với mỗi tác động lên dữ liệu vận hành y tế, người đối chứng phải xác định được chủ thể thực hiện, vai trò có hiệu lực lúc đó, thời điểm nghiệp vụ, lý do, đối tượng và kết quả. Một câu “đã cập nhật” không đủ để giải thích trách nhiệm; một lý do được nhập cũng không tự tạo ra quyền thực hiện.

## Mục tiêu học tập

- Phân biệt chủ thể thực hiện với vai trò được phép thực hiện tại thời điểm tác động.
- Tách thời điểm xảy ra, thời điểm được ghi nhận và thời điểm quyết định bắt đầu có hiệu lực.
- Mô tả lý do có thể kiểm chứng mà không chép dữ liệu nhạy cảm vào phần giải trình.
- Theo dõi riêng đề nghị, phê duyệt, thực hiện và xác nhận hoàn tất.
- Lập chuỗi đối chứng cho bốn tình huống: đặt trùng lịch, gộp hồ sơ trùng, hủy dịch vụ đã thu tiền và điều chỉnh phiên bản kết quả.
- Xác định điểm còn thiếu bằng chứng, thay vì suy đoán người có lỗi từ trạng thái cuối cùng.

## 1. Bối cảnh và phạm vi

Bài này tập trung vào yêu cầu nghiệp vụ đối với dấu vết trách nhiệm trong cơ sở y tế. Người học đã có kiến thức BA nền tảng nên không học lại kỹ thuật phỏng vấn hay cách viết yêu cầu chung. Câu hỏi chính là: khi lịch hẹn, hồ sơ người bệnh, lượt khám, chỉ định, kết quả hoặc phần viện phí thay đổi, cần giữ những đối chứng nào để người có thẩm quyền giải thích được chuyện đã xảy ra?

**Quy ước an toàn của toàn bài:** Tất cả mã chủ thể, vai trò, hồ sơ, quyết định và bên chịu phí đều là mã giả lập trong lớp học, không ánh xạ đến dữ liệu thật. Thời gian chỉ dùng các nhịp tương đối `τ0`, `τ1`, …; chúng không phải giờ hoặc ngày thực. Mỗi phiên bản được gọi là **niêm phong** khi nội dung đối chứng của phiên bản đó được giữ nguyên theo quy ước học tập; điều chỉnh phải có phiên bản hoặc bản bổ sung mới. Đây là yêu cầu trách nhiệm nghiệp vụ, không phải mô tả cách triển khai kỹ thuật hay bảo đảm mật mã.

Bài không trình bày dữ liệu người dùng thật, định dạng nhật ký kỹ thuật, đường truy cập, cấu hình, nội dung thanh toán thật hoặc nội dung lâm sàng. Không có hướng dẫn chẩn đoán hoặc điều trị. Các quy tắc phân quyền, phê duyệt và đối chiếu dưới đây là giả định của tình huống, không phải kết luận pháp lý hay quy định áp dụng cho mọi cơ sở y tế.

## 2. Từ “đã sửa” đến một lời giải thích có đối chứng

Giả sử người đối chứng chỉ thấy thông báo: “D-28 đã được điều chỉnh”. Thông báo này chưa trả lời được:

- Ai đã đề nghị, ai quyết định và ai thực hiện điều chỉnh?
- Người thực hiện đang mang vai trò nào, với phạm vi nào?
- Điều chỉnh xảy ra trước hay sau quyết định phê duyệt?
- D-28 là hồ sơ người bệnh, lịch hẹn hay chỉ định dịch vụ?
- Phiên bản nào bị thay thế và phiên bản nào có hiệu lực?
- Tác động đã hoàn tất, bị từ chối hay mới đang chờ?
- Các bên chịu phí hoặc các bên đã nhận phiên bản cũ có bị ảnh hưởng không?

Có thể xem dấu vết trách nhiệm như **một chuỗi khẳng định có giới hạn**. Mỗi khẳng định nói rõ điều đã quan sát hoặc đã được quyết định, kèm đối chứng tương ứng. Nó không phải lời kể tùy ý và cũng không tự chứng minh toàn bộ hành vi của một con người ngoài phạm vi được ghi nhận.

Ví dụ, “chủ thể K-17 đề nghị thay đổi D-28 tại τ2” chỉ chứng minh được việc đề nghị nếu đối chứng phù hợp. Không thể tự suy ra “thay đổi đã được duyệt”, “đã có hiệu lực” hay “mọi bên đã nhận thông báo”. Mỗi kết luận sau cần một mốc riêng.

## 3. Giữ đúng danh tính của đối tượng nghiệp vụ

Trước khi hỏi ai tác động, phải hỏi đang tác động **cái gì**. Trong tình huống giả lập, các loại đối tượng được phân biệt như sau:

| Loại đối tượng | Mã lớp học | Ý nghĩa nghiệp vụ | Không được suy diễn thành |
|---|---|---|---|
| Hồ sơ người bệnh | D-11, D-12 | Hai hồ sơ được đưa vào quy trình xem xét trùng | Hai lượt khám chắc chắn là một |
| Lịch hẹn | D-21, D-22 | Hai yêu cầu chiếm cùng phạm vi lịch giả lập | Hai lượt khám đã xảy ra |
| Lượt khám | D-31 | Một lần tiếp nhận và theo dõi vận hành riêng | Bản sao của hồ sơ người bệnh |
| Chỉ định dịch vụ | D-41 | Một yêu cầu dịch vụ gắn với lượt D-31 | Bằng chứng đã thực hiện hoặc đã thanh toán |
| Kết quả | D-51 | Một đối tượng kết quả có các phiên bản niêm phong | Nội dung có thể ghi đè mà không giữ quan hệ phiên bản |
| Đối chiếu trách nhiệm phí | D-61 | Đối tượng theo dõi phần nghĩa vụ của các bên giả lập | Bằng chứng đã hoàn tiền cho mọi bên |

Một hồ sơ có thể liên quan nhiều lịch hẹn và nhiều lượt khám. Một lượt khám có thể có nhiều chỉ định; một chỉ định có thể có kết quả và trách nhiệm phí riêng. Khi xác nhận gộp D-12 vào D-11, không vì thế mà xóa khác biệt giữa D-21 và D-22 hoặc coi mọi chỉ định liên quan đã bị hủy.

**Yêu cầu BA:** Mỗi tác động phải xác định được đối tượng đích và phiên bản đích nếu thay đổi phụ thuộc phiên bản. Các đối tượng liên quan cần được giữ dưới dạng quan hệ nghiệp vụ, không trộn vào một dòng “đã sửa hồ sơ” chung chung.

## 4. Sáu câu hỏi cốt lõi của đối chứng

### 4.1. Ai thực hiện và ai chịu trách nhiệm cho quyết định?

Tách ít nhất các tư cách sau khi chúng thực sự xuất hiện:

1. **Chủ thể đề nghị:** nêu nhu cầu và lý do.
2. **Chủ thể phê duyệt:** xác nhận đề nghị đủ điều kiện trong phạm vi được giao.
3. **Chủ thể thực hiện:** làm thay đổi có hiệu lực trên đối tượng.
4. **Chủ thể xác nhận kết quả:** kiểm tra việc thực hiện có đáp ứng quyết định hay không.

Không gán toàn bộ chuỗi cho người đề nghị chỉ vì họ khởi tạo yêu cầu. Cũng không gán người phê duyệt thành người trực tiếp sửa dữ liệu nếu bước thực hiện thuộc chủ thể khác.

Trong lớp học, mỗi chủ thể chỉ có mã mờ như K-17. Bài không sử dụng tên, thông tin liên hệ hay dấu hiệu nhận diện cá nhân. Nếu một bước do tác vụ tự động đảm nhiệm, tình huống vẫn phải phân biệt mã chủ thể tự động với chủ thể phê duyệt quy tắc nghiệp vụ; không đặt tên một người vào ô thực hiện nếu người đó không thực hiện bước ấy.

### 4.2. Vai trò nào đang có hiệu lực?

Vai trò trả lời “thực hiện với tư cách nào”, khác với mã chủ thể trả lời “chủ thể nào”. Một chủ thể có thể đảm nhiệm nhiều vai trò, nhưng điều đó không làm mọi vai trò cùng có hiệu lực cho mọi tác động.

Bảng phân công giả lập dùng xuyên suốt ví dụ:

| Chủ thể | Vai trò tại nhịp được xét | Phạm vi cho phép trong tình huống |
|---|---|---|
| K-17 | R-42 | Đề nghị xử lý lịch và xem xét hồ sơ trùng; không tự phê duyệt gộp |
| K-23 | R-55 | Phê duyệt và xác nhận việc gộp theo gói đối chứng được giao |
| K-31 | R-68 | Thực hiện đối chiếu phí sau khi có quyết định hủy hợp lệ; không tự tạo quyết định hủy |
| K-49 | R-74 | Quản lý thủ tục phát hành phiên bản kết quả theo quyết định đã được phê duyệt; không quyết định nội dung lâm sàng |
| K-57 | R-86 | Xem phần đối chứng tối thiểu phục vụ kiểm tra độc lập; không thay đổi đối tượng nguồn |

Các phạm vi này chỉ có hiệu lực khi tình huống nêu đủ căn cứ phân công tại nhịp tác động. Nếu vai trò của K-17 thay đổi sau τ8, không lấy vai trò mới để giải thích ngược việc K-17 đã làm ở τ2. Cũng không dùng vai trò tại τ2 để mặc nhiên cho phép thao tác ở τ9.

**Hai thứ phải giữ riêng:** vai trò được chủ thể sử dụng trong sự kiện và căn cứ cho phép vai trò đó tác động đúng đối tượng, đúng mục đích, đúng giai đoạn. Chỉ ghi “R-55” mà không có phạm vi và căn cứ sẽ để lại khoảng trống trách nhiệm.

### 4.3. Lúc nào xảy ra, lúc nào được ghi nhận, lúc nào có hiệu lực?

Ba mốc có thể khác nhau:

- **Nhịp xảy ra:** hành động nghiệp vụ thực sự được thực hiện theo đối chứng hiện có.
- **Nhịp ghi nhận:** dấu vết được đưa vào tập đối chứng.
- **Nhịp có hiệu lực:** từ nhịp này, trạng thái hoặc phiên bản được sử dụng cho bước nghiệp vụ tiếp theo.

Ví dụ: đề nghị xuất hiện tại τ2, phê duyệt tại τ4, thay đổi có hiệu lực tại τ5 và phần xác nhận được ghi nhận tại τ6. Không được ghi lại rằng thay đổi đã có hiệu lực từ τ2 chỉ để chuỗi trông liền mạch.

Nếu hai hành động có cùng nhịp hoặc không đủ căn cứ xác định thứ tự, kết luận là **chưa xác định được thứ tự**, không tự đặt hành động có lợi cho một bên lên trước. Cần bổ sung đối chứng về quan hệ “quyết định này là điều kiện của bước kia”. Với dữ kiện được ghi nhận muộn, giữ cả nhịp được khai báo và nhịp tiếp nhận, kèm trạng thái đã xác minh hay chưa xác minh.

Nhịp tương đối trong lớp học chỉ cho phép lập luận về thứ tự được cung cấp. Không dùng khoảng cách giữa hai nhịp để suy ra thời lượng thật hoặc mức độ khẩn cấp.

### 4.4. Vì sao tác động dữ liệu?

Lý do cần giải thích mục đích nghiệp vụ và liên hệ được với một yêu cầu hoặc quyết định, thay vì chỉ có câu “theo yêu cầu”. Một lý do có ích thường trả lời:

- Vấn đề nghiệp vụ nào cần xử lý?
- Đối tượng và phạm vi nào được phép thay đổi?
- Căn cứ hoặc quyết định giả lập nào cho phép bước này?
- Ai xác nhận căn cứ đó đủ điều kiện?

Ví dụ phù hợp: “Thực hiện quyết định Q-33 để xử lý hai lịch cùng phạm vi; giữ D-21, kết thúc yêu cầu D-22 theo kết quả đã duyệt”. Không cần chép thông tin người bệnh vào lý do để câu này có thể kiểm tra.

Đối với điều chỉnh kết quả, lý do trong bài chỉ nói “thực hiện thủ tục thay thế phiên bản theo Q-71”. Nội dung chuyên môn không nằm trong tình huống. Người đối chứng không được tự tạo hoặc suy ra lý do lâm sàng.

**Lý do là đối tượng cần kiểm chứng, không phải giấy phép tự cấp.** Dòng giải trình có nội dung thuyết phục vẫn không thay thế được phạm vi phân quyền, điều kiện phê duyệt hoặc đối chứng hoàn tất.

### 4.5. Tác động lên đối tượng và phiên bản nào?

Khi có thay đổi dữ liệu đã được sử dụng, cần giữ được quan hệ giữa phiên bản trước và phiên bản sau. Ví dụ:

- D-51 có phiên bản niêm phong S-08 đã được phát hành.
- Quyết định Q-71 cho phép thủ tục thay thế bằng phiên bản niêm phong S-09.
- S-08 được giữ nguyên với tư cách phiên bản lịch sử đã bị thay thế.
- S-09 trở thành phiên bản hiện hành từ nhịp hiệu lực được xác nhận.

Không thể kết luận đầy đủ chỉ từ việc “D-51 hiện là S-09”. Người đối chứng còn cần biết S-09 thay thế phiên bản nào, theo quyết định nào và ai đã quản lý việc phát hành. Nếu chưa có bằng chứng các bên liên quan nhận biết việc thay thế, trạng thái thông báo vẫn phải để mở.

“Giữ phiên bản” ở đây là yêu cầu bảo toàn ý nghĩa đối chứng. Bài không mô tả cơ chế lưu trữ hoặc phương thức truy cập các phiên bản.

### 4.6. Kết quả thực tế là gì?

Phân biệt các kết quả nghiệp vụ:

| Kết quả | Có thể khẳng định | Chưa được khẳng định |
|---|---|---|
| Đã tiếp nhận đề nghị | Có yêu cầu cần xử lý | Đã được phê duyệt |
| Đã phê duyệt | Đã có quyết định trong phạm vi xác nhận | Thay đổi đã có hiệu lực |
| Đã thực hiện | Tác động cụ thể đã xảy ra theo đối chứng | Tất cả hệ quả liên quan đã hoàn tất |
| Bị từ chối | Đề nghị không được chấp nhận theo quyết định được nêu | Chắc chắn có hành vi sai phạm |
| Đang chờ xác nhận | Chưa đủ căn cứ đóng bước nghiệp vụ | Có thể coi như hoàn tất để tiện báo cáo |
| Hoàn tất có đối chiếu | Các điều kiện kết thúc đã được kiểm tra đủ | Không cần giữ lịch sử nữa |

Một tác động bị từ chối vẫn có ý nghĩa trách nhiệm: có chủ thể, vai trò được khai báo, đối tượng, mục đích và quyết định từ chối. Tuy nhiên, không được mô tả trạng thái dữ liệu như thể thao tác đã thành công.

## 5. Tổ chức chuỗi đối chứng theo quyết định, không theo lời kể

Một gói đối chứng học tập có thể được tổ chức thành bốn phần nội dung:

1. **Nhu cầu:** vấn đề gì được nêu, ai nêu, ở nhịp nào, liên quan đối tượng nào.
2. **Quyết định:** ai được quyền quyết định, căn cứ nào, phạm vi chấp thuận hoặc từ chối nào.
3. **Thực hiện:** ai thực hiện, vai trò nào, đối tượng và phiên bản nào có hiệu lực, kết quả ra sao.
4. **Đối chiếu:** hệ quả nào đã được kiểm tra, phần nào còn mở, ai chịu trách nhiệm theo dõi.

Đây là khung nội dung cho phân tích nghiệp vụ, không phải mẫu nhật ký hoặc đặc tả trao đổi dữ liệu. Mỗi phần chỉ cần thông tin tối thiểu đủ đối chứng; tài liệu không khuyến khích thu gom mọi dữ liệu có thể thu gom.

```mermaid
flowchart TD
    A[Đề nghị trên đối tượng giả lập] --> B{Đủ căn cứ và thẩm quyền?}
    B -->|Chưa đủ| C[Giữ trạng thái chờ hoặc ghi quyết định từ chối]
    B -->|Đủ| D[Quyết định với phạm vi xác định]
    D --> E[Thực hiện trên đúng phiên bản]
    E --> F{Có đối chứng kết quả?}
    F -->|Chưa| G[Giữ bước xác nhận còn mở]
    F -->|Có| H[Đối chiếu hệ quả và trách nhiệm liên quan]
    H --> I[Niêm phong gói đối chứng đã xác nhận]
```

Nếu phát hiện phần giải trình đã niêm phong có sai sót, tạo bản bổ sung liên hệ với phần cũ và nêu rõ điều được đính chính. Không làm cho bản ghi cũ biến mất hoặc biến nó thành lời khai mà nó chưa từng chứa. Người xem chỉ có quyền xem mức đối chứng phù hợp với nhiệm vụ, kể cả khi họ có quyền xem một phần dữ liệu vận hành nguồn.

## 6. Sản phẩm mẫu: bốn việc xảy ra trên các đối tượng khác nhau

### 6.1. Dữ kiện và ranh giới giả lập

Tại τ0, lớp học được cung cấp các phiên bản niêm phong sau:

- D-11/S-01 và D-12/S-02 là hai hồ sơ đang chờ xem xét có trùng hay không. Chưa được kết luận chúng là một.
- D-21/S-03 là lịch đã được xác nhận. D-22/S-04 là yêu cầu lịch mới có cùng phạm vi lịch theo dữ kiện đề bài.
- D-31/S-05 là một lượt khám độc lập về danh tính nghiệp vụ, đang liên hệ D-12.
- D-41/S-06 là chỉ định dịch vụ gắn với D-31; trạng thái giả lập cho biết đã thu phí, chưa có xác nhận thực hiện dịch vụ.
- D-51/S-08 là một phiên bản kết quả của một chỉ định khác mang mã D-42. D-42 và D-41 không phải cùng chỉ định. Bài không cung cấp nội dung kết quả.
- D-61/S-10 ghi nhận trách nhiệm phí trước khi điều chỉnh của D-41. Bên B-07 là bên tự chi trả giả lập, B-18 là bên bảo đảm quyền lợi giả lập; đây không phải tổ chức hay người thật. Không có số tiền hoặc giao dịch thật.

Bốn nhánh dưới đây không được cộng thành một quyết định chung. Gộp hồ sơ, xử lý lịch, hủy dịch vụ và thay thế phiên bản kết quả có điều kiện đóng riêng. Một nhánh hoàn tất không có nghĩa ba nhánh còn lại hoàn tất.

### 6.2. Nhánh A: phát hiện đặt trùng lịch

Tại τ1, K-17/R-42 nêu đề nghị đối với D-22 vì cùng phạm vi với D-21. Đối chứng cần phân biệt:

- D-21 là lịch đã xác nhận.
- D-22 mới là yêu cầu đang cần giải quyết.
- Chưa có lượt khám thứ hai chỉ vì tồn tại yêu cầu D-22.

Tại τ2, quyết định Q-33 xác nhận giữ D-21 và không xác nhận D-22. Theo giả định lớp học, R-42 được xử lý yêu cầu lịch trong phạm vi này khi điều kiện xung đột đã được xác nhận. Tại τ3, D-22 có phiên bản niêm phong S-11 thể hiện yêu cầu đã kết thúc do quyết định đó.

Khi đối chứng, phải nối được đề nghị, căn cứ phạm vi vai trò, Q-33 và D-22/S-11. Nếu chỉ thấy S-11, chưa đủ giải thích ai quyết định và vì sao. Không dùng cách kết thúc D-22 để âm thầm thay đổi D-21 hoặc hủy D-31.

**Điều kiện đóng nhánh:** có đối chứng kết thúc yêu cầu D-22, có xác nhận D-21 không bị thay đổi ngoài phạm vi quyết định và trạng thái phản hồi cho bên được phép nhận thông tin được ghi rõ. Nếu chưa xác nhận phản hồi, giữ riêng phần đó còn mở.

### 6.3. Nhánh B: gộp hồ sơ trùng với phê duyệt con người

Tại τ2, K-17/R-42 mở đề nghị Q-44 để xem xét D-11 và D-12. Đây chỉ là đề nghị, chưa làm thay đổi hồ sơ nào.

Tại τ4, K-23/R-55 xác nhận gói đối chứng giả lập đủ điều kiện và phê duyệt D-11 là hồ sơ được giữ làm đầu mối. Quyết định nêu rõ giữ quan hệ lịch sử của D-12, không xóa lịch sử của D-31, D-41 hay các nghĩa vụ phí liên quan.

Tại τ5, K-23/R-55 thực hiện bước gộp theo phạm vi được phê duyệt trong giả định lớp học, tạo D-11/S-12 và D-12/S-13; D-12 được thể hiện là hồ sơ đã gộp vào D-11, không phải hồ sơ biến mất. Vai trò R-55 ở đây được giả định có cả thẩm quyền phê duyệt lẫn thực hiện; tổ chức áp dụng phân tách hai nhiệm vụ phải có chủ thể thực hiện riêng. Người đề nghị K-17 không tự duyệt đề nghị của mình.

D-31 vẫn là cùng một lượt khám. Quan hệ hiện hành dẫn đến đầu mối D-11 được xác nhận bằng đối chứng sau gộp, trong khi liên hệ lịch sử với D-12 vẫn giải thích được. D-41 vẫn là cùng chỉ định gắn với D-31; không tạo ra một chỉ định thứ hai để làm lịch sử trông đơn giản hơn.

**Điều kiện đóng nhánh:** chỉ rõ hai hồ sơ nguồn, hồ sơ đầu mối, người phê duyệt, nhịp phê duyệt trước nhịp hiệu lực, phiên bản niêm phong trước/sau và kết quả đối chiếu quan hệ. Nếu thiếu xác nhận quan hệ phí, phần này phải được đánh dấu đang chờ; không tự kết luận “không có ảnh hưởng viện phí”.

### 6.4. Nhánh C: hủy dịch vụ đã thu phí

Tại τ3, xuất hiện đề nghị Q-58 đối với D-41. Tình huống cung cấp hai điều kiện: chưa có xác nhận dịch vụ đã thực hiện và đã có khoản thu giả lập liên quan. Quyết định hủy hợp lệ chỉ được xác nhận ở τ6, bằng bản quyết định niêm phong Q-58/S-14; đề bài coi căn cứ thẩm quyền phê duyệt của quyết định này đã được xác minh.

Tại τ7, D-41/S-15 phản ánh chỉ định đã hủy theo Q-58/S-14. K-31/R-68 bắt đầu đối chiếu D-61; người này không thể lấy quyền đối chiếu phí để tự tạo ra một quyết định hủy trước τ6.

Trách nhiệm phí cần được giải thích riêng:

| Bên giả lập | Việc phải đối chiếu sau quyết định hủy | Không được suy ra |
|---|---|---|
| B-07 | Phần đã thu của B-07, phần được xác nhận phải hoàn và trạng thái hoàn tương ứng | Hủy chỉ định đồng nghĩa đã hoàn cho B-07 |
| B-18 | Phần nghĩa vụ hoặc yêu cầu quyền lợi bị điều chỉnh và trạng thái xác nhận điều chỉnh | Chưa thu từ B-18 nghĩa là không còn nghĩa vụ cần đối chiếu |
| B-29, cơ sở giả lập | Trách nhiệm thực hiện hoàn, điều chỉnh nghĩa vụ và theo dõi phần còn mở theo quyết định | Có thể chuyển phần chưa xử lý sang bên khác mà không có căn cứ |

Tại τ8, D-61/S-16 chỉ xác nhận **phần phải xử lý** của từng bên; tình huống chưa cung cấp đối chứng hoàn tất hoàn cho B-07 hoặc xác nhận điều chỉnh từ B-18. Kết luận đúng là “D-41 đã hủy; đối chiếu phí đã xác định phần việc, còn chờ hoàn tất”, không phải “đã hoàn tiền xong”.

Nhánh này không có số tiền để tính. Bài yêu cầu xác định ai chịu trách nhiệm cho phần nào và bằng chứng kết thúc nào còn thiếu, không được tự điền số hoặc coi toàn bộ nghĩa vụ thuộc một bên.

### 6.5. Nhánh D: điều chỉnh phiên bản kết quả có lưu vết

Tại τ4, xuất hiện đề nghị Q-71 liên quan D-51/S-08 của chỉ định D-42. Bài chỉ cung cấp nhu cầu điều chỉnh hành chính về phiên bản, không cung cấp hoặc yêu cầu phân tích nội dung chuyên môn.

Tại τ7, Q-71 có bản quyết định niêm phong S-17 xác nhận đủ điều kiện thực hiện thủ tục thay thế phiên bản. Theo giả định, thẩm quyền phê duyệt nội dung đã được kiểm tra ngoài phạm vi bài; R-74 chỉ được thực hiện thủ tục phát hành theo quyết định đó.

Tại τ8, K-49/R-74 phát hành D-51/S-09 thay thế D-51/S-08. Đối chứng phải cho thấy:

1. S-08 được giữ nguyên như phiên bản lịch sử đã bị thay thế.
2. S-09 là phiên bản hiện hành từ nhịp hiệu lực được xác nhận.
3. Việc thay thế gắn với Q-71/S-17 và đúng chỉ định D-42.
4. Bên nào đã được phép nhận S-08 cần được xem xét trong phạm vi thông báo điều chỉnh; không mở rộng người nhận chỉ vì có phiên bản mới.
5. “Đã phát hành S-09” và “đã xác nhận thông báo cho mọi bên thuộc phạm vi” là hai kết luận khác nhau.

Nếu đến τ9 chưa có đối chứng xác nhận một bên đã được thông báo, trạng thái thông báo còn mở. Không kéo lùi hiệu lực của S-09 về τ4 và không gán kết quả D-51 sang chỉ định đã hủy D-41.

### 6.6. Tổng hợp tại nhịp τ9

| Nhánh | Kết luận có căn cứ | Phần không được đóng bằng suy đoán |
|---|---|---|
| Lịch hẹn | Yêu cầu D-22 đã kết thúc theo Q-33; D-21 được giữ theo phạm vi quyết định | Phản hồi đã đến bên nhận nếu chưa có xác nhận |
| Gộp hồ sơ | Có phê duyệt con người và phiên bản sau gộp; danh tính D-31, D-41 được giữ riêng | Mọi quan hệ phí đã đối chiếu nếu phần này chưa được xác nhận |
| Hủy dịch vụ | D-41 đã hủy theo quyết định có căn cứ | Hoàn tất hoàn và điều chỉnh nghĩa vụ của từng bên |
| Kết quả | D-51/S-09 thay thế S-08 theo Q-71/S-17 | Mọi bên có quyền nhận đã được thông báo hoặc nội dung chuyên môn đã được bài này kiểm tra |

Giá trị của bảng là cho thấy rõ giới hạn kết luận. Một báo cáo có bốn dòng “hoàn tất” sẽ che mất các trách nhiệm đang mở.

### 6.7. Sản phẩm bàn giao: bộ tiêu chí đối chứng

Sản phẩm đầu ra của ca gồm bảng kết luận tại τ9 ở trên và bộ tiêu chí dưới đây. Đây là các quy tắc kiểm tra hồ sơ tình huống lớp học, không phải chỉ dẫn thực hiện tác động trên hệ thống hoặc ra quyết định với người bệnh thật.

| Mã tiêu chí | Cho trước | Khi đối chứng | Kết quả phải trình bày |
|---|---|---|---|
| AC-A | D-21 đã xác nhận; D-22 cùng phạm vi; Q-33 chỉ xử lý yêu cầu D-22 | Kiểm tra D-22/S-11 tại τ3 | Nêu chủ thể K-17/R-42 và căn cứ phạm vi; liên hệ Q-33; giữ D-21 và D-31 ngoài phạm vi thay đổi; chỉ xác nhận phản hồi khi có đối chứng riêng |
| AC-B | Q-44 được K-23/R-55 phê duyệt tại τ4; phiên bản sau gộp có hiệu lực tại τ5 | Đối chiếu D-11/S-12 và D-12/S-13 với hai phiên bản nguồn | Giữ D-12 như đầu mối lịch sử đã gộp vào D-11; D-31 và D-41 không đổi danh tính; phần quan hệ phí thiếu xác nhận tiếp tục được đánh dấu chờ |
| AC-C | Q-58/S-14 có căn cứ tại τ6; D-41/S-15 đã hủy tại τ7 | Xem D-61/S-16 tại τ8 | Ghi nhận K-31/R-68 đối chiếu phần việc; tách phần hoàn của B-07, điều chỉnh nghĩa vụ B-18 và trách nhiệm theo dõi B-29; không ghi nhận hoàn tất khi thiếu xác nhận |
| AC-D | Q-71/S-17 cho phép thủ tục thay thế; K-49/R-74 phát hành D-51/S-09 tại τ8 | Đối chiếu S-09 với S-08 của cùng D-51 thuộc D-42 | Giữ S-08 niêm phong như lịch sử đã thay thế; nêu nhịp hiệu lực S-09 theo đối chứng; để riêng trạng thái thông báo còn mở, không yêu cầu xem nội dung kết quả |
| AC-E | Một phần xác nhận hoặc căn cứ vai trò tại nhịp tác động chưa có trong gói được giao | Kiểm tra điều kiện đóng nhánh | Nêu chính xác phần còn thiếu và đầu việc cần được phân công xác minh; không tự tạo phê duyệt, kéo lùi hiệu lực hoặc quy lỗi cho một chủ thể |

**Thử trường hợp biên:** Nếu gói đối chứng có D-11/S-12 nhưng thiếu D-12/S-13, AC-B chưa đạt điều kiện xác nhận trọn nhánh. Báo cáo vẫn được phép nêu phiên bản đã có và phần chưa đủ căn cứ; không dùng việc D-11 đã đổi để suy ra D-12 đã được xử lý đúng. Tương tự, AC-C chưa đủ để đóng phần hoàn chỉ vì chỉ định đã hủy.

### 6.8. Vì sao chọn thiết kế này?

1. **Giữ căn cứ vai trò theo nhịp tác động:** quyết định và việc thực hiện có thể thuộc các tư cách khác nhau. Cách này giúp đánh giá đúng phạm vi ở từng bước mà không dùng vai trò hiện tại để hợp thức hóa lịch sử.
2. **Đối chứng theo đối tượng và phiên bản:** D-11, D-31, D-41 và D-51 có vòng đời khác nhau. Giữ các liên hệ tường minh giúp giải thích việc gộp mà không làm mất lượt khám, tạo thêm chỉ định hay gán nhầm phiên bản kết quả.
3. **Tách trạng thái thay đổi và trạng thái hệ quả:** quyết định hủy, phần hoàn và xác nhận thông báo có điều kiện kết thúc riêng. Thiết kế này làm phần việc còn mở nhìn thấy được thay vì che trong nhãn “đã xong”.
4. **Giới hạn nội dung người đối chứng được xem:** K-57/R-86 chỉ cần phần đủ kiểm tra các tiêu chí đã giao. Tách căn cứ, phiên bản và tình trạng trách nhiệm khỏi nội dung nguồn giúp thực hiện kiểm tra theo mục đích mà không mở rộng quyền xem.

## 7. Ngoại lệ cần thể hiện trong yêu cầu nghiệp vụ

### 7.1. Thiếu căn cứ vai trò tại nhịp tác động

Nếu chỉ biết vai trò hiện tại của K-17, người đối chứng chưa đủ cơ sở xác nhận quyền của K-17 tại τ2. Ghi nhận phần thiếu, chuyển cho người có thẩm quyền xác minh căn cứ phân công và giữ kết luận “chưa đủ đối chứng”. Không tự gán vai trò hiện tại vào lịch sử.

### 7.2. Lý do được bổ sung sau hành động

Nếu lời giải trình xuất hiện ở τ8 cho tác động tại τ5, giữ rõ đây là bổ sung được tiếp nhận tại τ8. Nó có thể giúp giải thích nhưng không tự biến thành phê duyệt có trước τ5. Cần kiểm tra quyết định thực sự có hiệu lực trước hành động hay chưa.

### 7.3. Hành động bị từ chối hoặc chỉ hoàn tất một phần

Với yêu cầu gộp chưa được duyệt, trạng thái đúng là chờ hoặc từ chối, không phải đã gộp. Với hủy dịch vụ đã thực hiện nhưng phí còn chờ xử lý, trạng thái đối tượng dịch vụ và trạng thái trách nhiệm phí phải cùng được trình bày, không ép chúng về một nhãn chung.

### 7.4. Một quyết định liên quan nhiều đối tượng

Một quyết định có thể cho phép thay đổi nhiều quan hệ, nhưng phải đối chiếu được kết quả riêng của từng đối tượng. Nếu D-11 đã có phiên bản sau gộp nhưng chưa đủ đối chứng về D-12, chưa được xác nhận toàn bộ nhánh gộp hoàn tất.

### 7.5. Mâu thuẫn giữa lời giải trình và phiên bản niêm phong

Khi lời giải trình nói “chưa phát hành” nhưng phiên bản niêm phong thể hiện “đã phát hành”, người đối chứng ghi nhận mâu thuẫn, giới hạn kết luận và yêu cầu xác minh qua thẩm quyền phù hợp. Không sửa một nguồn cho khớp nguồn kia và không kết luận ngay rằng một chủ thể cố ý làm sai.

### 7.6. Người kiểm tra muốn xem nhiều hơn phạm vi được giao

Quyền kiểm tra không đồng nghĩa quyền xem mọi hồ sơ hoặc mọi nội dung kết quả. Với K-57/R-86, phần được xem chỉ cần đủ xác minh chuỗi quyết định, tư cách chủ thể, phiên bản và tình trạng công việc. Nếu cần mở rộng, phải có căn cứ và phạm vi được phê duyệt riêng. Việc xem đối chứng cũng cần trách nhiệm giải trình tương xứng, không trở thành khoảng trống kiểm soát.

## Lỗi thường gặp và cách sửa

| Sai lầm trong yêu cầu | Hậu quả đối với đối chứng | Cách diễn đạt lại |
|---|---|---|
| “Lưu người sửa cuối” | Không biết người đề nghị, phê duyệt và thực hiện từng bước | Giữ trách nhiệm theo từng bước quyết định và từng tác động |
| “Ghi vai trò của người dùng” | Vai trò hiện tại có thể bị dùng để giải thích lịch sử | Xác định vai trò và căn cứ phạm vi tại nhịp tác động |
| “Có lý do là cho sửa” | Lý do bị dùng thay điều kiện phân quyền | Kiểm tra riêng lý do, quyền, phê duyệt và điều kiện đối tượng |
| “Gộp xong thì bỏ hồ sơ cũ” | Mất đầu mối giải thích các lượt khám và nghĩa vụ trước gộp | Giữ quan hệ lịch sử và phiên bản niêm phong trước/sau |
| “Hủy là kết thúc thanh toán” | Che phần hoàn hoặc điều chỉnh còn mở | Theo dõi riêng trạng thái hủy và phần nghĩa vụ của từng bên |
| “Chỉ cần bản kết quả mới nhất” | Không biết bản nào từng có hiệu lực hoặc từng được phát hành | Liên hệ phiên bản cũ, mới, quyết định và tình trạng thông báo |
| “Ghi thật nhiều để chắc chắn” | Tập đối chứng chứa dữ liệu vượt mục đích | Chỉ giữ nội dung tối thiểu đủ giải thích theo quyền được giao |
| “Không thấy đối chứng nên không có sự kiện” | Biến thiếu dữ kiện thành kết luận chắc chắn | Nêu phần thiếu và giới hạn kết luận; xác minh trước khi đóng |

## Bài thực hành

Bốn bài độc lập, từ phân biệt vai trò và trạng thái đến đối chiếu phiên bản và thiết kế gói xác nhận. Không nối dữ kiện giữa các bài để bù phần còn thiếu.

### Bài tập 1: Vai trò sau này có giải thích được hành động trước đó?

Ở tình huống độc lập, K-81 có vai trò R-13 tại τ1. Vai trò này chỉ được đề nghị điều chỉnh D-83. Đến τ4, K-81 mới được giao vai trò R-26 có quyền phê duyệt. Một thay đổi trên D-83 có hiệu lực tại τ2; không có quyết định phê duyệt nào được cung cấp. Lời giải trình “đã có quyền phê duyệt” được bổ sung tại τ5.

Hãy nêu ba kết luận chưa được phép khẳng định và hai nhóm đối chứng cần làm rõ. Không tự tạo quyết định còn thiếu.

### Bài tập 2: Hai trạng thái không được gộp

Ở tình huống độc lập, D-91 đã được hủy theo quyết định Q-92 tại τ3. Bản đối chiếu niêm phong S-93 chỉ xác nhận phần cần hoàn cho B-94; chưa có xác nhận hoàn tất. B-95 chưa nhận xác nhận điều chỉnh nghĩa vụ của mình.

Hãy viết một kết luận trạng thái ngắn nhưng thể hiện đủ phần đã xong và phần còn mở. Nêu ai cần chịu trách nhiệm theo dõi phần mở theo phân công được bổ sung, thay vì tự gán trách nhiệm cho một vai trò chưa có trong đề.

### Bài tập 3: Truy nguyên phiên bản mà không đọc nội dung kết quả

Ở tình huống độc lập, D-96/S-21 đã được phát hành. Quyết định Q-97/S-22 cho phép thủ tục thay thế bằng D-96/S-23 tại τ6. Chủ thể K-98/R-29 thực hiện thủ tục theo phạm vi được giao. Đề chưa cung cấp xác nhận các bên thuộc phạm vi đã được thông báo.

Hãy mô tả chuỗi trách nhiệm tối thiểu cần giữ, trạng thái S-21 và một kết luận chưa được phép đưa ra. Không bổ sung nội dung chuyên môn hoặc dữ liệu nhận diện bên nhận.

### Bài tập 4: Thiết kế kết luận có giới hạn khi gói đối chứng chưa đủ

Ở tình huống độc lập, tại τ1 K-62/R-32 đề nghị xem xét hai hồ sơ D-63/S-31 và D-64/S-32. Vai trò này chỉ có quyền đề nghị. Tại τ3, K-65/R-35 phê duyệt Q-66/S-33 chọn D-63 làm đầu mối; đề xác nhận R-35 có quyền phê duyệt và thực hiện trong phạm vi này. Tại τ4, K-65/R-35 tạo D-63/S-34. Gói được cung cấp chưa có phiên bản sau gộp của D-64 và chưa có xác nhận quan hệ của lượt D-67 vốn liên hệ D-64. D-67 có chỉ định D-68; không có quyết định hủy hay dữ kiện về phí. Tại τ5, K-69/R-38 được giao kiểm tra độc lập phần đối chứng tối thiểu, không được sửa dữ liệu nguồn.

Đầu ra cần có: (a) một bảng bốn bước đề nghị, phê duyệt, thực hiện, đối chiếu, ghi chủ thể/vai trò/nhịp/phạm vi đã biết và phần còn thiếu; (b) ba tiêu chí Cho trước–Khi–Thì để kiểm tra quyền tại nhịp tác động, tính đủ của hai phía sau gộp và danh tính D-67/D-68; (c) một kết luận ngắn tại τ5 và phạm vi K-69 được xem. Không bổ sung quyết định, phiên bản hoặc trách nhiệm phí chưa được cung cấp.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài tập 1:** Chưa được kết luận K-81 có quyền phê duyệt tại τ2, thay đổi đã được phê duyệt hợp lệ hoặc lời giải trình τ5 là phê duyệt có trước τ2. Cần làm rõ căn cứ phân công và phạm vi hiệu lực tại τ2; đồng thời xác minh quyết định thực sự cho phép thay đổi, chủ thể quyết định và quan hệ của quyết định với phiên bản có hiệu lực. Với dữ kiện hiện có chỉ có thể kết luận chuỗi thẩm quyền còn thiếu đối chứng.

**Bài tập 2:** Có thể viết: “D-91 đã hủy theo Q-92; phần hoàn cho B-94 và xác nhận điều chỉnh của B-95 còn chờ đối chứng hoàn tất”. Đề chưa có phân công nên cần xác định rõ chủ thể được giao theo dõi từng phần và chủ thể xác nhận kết thúc; không tự mặc định người hủy là người hoàn hoặc người xác nhận quyền lợi.

**Bài tập 3:** Giữ liên hệ D-96/S-21, Q-97/S-22, K-98/R-29, căn cứ phạm vi vai trò, nhịp hiệu lực τ6 và D-96/S-23. S-21 là phiên bản lịch sử đã bị thay thế, không bị ghi đè thành S-23. Chưa được kết luận mọi bên thuộc phạm vi đã được thông báo. Bài không yêu cầu và không đủ dữ kiện đánh giá nội dung chuyên môn.

**Bài tập 4:** Bảng đối chiếu có thể như sau:

| Bước | Chủ thể/vai trò và nhịp | Phạm vi kết luận |
|---|---|---|
| Đề nghị | K-62/R-32 tại τ1 | Có yêu cầu xem xét D-63/S-31 và D-64/S-32; không có quyền tự duyệt |
| Phê duyệt | K-65/R-35 tại τ3 | Q-66/S-33 chọn D-63; căn cứ quyền đã được đề xác nhận trong phạm vi gộp |
| Thực hiện | K-65/R-35 tại τ4 | Có D-63/S-34; còn thiếu phiên bản sau gộp của D-64, không được tự đặt mã phiên bản |
| Đối chiếu | K-69/R-38 tại τ5 | Đã được giao kiểm tra; chưa đủ đối chứng hai phía và quan hệ D-67; không có quyền sửa nguồn |

Ba tiêu chí mẫu: (1) **Cho trước** phân công ở τ1 và τ3, **khi** đối chiếu tư cách ra quyết định, **thì** K-62 chỉ được ghi là người đề nghị và K-65 là người phê duyệt trong phạm vi đã xác nhận. (2) **Cho trước** chỉ có D-63/S-34, **khi** kiểm tra điều kiện đóng gộp, **thì** phải nêu thiếu phiên bản sau gộp của D-64 và chưa xác nhận trọn nhánh, vì một phía không chứng minh được cả hai phía. (3) **Cho trước** D-67 và D-68 có danh tính riêng, **khi** xem hệ quả gộp, **thì** giữ hai đối tượng riêng và yêu cầu xác nhận quan hệ hiện hành của D-67, không coi D-68 đã hủy vì không có quyết định đó.

Kết luận tại τ5: “Có phê duyệt Q-66/S-33 và phiên bản D-63/S-34; nhánh gộp còn chờ đối chứng phía D-64 và quan hệ D-67. Chưa đủ căn cứ đóng nhánh hoặc kết luận về phí”. K-69 chỉ xem chuỗi tư cách, căn cứ, phiên bản và tình trạng phần việc được giao. Đề bài không tạo quyền xem nội dung nguồn hay quyền điều chỉnh, vì kiểm tra và thực hiện là hai phạm vi khác nhau.

</details>

## Câu hỏi tự kiểm tra

1. Mã chủ thể và mã vai trò trả lời hai câu hỏi khác nhau nào? Vì sao ghi một trong hai là chưa đủ?
2. Nếu nhịp xảy ra và nhịp ghi nhận khác nhau, có được thay cả hai bằng một nhịp để báo cáo gọn hơn không? Vì sao?
3. Vì sao một lý do được mô tả rõ vẫn chưa đủ căn cứ kết luận thay đổi đã được phép thực hiện?
4. Khi hai hành động có cùng nhịp và chưa có đối chứng về thứ tự, người kiểm tra nên kết luận thế nào?
5. Một đề nghị bị từ chối có còn cần đối chứng trách nhiệm không? Điều gì không được suy ra từ việc từ chối?
6. Vì sao niêm phong phiên bản theo quy ước bài học không đồng nghĩa mọi người kiểm tra đều được xem nội dung phiên bản đó?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Mã chủ thể cho biết ai tham gia; mã vai trò cho biết tham gia với tư cách nào. Cần thêm căn cứ phạm vi ở nhịp tác động, vì cùng chủ thể có thể mang nhiều vai trò và một vai trò không cho phép mọi tác động.
2. Không. Nhịp xảy ra giúp xét trình tự nghiệp vụ, nhịp ghi nhận giúp nhận biết phần được tiếp nhận muộn. Gộp chúng có thể làm sai quan hệ giữa đề nghị, phê duyệt và hiệu lực; nhịp hiệu lực cũng cần được giữ riêng khi khác hai nhịp này.
3. Lý do giải thích mục đích, không tự cấp quyền. Cần đối chiếu riêng phân công tại nhịp tác động, phạm vi đối tượng, quyết định cần thiết và kết quả thực hiện trước khi đưa ra kết luận.
4. Ghi “chưa xác định được thứ tự” và nêu đối chứng về quan hệ điều kiện còn thiếu. Cùng nhịp không chứng minh hai hành động có quan hệ trước–sau hoặc rằng phê duyệt chắc chắn có trước thực hiện.
5. Có, vì đề nghị, chủ thể, vai trò được khai báo, đối tượng và quyết định từ chối vẫn cần giải thích được. Từ chối không chứng minh thay đổi đã xảy ra, cũng không tự chứng minh chủ thể có hành vi sai phạm.
6. Niêm phong là yêu cầu giữ nguyên ý nghĩa đối chứng của phiên bản, còn quyền xem phụ thuộc nhiệm vụ và phạm vi được giao. Giữ lịch sử không mở rộng người nhận; trong bài đây cũng không phải bảo đảm mật mã hay tuyên bố tuân thủ pháp lý.

</details>

## Checklist trước khi xuất bản

Các tiêu chí sau dùng để rà soát sản phẩm phân tích của tình huống lớp học, không phải bộ tiêu chuẩn triển khai kỹ thuật:

- [ ] Với một phiên bản đã thay đổi, xác định được đối tượng, chủ thể thực hiện, vai trò tại nhịp tác động và căn cứ phạm vi cho phép.
- [ ] Khi có đề nghị và phê duyệt, phân biệt các nhịp và chủ thể của hai bước; không trình bày đề nghị như quyết định có hiệu lực.
- [ ] Khi quyết định chỉ chấp thuận một phạm vi, đối chiếu được phần thay đổi thực tế với phạm vi đó; không tự coi phần ngoài phạm vi là hợp lệ.
- [ ] Với gộp hồ sơ, truy nguyên được quan hệ trước/sau mà không biến nhiều lượt khám hoặc nhiều chỉ định thành một đối tượng.
- [ ] Với hủy D-41, chỉ rõ từng phần trách nhiệm của B-07, B-18, B-29 đang ở trạng thái nào mà không cần dữ liệu thanh toán thật.
- [ ] Với D-51, xác định được S-09 thay thế S-08 và theo quyết định nào; giữ trạng thái thông báo riêng.
- [ ] Nếu dữ kiện về thứ tự, vai trò hoặc xác nhận hoàn tất còn thiếu, thể hiện phần chưa đủ căn cứ, không tự hoàn chỉnh lịch sử.
- [ ] Với bản bổ sung sau niêm phong, giữ quan hệ với phần cũ và nhịp tiếp nhận bổ sung; không làm đổi ý nghĩa phần cũ.
- [ ] Giới hạn vai trò kiểm tra độc lập ở phần đủ mục đích, không mặc nhiên cho xem nội dung nguồn nhạy cảm.
- [ ] Kiểm tra ca và đáp án chỉ có mã mờ lớp học, nhịp tương đối và phiên bản niêm phong; không có dữ liệu thật, cách truy cập kỹ thuật hoặc chỉ dẫn lâm sàng.

## Tổng kết

**Kết luận:** Dấu vết tốt giúp chỉ ra điều đã biết, căn cứ biết điều đó và phần còn chưa biết. Khi giữ riêng chủ thể, vai trò tại thời điểm tác động, lý do, quyết định, đối tượng và phiên bản, người phân tích có thể giải thích thay đổi mà không đánh đồng hồ sơ, lịch hẹn, lượt khám, chỉ định, kết quả hoặc trách nhiệm phí của các bên.

## Tài liệu tham khảo

- [HL7 FHIR R4 — AuditEvent, Scope and Usage; Background and Context](https://hl7.org/fhir/R4/auditevent.html): tham khảo khái niệm ghi nhận sự kiện phục vụ kiểm tra và phân biệt dấu vết sự kiện với ngữ cảnh hình thành dữ liệu. Bài chỉ sử dụng ý nghĩa nghiệp vụ, không trình bày cấu trúc kỹ thuật.
- [HL7 FHIR R4 — Provenance, Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/provenance.html): tham khảo cách hiểu nguồn gốc và hoạt động tạo hoặc sửa một phiên bản cùng các bên tham gia.
- [HL7 FHIR R4 — Security, Authorization/Access Control](https://hl7.org/fhir/R4/security.html): tra cứu khái niệm quyền phụ thuộc vai trò, điều kiện, mục đích và ngữ cảnh; bài chỉ tham khảo nguyên tắc phân định quyền, không sử dụng hướng dẫn triển khai kỹ thuật.

Ba trang chính thức ở trên đã được mở để đối chiếu phạm vi khái niệm. Đây là các tài liệu tham khảo khái niệm của bản R4 được chỉ định rõ, không phải tuyên bố rằng tình huống lớp học đã tuân thủ một chuẩn hoặc đáp ứng yêu cầu pháp lý. Mã mờ, nhịp tương đối, phiên bản niêm phong và phạm vi vai trò trong bài là quy ước sư phạm riêng.
