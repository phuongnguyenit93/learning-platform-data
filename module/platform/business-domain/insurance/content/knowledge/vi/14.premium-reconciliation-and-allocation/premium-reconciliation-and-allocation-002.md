# Quy tắc ưu tiên kỳ phí cũ và quyền lợi cần duy trì

> **Trọng tâm:** Phân bổ phí không chỉ là trừ số tiền vừa nhận khỏi một khoản phải thu. BA bảo hiểm phải làm rõ khoản tiền được phép dùng cho hợp đồng nào, kỳ nào và nhóm quyền lợi nào, đồng thời giải thích chính xác việc phân bổ đó có và không có tác động gì đến tình trạng bảo hiểm.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt ưu tiên thu hồi khoản phí đến hạn với việc đánh giá quyền lợi bảo hiểm còn hiệu lực.
- Xác định phạm vi áp dụng của nguyên tắc kỳ cũ trước và những trường hợp phải dừng để làm rõ chỉ định.
- Đặc tả thứ tự phân bổ có căn cứ, có phiên bản và tái hiện được thay vì chỉ ghi “FIFO”.
- Mô hình hóa nghĩa vụ phí, khoản tiền nhận, phân bổ, số dư chờ và điều chỉnh mà không dùng cùng một trạng thái cho tất cả.
- Xử lý tiền thiếu, nhiều kỳ phí, sản phẩm chính và bổ trợ, nhiều hợp đồng và khoản tiền bị đảo.
- Tính đúng kết quả phân bổ cho tình huống xuyên suốt và giải thích những quyền lợi chưa thể kết luận.
- Viết tiêu chí nghiệm thu, thông báo và gói bàn giao cho thu phí, quản lý hợp đồng và giải quyết quyền lợi.

## 1. Vấn đề nghiệp vụ: cùng một số tiền có thể dẫn đến các kết quả rất khác

Một bên mua có hai kỳ phí chưa đóng, đồng thời muốn duy trì bảo hiểm bổ trợ cho con. Người này chuyển một khoản tiền không đủ thanh toán toàn bộ và ghi nội dung “đóng phí tháng này”. Nếu hệ thống chỉ tìm khoản nợ cũ nhất của toàn bộ khách hàng rồi trừ dần, giao dịch có thể đúng về phép cộng nhưng sai về hợp đồng, sai phạm vi được chỉ định và sai thông báo cho khách hàng.

Một cách xử lý khác cũng nguy hiểm: hệ thống ưu tiên quyền lợi được nhân viên đánh dấu “quan trọng”, chuyển tiền sang sản phẩm bổ trợ, rồi hiển thị “đã duy trì bảo vệ”. Cách này có thể bỏ qua điều kiện sản phẩm chính phải được đóng đủ hoặc bổ trợ không được tồn tại độc lập.

Bài toán vì vậy có ba câu hỏi tách biệt:

| Câu hỏi | Đầu ra cần có | Không được suy diễn thành |
|---|---|---|
| Tiền có thực sự sẵn sàng để phân bổ không? | Khoản thu được xác nhận, số tiền khả dụng, bằng chứng và thời điểm | Mọi ảnh chụp lệnh chuyển đều là tiền đã nhận |
| Tiền được gắn vào nghĩa vụ nào theo quy tắc nào? | Danh sách dòng phân bổ hoặc lý do giữ chờ | Tiền nhận của một người được dùng tùy ý cho cả gia đình |
| Sau phân bổ, điều kiện bảo hiểm được đánh giá ra sao? | Kết quả từ quy trình quản lý hiệu lực theo điều khoản áp dụng | Thu đủ phí là tự động bảo hiểm cho mọi sự kiện quá khứ |

Trong bài, **ưu tiên kỳ cũ** là một quy tắc nghiệp vụ được xác định cho một phạm vi hợp lệ. **Quyền lợi cần duy trì** là yêu cầu phải kiểm tra cấu trúc và điều kiện duy trì của sản phẩm, không phải quyền cho hệ thống tự quyết định khách hàng nên giữ hay bỏ bảo hiểm nào.

Các hợp đồng, mã giao dịch, biểu phí, thời điểm xử lý và quy tắc minh họa dưới đây đều là dữ liệu giả định phục vụ học tập. Không dùng chúng làm điều khoản của một sản phẩm thương mại.

## 2. Xác định đúng đối tượng trước khi xếp thứ tự

### 2.1. Không gom ba vai trò thành một “khách hàng”

Trong phân tích, cần có liên kết riêng cho **bên mua bảo hiểm**, **người được bảo hiểm** và **người thụ hưởng**. Người thực hiện chuyển khoản có thể lại là một người khác.

Bảng sau là cách phân công trách nhiệm trong thiết kế minh họa, phải được đối chiếu với hồ sơ ủy quyền và quy trình thực tế:

| Vai trò | Thông tin cần xác minh trong nghiệp vụ phân bổ | Điều không tự động có được từ vai trò |
|---|---|---|
| Bên mua bảo hiểm | Mã định danh, hợp đồng liên quan, yêu cầu sử dụng tiền và căn cứ chấp thuận | Quyền sửa mọi điều kiện sản phẩm trái thỏa thuận |
| Người được bảo hiểm | Người và quyền lợi gắn với từng dòng phí, các phụ thuộc cần kiểm tra | Quyền điều chuyển tiền chỉ vì là người được bảo vệ |
| Người thụ hưởng | Vai trò nhận quyền lợi theo hồ sơ hợp đồng khi có căn cứ chi trả | Quyền chỉ định phân bổ phí chỉ vì có tên thụ hưởng |
| Người chuyển tiền | Nguồn chuyển, tham chiếu, chứng từ, quan hệ với khoản thu | Quyền thay bên mua quyết định hợp đồng đích |
| Đại lý hoặc nhân viên tiếp nhận | Phạm vi tác nghiệp, bằng chứng tiếp nhận chỉ định | Quyền tự bỏ bổ trợ hoặc chuyển tiền giữa hai hợp đồng |

Ví dụ: bà Mai là bên mua, ông Nam là người được bảo hiểm, con gái là người thụ hưởng và em trai bà Mai chuyển khoản. Sự trùng khớp tên người chuyển với người thụ hưởng không phải tiêu chí phân bổ. Đích sử dụng tiền phải được xác định từ tham chiếu hợp lệ và hồ sơ được xác nhận, không từ suy đoán quan hệ gia đình.

### 2.2. Đơn vị nhỏ nhất được coi là “đóng đủ”

Không phải sản phẩm nào cũng cho phép thanh toán từng dòng quyền lợi độc lập. BA phải tìm **đơn vị hoàn thành nghĩa vụ phí** trước khi xây thuật toán.

| Cấu trúc minh họa | Đơn vị đánh giá hoàn thành | Hệ quả khi thiếu tiền |
|---|---|---|
| Một kỳ gồm sản phẩm chính và bổ trợ, quy định phải đóng trọn | Cả nhóm phí của kỳ | Chưa được đánh dấu kỳ đã đóng đủ chỉ vì phần chính đủ |
| Bổ trợ có lịch và cơ chế thanh toán riêng đã được phép | Nghĩa vụ của từng thành phần theo điều kiện riêng | Có thể đánh giá riêng nhưng vẫn kiểm tra phụ thuộc hiệu lực |
| Sản phẩm có tài khoản và khấu trừ định kỳ | Cơ chế nộp tiền, phân bổ vào tài khoản và khấu trừ theo sản phẩm | Không dùng số kỳ đóng đủ thay cho mọi phép kiểm tra tài khoản |
| Hợp đồng có nhiều đối tượng trong danh sách | Đơn vị hợp đồng hoặc từng đối tượng theo thỏa thuận | Không tự chia đều khoản thiếu cho mọi người |
| Khoản nộp dành cho yêu cầu khôi phục | Hồ sơ và điều kiện khôi phục đã được xác định | Không coi là kỳ phí thường có thể tự động làm hợp đồng hoạt động lại |

“Không đủ một kỳ” không đồng nghĩa “không ghi nhận được tiền”. Có thể đã nhận và giữ tiền chờ, trong khi nghĩa vụ phí vẫn chưa hoàn thành. Thiết kế phải biểu diễn được cả hai sự thật.

### 2.3. Bốn mốc thời gian không thay thế nhau

1. **Ngày đến hạn của nghĩa vụ:** dùng để xác định kỳ phí và thứ tự trong phạm vi cho phép.
2. **Thời điểm nhận tiền được công nhận:** xác định theo điều kiện sản phẩm, kênh thu và bằng chứng liên quan.
3. **Thời điểm hạch toán hoặc phân bổ:** khi hệ thống thực hiện ghi nhận nghiệp vụ.
4. **Thời điểm có hiệu lực của thay đổi bảo hiểm:** do quy trình hợp đồng xác định, không tự lấy bằng thời điểm chạy phân bổ.

Một khoản thu được xử lý muộn có thể cần điều chỉnh ghi nhận theo bằng chứng hợp lệ. Điều đó không cho phép nhân viên tùy ý sửa lịch sử bảo hiểm. Phải có quy trình đánh giá riêng, lưu cả thời điểm nghiệp vụ và thời điểm ghi nhận hệ thống.

## 3. Lấy quy tắc từ đâu và giới hạn của “kỳ cũ trước”

### 3.1. Tách căn cứ pháp lý, điều khoản và thiết kế vận hành

Ở Việt Nam, với hợp đồng nhân thọ thỏa thuận đóng nhiều lần, khoản 2 Điều 37 áp dụng gia hạn 60 ngày khi đã đóng một hoặc một số kỳ nhưng không thể đóng các kỳ tiếp theo. Không mở rộng mốc này thành quy tắc chung cho phí đầu tiên hoặc mọi loại bảo hiểm. Khoản 3 cùng điều quy định về thỏa thuận khôi phục; nhận phí thiếu không thay thế việc xác định điều kiện khôi phục. Khoản 4 cũng đặt giới hạn đối với việc tự khấu trừ từ giá trị hoàn lại khi chưa có đồng ý, với ngoại lệ bảo hiểm nhóm cần đọc đúng phạm vi. Xem [Luật Kinh doanh bảo hiểm, bản hợp nhất 31/VBHN-VPQH, Điều 37](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf#page=21).

Những căn cứ trên không phải một thuật toán phân bổ chi tiết cho mọi sản phẩm. Trong đặc tả, nên chia tài liệu căn cứ thành ba tầng:

- **Ràng buộc phải tuân thủ:** pháp luật áp dụng và kết luận của bộ phận pháp chế cho vấn đề cụ thể.
- **Cấu hình nghiệp vụ hợp đồng:** phiên bản sản phẩm, điều khoản, phụ lục, lịch phí và các chỉ định được phép.
- **Cách vận hành được phê duyệt:** quy trình nhận tiền, mức thẩm quyền, xử lý ngoại lệ, mã lý do và thông báo.

Không dùng một tham số vận hành mới để âm thầm thay đổi quyền và nghĩa vụ đã xác lập trong hợp đồng. Khi các căn cứ có dấu hiệu xung đột, đầu ra của phân bổ là “cần xác minh quy tắc”, không phải tự lựa chọn phương án thuận tiện cho hệ thống.

### 3.2. Ví dụ từ tài liệu sản phẩm không phải quy tắc toàn thị trường

Quy tắc, Điều khoản **An Tâm Hoạch Định** của Bảo Việt Nhân thọ có cơ chế riêng: khoản 19.2.2 mô tả phân bổ phí thực đóng lần lượt theo năm đóng phí cơ bản; phần còn lại sau các kỳ đã phát sinh được xem xét cho phí đóng thêm, có lưu ý về yêu cầu khác hợp lệ của bên mua. Khoản 19.3.1 đặt điều kiện đối với đóng thêm. Đây là ví dụ cho việc phải nhận diện đúng loại phí và phiên bản sản phẩm, không phải căn cứ để áp cùng một cấu hình cho hợp đồng khác. Xem [Điều 19 trong Quy tắc, Điều khoản An Tâm Hoạch Định](https://www.baovietnhantho.com.vn/storage/9e2ed752-4ea8-4c12-a62b-1433282e585c/Dieukhoan_CUVL06---AN-TAM-HOACH-DINH-%28gui-small%29.pdf).

Trong phần hướng dẫn đăng ký phí đóng thêm cho hợp đồng liên kết chung, mẫu YCKH-04 của cùng doanh nghiệp yêu cầu xử lý các khoản phí định kỳ đến hạn chưa đóng trước. Biểu mẫu còn hướng dẫn xác nhận việc tư vấn về phân bổ phí và khả năng duy trì hợp đồng khi thay đổi điều kiện đóng phí. Đây là ví dụ về **điều kiện tiên quyết theo đúng loại yêu cầu**, không phải quy tắc áp cho mọi giao dịch hay mọi doanh nghiệp. Tham khảo [mẫu YCKH-04 về thay đổi điều kiện đóng phí, phần hướng dẫn mục 3](https://www.baovietnhantho.com.vn/storage/9143d3db-266d-4005-aa37-5ef22c557a13/YCKH-04-Thay-doi-dieu-kien-dong-phi.pdf#page=2).

### 3.3. Phát biểu quy tắc đủ rõ để thực hiện

Phát biểu yếu:

> Tiền về thì trừ nợ cũ trước, ưu tiên các quyền lợi cần duy trì.

Phát biểu dùng được trong **mô hình giả định của bài học**:

> Sau khi khoản thu được xác nhận và chỉ định sử dụng tiền hợp lệ, phân bổ trong từng hợp đồng đích được phép. Với các nhóm phí đến hạn đủ điều kiện, chọn nhóm có ngày đến hạn sớm nhất. Mỗi nhóm phải được tài trợ đủ trước khi xác nhận hoàn thành. Nếu tiền còn lại không đủ nhóm tiếp theo, giữ tiền chờ trong đúng phạm vi chỉ định; không tự chuyển sang hợp đồng khác, không bỏ sản phẩm bổ trợ và không coi phần tiền chờ là quyền lợi đã được duy trì.

Phát biểu thứ hai xác định được điều kiện vào, phạm vi, thứ tự, đơn vị hoàn thành, điểm dừng và điều cấm. Nó vẫn cần thêm mã quy tắc, phiên bản, người phê duyệt và cách xử lý hai nhóm cùng ngày đến hạn.

## 4. Mô hình dữ liệu nghiệp vụ để giải thích được từng đồng tiền

### 4.1. Tách nghĩa vụ, khoản thu và phân bổ

| Đối tượng | Ví dụ trường thông tin | Câu hỏi nó trả lời |
|---|---|---|
| Nghĩa vụ phí | Mã nghĩa vụ, hợp đồng, kỳ, loại phí, số gốc, điều chỉnh, số đã hoàn thành | Phải đóng cho cái gì và hiện còn bao nhiêu? |
| Nhóm phí | Mã nhóm, các thành phần, điều kiện đóng trọn, quy tắc phụ thuộc | Những dòng nào phải được xử lý cùng nhau? |
| Khoản thu | Mã khoản thu, tham chiếu ngoài, số tiền, tiền tệ, thời điểm, trạng thái xác nhận | Có bao nhiêu tiền thực sự có thể dùng? |
| Chỉ định | Chủ thể chỉ định, phạm vi, số tiền, thời hạn, bằng chứng xác nhận | Được phép dùng tiền vào đâu? |
| Phương án phân bổ | Các đích dự kiến, số tiền, căn cứ, phiên bản dữ liệu | Nếu thực hiện thì kết quả là gì? |
| Dòng phân bổ đã ghi nhận | Mã dòng, khoản thu nguồn, nghĩa vụ đích, số tiền, quy tắc, thời điểm | Tiền đã được sử dụng cho nghĩa vụ nào? |
| Số dư chờ | Nguồn tiền, phạm vi được dùng, số dư, lý do chờ, người xử lý | Tiền chưa sử dụng hiện ở đâu và tại sao? |
| Điều chỉnh hoặc đảo | Tham chiếu bản gốc, số tiền điều chỉnh, lý do, người duyệt | Kết quả hiện tại khác bản cũ như thế nào? |
| Đánh giá hiệu lực | Phiên bản hợp đồng, quyền lợi, mốc đánh giá, kết luận và căn cứ | Tình trạng bảo hiểm là gì sau khi xét đủ điều kiện? |

Một nghĩa vụ có thể được tài trợ từ nhiều khoản thu nếu quy tắc cho phép. Một khoản thu có thể được phân bổ cho nhiều nghĩa vụ trong phạm vi hợp lệ. Vì vậy, quan hệ giữa khoản thu và nghĩa vụ thường không thể biểu diễn bằng một trường `policy_id` duy nhất trên giao dịch ngân hàng.

### 4.2. Các trạng thái cần tách

Không nên có một trạng thái `PAID` chung cho khoản thu, kỳ phí và hợp đồng.

- Khoản thu có thể ở trạng thái: đang xác minh, đã xác nhận, bị đảo một phần, bị đảo toàn bộ.
- Phương án phân bổ có thể: dự kiến, chờ làm rõ, chờ duyệt, đã ghi nhận, đã bị thay thế.
- Nghĩa vụ có thể: chưa hoàn thành, đang tích lũy tiền được giữ chờ, đã hoàn thành, được điều chỉnh hoặc được miễn theo quyết định hợp lệ.
- Hợp đồng và từng quyền lợi có vòng đời riêng do quản lý hợp đồng kiểm soát.

Các tên trạng thái trên là gợi ý thiết kế, không phải mã bắt buộc. Điều bắt buộc về mặt phân tích là không đánh mất những khác biệt nghiệp vụ này.

### 4.3. Bất biến bảo toàn tiền

Tại một thời điểm đối chiếu, trong cùng tiền tệ và cùng tập khoản thu:

```text
Tiền nhận đã xác nhận
- tiền nhận bị đảo
- tiền đã hoàn thực tế
= phân bổ ròng còn hiệu lực
+ tiền giữ chờ
+ tiền còn lại chưa phân loại
```

Trong đó, **phân bổ ròng** bằng các dòng ghi nhận trừ các dòng đảo phân bổ tương ứng. Nếu tiền hoàn đã được đưa vào vế trái thì không được tiếp tục cộng lại như một số dư chờ ở vế phải.

Không dùng công thức bảo toàn tiền này để suy ra doanh thu, giá trị tài khoản đầu tư hay số tiền bảo hiểm. Đó là các phép đo khác, có cơ chế và điều kiện riêng.

Một kiểm soát thứ hai là:

```text
Tổng phân bổ ròng vào nghĩa vụ
không vượt số tiền nghĩa vụ được phép nhận tại phiên bản đang áp dụng.
```

Nếu có ghi nhận trả trước hoặc đóng thêm, chúng phải có đối tượng đích và điều kiện riêng. Không làm nghĩa vụ cũ có số dư âm rồi gọi phần âm là tiền đóng thêm.

## 5. Xây thứ tự phân bổ: lọc trước, xếp sau

### 5.1. Bước 1: xác minh số tiền khả dụng

Tiền dùng để lập phương án phải là tiền đủ điều kiện theo quy trình xác nhận khoản thu. Cần phân biệt thông báo thành công từ kênh, tiền đối chiếu ngân hàng và số tiền khách hàng dự kiến chuyển.

Ví dụ: khách nói đã chuyển 3.200.000 đồng nhưng ngân hàng mới xác nhận 3.190.000 đồng. Không tự sinh 10.000 đồng còn thiếu, không đánh dấu đủ vì “chênh lệch nhỏ”. Nếu có cơ chế dung sai, phải có quy tắc đã được phê duyệt và bút toán hoặc quyết định tương ứng, không dùng làm giả định mặc định.

Các khoản bị phong tỏa, đang tranh chấp hoặc đã được dùng cho giao dịch khác không được cùng lúc tính là khả dụng cho phương án mới.

### 5.2. Bước 2: xác định phạm vi đích được phép

Phạm vi có thể là:

- Một hợp đồng xác định và các kỳ phí đủ điều kiện của hợp đồng đó.
- Một nghĩa vụ hoặc nhóm phí được chỉ định rõ, nếu sản phẩm cho phép chỉ định như vậy.
- Nhiều hợp đồng với số tiền hoặc cách chia đã được xác nhận.
- Khoản tiền chưa xác định được hợp đồng, phải giữ chờ truy tìm và liên hệ theo quy trình.

**Cùng bên mua không đồng nghĩa cùng quỹ tiền được tùy ý điều chuyển.** Hệ thống phải lưu bằng chứng cho phạm vi nhiều hợp đồng. Nếu nội dung chuyển tiền chỉ nêu hợp đồng A, không tự dùng tiền cho B vì B gần hạn hơn.

Nếu chỉ định “kỳ tháng 12” xung đột với điều khoản hoặc cấu hình hợp lệ yêu cầu xử lý kỳ tháng 11 trước, không âm thầm bỏ chỉ định cũng không âm thầm vượt quy tắc. Phải thể hiện xung đột, giải thích phương án được phép và lấy xác nhận hoặc xử lý theo cơ chế đã thỏa thuận.

### 5.3. Bước 3: lọc các nghĩa vụ đủ điều kiện

Trước khi sắp theo ngày, loại khỏi danh sách tự động những đối tượng như:

- Nghĩa vụ đã được thanh toán đủ hoặc đã bị hủy hợp lệ.
- Dòng phí của phiên bản lịch phí cũ đã được thay thế.
- Khoản đang tranh chấp chưa có kết luận cho phép thu hoặc phân bổ.
- Hợp đồng cần xử lý khôi phục theo hồ sơ riêng thay vì thu kỳ tiếp theo thông thường.
- Khoản đóng thêm, trả trước hoặc yêu cầu tăng quyền lợi chưa đáp ứng điều kiện nhận tiền tương ứng.
- Hợp đồng khác ngoài phạm vi được phép.

“Loại khỏi tự động” không có nghĩa là xóa khỏi hồ sơ. Cần lưu mã lý do để nhân viên biết tại sao một nghĩa vụ được nhìn thấy trên màn hình nhưng chưa thể chọn.

### 5.4. Bước 4: xếp thứ tự trong phạm vi hợp lệ

Một khóa xếp thứ tự cho mô hình giả định có thể là:

```text
1. Phạm vi hợp đồng hoặc phần tiền đã được chỉ định hợp lệ.
2. Nhóm nghĩa vụ được phép xử lý theo phiên bản quy tắc.
3. Ngày đến hạn tăng dần trong nhóm áp dụng kỳ cũ trước.
4. Thứ tự thành phần đã được định nghĩa cho sản phẩm, nếu cần.
5. Mã nghĩa vụ ổn định để xử lý trường hợp đồng hạng.
```

Mục 5 chỉ làm kết quả lặp lại được khi không còn khác biệt nghiệp vụ. Không dùng mã ngẫu nhiên để lựa chọn giữa hai quyền lợi có hậu quả bảo hiểm khác nhau mà đáng lẽ phải được quy định ở mục 2 hoặc mục 4.

Không xếp theo ngày tạo bản ghi nếu ngày đó chỉ phản ánh thời điểm chuyển đổi dữ liệu. Một nghĩa vụ tháng 11 được nhập bù sau nghĩa vụ tháng 12 vẫn là kỳ cũ hơn theo ngày đến hạn đã xác minh.

### 5.5. Bước 5: kiểm tra mức tài trợ và điều kiện duy trì

Ở mỗi nhóm phí:

1. Xác định số còn thiếu sau các phân bổ đã có hiệu lực và điều chỉnh được phê duyệt.
2. Kiểm tra tiền khả dụng trong đúng phạm vi.
3. Nếu đủ và điều kiện khác thỏa mãn, tạo phương án hoàn thành nhóm.
4. Nếu chưa đủ, xử lý theo chế độ tiền thiếu của sản phẩm: giữ chờ, tích lũy hoặc phân bổ một phần nếu được phép.
5. Không chuyển sang nhóm kỳ sau chỉ để tạo nhiều dòng “có đóng” khi kỳ trước chưa đạt điều kiện.
6. Chuyển kết quả cần thiết cho quản lý hợp đồng để đánh giá hiệu lực riêng.

Nhận tiền một phần không được tự động kéo dài thời hạn hoàn thành. Nếu sản phẩm có cơ chế khác, đặc tả phải nêu rõ căn cứ và điểm bắt đầu lại thời hạn, thay vì để hành vi phát sinh ngầm từ mỗi lần thu tiền.

### 5.6. Luồng nghiệp vụ tổng thể

```mermaid
flowchart TD
    A[Khoản thu đã có bằng chứng] --> B{Tiền đủ điều kiện sử dụng?}
    B -- Chưa --> C[Giữ chờ xác minh khoản thu]
    B -- Có --> D[Xác minh chủ thể và phạm vi chỉ định]
    D --> E{Phạm vi và quy tắc thống nhất?}
    E -- Chưa --> F[Đưa ngoại lệ để làm rõ hoặc phê duyệt]
    E -- Có --> G[Lấy nghĩa vụ và phiên bản hợp đồng liên quan]
    G --> H[Lọc nghĩa vụ đủ điều kiện]
    H --> I[Xếp kỳ cũ trước trong phạm vi được phép]
    I --> J{Đủ tiền cho đơn vị hoàn thành?}
    J -- Không --> K[Giữ tiền thiếu theo đúng quy tắc sản phẩm]
    J -- Có --> L[Lập phương án và giải thích kết quả]
    L --> M{Dữ liệu còn đúng khi ghi nhận?}
    M -- Không --> G
    M -- Có --> N[Ghi nhận phân bổ và số dư một lần]
    N --> O[Bàn giao đánh giá hiệu lực và gửi kết quả phù hợp]
    K --> O
```

Sơ đồ cố ý tách **xác nhận khoản thu**, **phân bổ** và **đánh giá hiệu lực**. Nhánh tiền thiếu vẫn có thông báo và người chịu trách nhiệm; nó không kết thúc bằng một trạng thái không ai theo dõi.

## 6. Quyền lợi cần duy trì: xử lý phụ thuộc thay vì tự chọn thay khách hàng

### 6.1. Biểu diễn phụ thuộc của sản phẩm chính và bổ trợ

Một bổ trợ có thể phụ thuộc vào tình trạng của sản phẩm chính hoặc có các điều kiện tham gia, tái tục, độ tuổi và kết thúc riêng. BA phải hỏi theo từng sản phẩm, không chỉ kiểm tra trường “rider = true”.

Các câu hỏi cần có câu trả lời thành văn:

- Bổ trợ có được duy trì nếu sản phẩm chính chưa hoàn thành phí không?
- Được đóng riêng phí bổ trợ hay phải đóng cùng nhóm phí?
- Việc bỏ bổ trợ cần yêu cầu thay đổi có hiệu lực từ khi nào?
- Nếu tiền chỉ đủ phần chính, có cho phép tách và điều kiện chấp thuận là gì?
- Một quyết định giảm quyền lợi có làm thay đổi số phải đóng của kỳ hiện tại hay chỉ kỳ tương lai?
- Quyền lợi miễn hoặc hỗ trợ đóng phí đã được chấp thuận có ảnh hưởng đến nghĩa vụ nào và từ mốc nào?
- Có thể nhận tiền nhưng phải chờ thẩm định, khôi phục hoặc một quyết định khác không?

Nếu câu trả lời chưa có, không được thay bằng một thuật toán “ưu tiên quyền lợi sức khỏe” hoặc “ưu tiên hợp đồng có phí cao”. Đây là quyết định sản phẩm và quyền của khách hàng, không phải tối ưu kỹ thuật.

### 6.2. Tách cảnh báo và quyền điều chuyển

Hệ thống có thể cảnh báo:

> Khoản tiền chỉ định cho hợp đồng B chưa đủ để hoàn thành nhóm phí tháng 12. Cần bổ sung 1.400.000 đồng theo phương án hiện tại. Việc duy trì từng quyền lợi sẽ được xác định theo điều kiện hợp đồng.

Cảnh báo đó không tạo quyền lấy 1.400.000 đồng từ hợp đồng A. Muốn điều chỉnh chỉ định, cần kiểm tra số tiền có thực sự còn tự do, hồ sơ hợp lệ và tác động đến A. Nếu A đã được ghi nhận thanh toán hoặc đã có giao dịch phụ thuộc, phải qua quy trình điều chỉnh, không sửa lại hàng số liệu trên màn hình.

### 6.3. Không coi ba loại số dư là một

| Số liệu | Dùng cho việc gì? | Không dùng trực tiếp cho việc gì? |
|---|---|---|
| Phí còn thiếu | Theo dõi mức hoàn thành nghĩa vụ đóng phí | Kết luận số tiền bồi thường còn được hưởng |
| Giá trị tài khoản hoặc giá trị hoàn lại | Xử lý theo cơ chế sản phẩm, có điều kiện và chi phí riêng | Tự động bù mọi phí thiếu mà không có căn cứ |
| Hạn mức quyền lợi còn lại | Kiểm soát mức chi trả theo quyền lợi và kỳ hạn mức | Thanh toán nghĩa vụ phí hoặc suy ra đã đóng phí |

Một hồ sơ yêu cầu bảo hiểm đã sử dụng hạn mức không được làm giảm khoản phí còn phải đóng, trừ một cơ chế riêng có căn cứ rõ ràng. Ngược lại, đóng thêm phí không tự tái lập hạn mức đã dùng hết trong năm.

## 7. Ví dụ hoàn chỉnh: một khoản thu cho hai hợp đồng nhưng chưa đủ cho tất cả

### 7.1. Dữ kiện và các quy tắc giả định đã được chấp thuận

Toàn bộ phần này là một ca học tập tổng hợp, không mô phỏng chính xác sản phẩm của doanh nghiệp trong phần tài liệu tham khảo.

Bà Mai là bên mua của hai hợp đồng A và B. Ông Nam được bảo hiểm trên A; con gái bà Mai được bảo hiểm trên B. Người thụ hưởng được lưu riêng trong từng hồ sơ. Em trai bà Mai là người chuyển tiền, không có quyền tự điều chỉnh chỉ định.

Tại thời điểm lập phương án ngày 12/12/2026:

- Hai hợp đồng được phép tiếp nhận phí theo quy trình kỳ tiếp theo, không đang chờ khôi phục.
- Khoản thu T01 đã được xác nhận thực nhận **7.400.000 đồng**, tiền VND.
- Có bằng chứng chỉ định hợp lệ của bà Mai: **6.400.000 đồng cho A** và **1.000.000 đồng cho B**.
- Trong mỗi hợp đồng, nhóm phí đến hạn cũ nhất được xử lý trước.
- Mỗi nhóm phí trong bảng phải đóng trọn cả sản phẩm chính và bổ trợ; không cho phép tự tách bỏ bổ trợ.
- Tiền không đủ nhóm tiếp theo được giữ chờ, có thể cộng với tiền nhận bổ sung cho cùng phạm vi sau khi được xác nhận.
- Không có lãi, phạt, chi phí giao dịch hoặc khoản điều chỉnh nào khác trong ca này.
- Tình trạng bảo hiểm và các mốc gia hạn đã được quản lý hợp đồng theo dõi riêng; bài toán không tự tính một mốc gia hạn mới từ ngày 12/12.

Bảng nghĩa vụ trước phân bổ:

| Hợp đồng | Nhóm phí | Ngày đến hạn | Phần chính | Bổ trợ | Tổng nhóm | Đã hoàn thành |
|---|---|---|---:|---:|---:|---:|
| A | A-11 | 01/11/2026 | 2.800.000 | 400.000 | 3.200.000 | 0 |
| A | A-12 | 01/12/2026 | 2.800.000 | 400.000 | 3.200.000 | 0 |
| B | B-12 | 05/12/2026 | 2.000.000 | 400.000 | 2.400.000 | 0 |

Đơn vị: đồng. Tổng nghĩa vụ đến hạn là **8.800.000 đồng**. Chênh lệch so với T01 là **1.400.000 đồng**, nhưng vẫn phải tuân thủ phạm vi chỉ định trước khi kết luận từng nhóm được hoàn thành.

### 7.2. Lập phương án cho A

Phần tiền được phép dùng cho A là 6.400.000 đồng.

| Thứ tự | Đích | Tiền trước bước | Phân bổ | Tiền sau bước | Kết quả |
|---:|---|---:|---:|---:|---|
| 1 | A-11 | 6.400.000 | 3.200.000 | 3.200.000 | Đủ cả nhóm tháng 11 |
| 2 | A-12 | 3.200.000 | 3.200.000 | 0 | Đủ cả nhóm tháng 12 |

Phân bổ thành phần để truy vết:

- T01 → A-11 → chính: 2.800.000 đồng; bổ trợ: 400.000 đồng.
- T01 → A-12 → chính: 2.800.000 đồng; bổ trợ: 400.000 đồng.

Các dòng thành phần là cách diễn giải cùng hai nhóm hoàn thành, không phải bốn khoản tiền bổ sung ngoài tổng 6.400.000 đồng.

**Kết luận được phép:** các nghĩa vụ A-11 và A-12 đã được tài trợ đủ trong phương án và, sau khi ghi nhận thành công, được đánh dấu hoàn thành theo mô hình này.

**Kết luận chưa được phép:** mọi quyền lợi của A đều chắc chắn được chi trả cho mọi sự kiện. Quy trình quản lý hợp đồng và giải quyết quyền lợi còn phải xét các điều kiện liên quan.

### 7.3. Lập phương án cho B

Phần tiền được phép dùng cho B là 1.000.000 đồng, trong khi B-12 cần 2.400.000 đồng.

```text
Tiền giữ chờ cho B:        1.000.000 đồng
Số cần để hoàn thành B-12: 2.400.000 đồng
Thiếu cần bổ sung:         1.400.000 đồng
Phân bổ hoàn thành B-12:           0 đồng
```

Trong quy tắc giả định, không có chuyện đánh dấu B-12 “đã đóng 41,67% nên còn bảo hiểm 41,67%”. Phần trăm tiền không tự chuyển thành tỷ lệ quyền lợi hay số ngày bảo hiểm.

Cũng không được lấy 1.000.000 đồng để đóng riêng một phần sản phẩm chính rồi thông báo bổ trợ còn hiệu lực. Đơn vị hoàn thành của ca này là cả nhóm 2.400.000 đồng.

### 7.4. Kết quả ghi nhận và kiểm tra tiền

Sau khi phương án được ghi nhận đúng một lần:

| Khoản mục | Số tiền |
|---|---:|
| T01 đã xác nhận | 7.400.000 |
| Phân bổ ròng cho A-11 | 3.200.000 |
| Phân bổ ròng cho A-12 | 3.200.000 |
| Phân bổ ròng hoàn thành B-12 | 0 |
| Giữ chờ có chỉ định cho B | 1.000.000 |
| Chưa phân loại | 0 |

Đối chiếu:

```text
7.400.000 = 3.200.000 + 3.200.000 + 1.000.000
```

Bảng trạng thái nghĩa vụ:

| Nhóm phí | Trạng thái hoàn thành | Khoản cần xử lý tiếp |
|---|---|---|
| A-11 | Đã hoàn thành | Bàn giao đánh giá hiệu lực nếu có tác động |
| A-12 | Đã hoàn thành | Không thu trùng nhóm này ở kênh khác |
| B-12 | Chưa hoàn thành | 1.000.000 giữ chờ; cần bổ sung 1.400.000 hoặc phương án hợp lệ khác |

### 7.5. Khoản bổ sung và kết quả mới

Ngày 13/12, khoản T02 **1.400.000 đồng** được xác nhận và có chỉ định hợp lệ cho B-12. Tiền giữ chờ T01 cho B chưa bị hoàn, chưa bị dùng và được phép cộng với T02.

Khi đó:

```text
T01 giữ chờ cho B      1.000.000
+ T02 nhận thêm cho B  1.400.000
= tài trợ B-12         2.400.000 đồng
```

Hai dòng nguồn được giữ riêng để truy vết, dù cùng hoàn thành một nhóm. Sau ghi nhận, B-12 hoàn thành, số dư chờ bằng 0. Toàn bộ hai khoản thu là **8.800.000 đồng**, bằng tổng phân bổ ròng **8.800.000 đồng**.

Không sửa T01 thành khoản thu 8.800.000 đồng, không xóa lịch sử tiền thiếu và không đổi ngày nhận T02 về ngày T01. Những thông tin đó có thể quan trọng khi đánh giá nghĩa vụ theo thời điểm.

### 7.6. Ba quyết định thiết kế phải giải thích được

**Quyết định 1: chặn điều chuyển tự động A → B.** Cùng bên mua vẫn phải tôn trọng phạm vi tiền. Điều này ngăn việc hoàn thành B nhưng vô tình làm A thiếu kỳ cũ sau một điều chỉnh không được chấp thuận.

**Quyết định 2: giữ nguyên nhóm chính và bổ trợ.** Đây là quy tắc giả định đã được nêu từ đầu, không do thuật toán tự chọn. Nếu sản phẩm thực tế cho phép tách, phải có phiên bản quy tắc khác và xác định rõ hậu quả cho từng thành phần.

**Quyết định 3: lưu nhiều nguồn tài trợ cho B-12.** Khi một nguồn bị đảo, hệ thống xác định được phần ảnh hưởng mà không đảo nhầm toàn bộ 2.400.000 đồng. Đồng thời, bộ phận khiếu nại nhìn được vì sao B-12 chưa hoàn thành tại thời điểm chỉ có T01.

### 7.7. Ba nhánh ngoại lệ độc lập của ca học tập

Không cộng các nhánh sau vào kết quả chính; mỗi nhánh bắt đầu lại từ trạng thái được nêu.

| Nhánh | Dữ kiện khác đi | Xử lý đúng trong mô hình | Kết quả không được làm |
|---|---|---|---|
| E1: thiếu chỉ định | T01 chỉ có nội dung “phí gia đình”, chưa có bằng chứng chia A/B | Giữ chờ làm rõ phạm vi theo quy trình, không tự chia 6,4/1,0 triệu | Dùng bảng phương án chính như thể khách đã đồng ý |
| E2: đảo T02 | B-12 đã hoàn thành bằng T01 và T02, sau đó T02 bị xác nhận đảo toàn bộ | Lập điều chỉnh nguồn 1.400.000, đánh giá lại nhóm B-12 và chuyển đánh giá tác động hợp đồng | Xóa T02 hoặc tự kết luận hồi tố toàn bộ B không có bảo hiểm |
| E3: thay đổi bổ trợ | Trước khi ghi nhận, nhận quyết định hợp lệ về bổ trợ B có hiệu lực và làm thay đổi nghĩa vụ B-12 | Hủy phương án cũ, dựng lại từ nghĩa vụ mới có phiên bản và bằng chứng | Tự giảm 400.000 chỉ từ một cuộc gọi chưa được chấp thuận |

## 8. Các ngoại lệ thường gặp ngoài ca chính

### 8.1. Tiền vừa đủ kỳ mới nhưng chưa đủ kỳ cũ

Giả sử trong một hợp đồng, kỳ cũ cần 3.000.000 đồng, kỳ mới cần 2.000.000 đồng và khách chuyển 2.000.000 đồng chỉ định kỳ mới.

Không thể chỉ so sánh `tiền >= kỳ mới` rồi hoàn thành kỳ mới. Phải xác định sản phẩm có cho phép vượt kỳ cũ hay không. Nếu không cho phép, đưa xung đột chỉ định ra xử lý. Nếu có, phải nêu rõ căn cứ và trạng thái kỳ cũ còn lại, không mô tả là đã “đóng đến kỳ mới” theo nghĩa mọi kỳ trước đã xong.

Chỉ số `paid_to_date` nếu dùng phải có định nghĩa rõ. “Ngày đến hạn mới nhất có một khoản phân bổ” không nhất thiết là “đã thanh toán liên tục đến ngày đó”.

### 8.2. Khoản tiền nhận sau khi quy trình khôi phục đã được mở

Một hợp đồng cần khôi phục có thể có nghĩa vụ, hồ sơ và điều kiện khác với hợp đồng đang tiếp nhận phí kỳ tiếp theo. Do đó, cùng một khoản tiền không được tự động chạy lại lịch thu cũ rồi đổi trạng thái hợp đồng.

Phân bổ cần nhận biết mã hồ sơ khôi phục, đích tiền và điều kiện tiếp nhận do quy trình liên quan cung cấp. Nếu yêu cầu không được chấp thuận, số tiền đã nhận phải được xử lý theo căn cứ tương ứng, không để treo vô thời hạn dưới tên “đã đóng phí”.

### 8.3. Có yêu cầu miễn hoặc hỗ trợ đóng phí

“Đã nộp yêu cầu” khác “đã được chấp thuận”. Khi có quyết định hợp lệ, cần xác định nghĩa vụ nào được điều chỉnh, khoảng thời gian áp dụng, phần nào do khách tự đóng và cách xử lý tiền đã nhận trước đó.

Không đơn giản xóa kỳ phí cũ. Nếu đã có phân bổ, cần liên kết điều chỉnh nghĩa vụ với điều chỉnh phân bổ hoặc phương án tiền dư, có kiểm soát phê duyệt và thông báo.

### 8.4. Đóng trước khi nghĩa vụ mới phát sinh

Tiền nhận dư sau các nhóm đến hạn không mặc nhiên là phí kỳ tương lai. Có sản phẩm cho phép giữ chờ hoặc đóng trước; có loại phí đóng thêm có điều kiện riêng.

Đặc tả phải nêu đích của tiền dư, cách hiển thị, quyền yêu cầu hoàn, điều kiện sử dụng tiếp và khả năng thay đổi số phí ở kỳ sau. Không tự bảo đảm một số tiền hôm nay sẽ luôn đủ mọi nghĩa vụ tương lai chưa được xác định.

### 8.5. Đổi định kỳ hoặc điều chỉnh phí giữa hai lần chạy

Một phương án được lập trên lịch phí quý không nên được ghi nhận sau khi lịch hợp lệ đã đổi sang năm mà không kiểm tra lại. Tại thời điểm ghi nhận, phải xác minh phiên bản nghĩa vụ và số dư chưa thay đổi.

Nếu có thay đổi, trả phương án về trạng thái cần tính lại. Việc tính lại không được làm mất thông tin khách đã xem, lý do khác biệt hoặc căn cứ phê duyệt cần có cho phương án mới.

### 8.6. Hai kênh cùng hoàn thành một kỳ

Kênh A và kênh B có thể đồng thời đọc thấy một nghĩa vụ chưa hoàn thành. Nếu cả hai ghi nhận, tổng phân bổ có thể vượt nghĩa vụ dù từng phương án riêng lẻ đều hợp lệ.

Yêu cầu nghiệp vụ là: một đơn vị nghĩa vụ không được hoàn thành hai lần từ cùng một trạng thái số dư. Khi trạng thái đã thay đổi, lượt còn lại phải kiểm tra lại và đưa tiền dư về đúng loại xử lý. Không được coi tiền dư là doanh thu bổ sung hoặc tự chuyển kỳ tiếp nếu chưa được phép.

Thông báo nhận trùng từ cùng một giao dịch cũng không được tạo thêm khoản thu. Cần phân biệt **lặp thông báo của một khoản thu** và **hai khoản thu thực sự khác nhau cho cùng kỳ phí**.

### 8.7. Chênh lệch tiền tệ và phí chuyển khoản

Trong một phạm vi phân bổ, tất cả số tiền phải có đơn vị rõ ràng. Nếu có ngoại tệ, tỷ giá, thời điểm quy đổi, phí và thẩm quyền phải được quy định riêng; không so sánh hai con số chỉ vì chúng cùng hiển thị trên một màn hình.

Nếu người trả chịu phí chuyển khoản và tiền thực nhận thiếu, phải xử lý số thực nhận theo căn cứ. Nếu doanh nghiệp chịu phí, mô hình phải có giao dịch chi phí tương ứng thay vì âm thầm giảm phần tài trợ nghĩa vụ.

## 9. Bàn giao từ thu phí đến đánh giá hiệu lực và giải quyết quyền lợi

### 9.1. Gói dữ liệu bàn giao tối thiểu

Với một nhóm phí vừa hoàn thành hoặc bị điều chỉnh, bộ phận nhận cần đủ dữ kiện để không phải suy lại từ số dư hiện tại:

| Nhóm thông tin | Nội dung cần bàn giao |
|---|---|
| Đối tượng | Hợp đồng, bên mua, người được bảo hiểm, thành phần quyền lợi liên quan |
| Nghĩa vụ | Mã nhóm và dòng phí, kỳ, số tiền trước và sau xử lý |
| Căn cứ | Phiên bản sản phẩm, lịch phí, quy tắc phân bổ, chỉ định và phê duyệt liên quan |
| Nguồn tiền | Mã khoản thu, số tiền được dùng, thời điểm và bằng chứng được công nhận |
| Thay đổi | Phân bổ mới, dòng đảo, tiền giữ chờ, số thiếu và lý do |
| Thời gian | Mốc nghiệp vụ, mốc ghi nhận, ngày đến hạn và mốc cần đánh giá |
| Theo dõi | Bộ phận nhận, trạng thái xử lý, ngoại lệ còn mở, thông báo đã gửi |

Không cần đưa toàn bộ thông tin nhạy cảm của người được bảo hiểm vào mọi sự kiện phân bổ. Chỉ gửi trường cần thiết theo chức năng, phân quyền và mục đích xử lý.

### 9.2. Khi có sự kiện bảo hiểm

Phân bổ phí là một đầu vào, không phải quyết định chấp thuận hay từ chối quyền lợi. Khi xử lý sự kiện, phải dùng phiên bản hợp đồng và các thay đổi có hiệu lực **tại ngày xảy ra sự kiện**, không dùng bản mới nhất chỉ vì dễ truy vấn.

Ví dụ: có phụ lục tăng quyền lợi có hiệu lực ngày 15/12, nhưng sự kiện xảy ra ngày 10/12. Việc tiền được phân bổ ngày 16/12 không làm quyền lợi tăng thêm trở thành căn cứ cho sự kiện ngày 10/12. Cần đối chiếu đúng thời điểm, điều kiện và quyết định có liên quan.

Hồ sơ yêu cầu còn phải được kiểm tra riêng về:

- Người và quyền lợi được yêu cầu, sự kiện, phạm vi và loại trừ áp dụng.
- Hồ sơ bổ sung là tài liệu của yêu cầu đang có hay một yêu cầu mới thực sự.
- Yêu cầu trùng hoặc cùng một khoản chi phí đã được ghi nhận ở hồ sơ khác.
- Mức khấu trừ, giới hạn và hạn mức còn lại đúng theo cấu trúc sản phẩm.
- Nhiều hồ sơ cùng sử dụng một hạn mức: số đã chi, số đang được giữ hoặc duyệt theo quy trình, và cách tránh sử dụng vượt mức.

Việc thu đủ phí không đặt lại hạn mức; việc đảo phân bổ cũng không được tự động xóa quyết định chi trả đã có. Những tác động đó phải đi qua quy trình đánh giá và thẩm quyền riêng, có lịch sử điều chỉnh.

### 9.3. Thông báo phân bổ phải nói đủ nhưng không hứa quá mức

Một thông báo phù hợp với ca T01 có thể là:

> Đã ghi nhận khoản tiền 7.400.000 đồng. Theo chỉ định đã xác nhận, 6.400.000 đồng được dùng để hoàn thành các nhóm phí A-11 và A-12; 1.000.000 đồng đang được giữ chờ cho hợp đồng B. Nhóm phí B-12 còn cần bổ sung 1.400.000 đồng theo phương án hiện tại. Thông tin tình trạng hợp đồng và từng quyền lợi được xác định theo điều kiện áp dụng và thông báo của bộ phận quản lý hợp đồng.

Mẫu trên là nội dung học tập. Khi triển khai, mã hợp đồng cần được che phù hợp, chỉ gửi đến người có quyền nhận, bổ sung kênh hỏi đáp và các mốc cần hành động đã được xác minh. Không gửi cảnh báo quyền lợi cho người chuyển tiền bên thứ ba chỉ vì họ là nguồn chuyển khoản.

## 10. Quy tắc nghiệp vụ và tiêu chí nghiệm thu

Bảng sau tiếp tục dùng quy tắc giả định của bài, không thay thế đặc tả một sản phẩm thực tế.

| Mã | Điều kiện kiểm thử | Kết quả phải quan sát được |
|---|---|---|
| AC-01 | Khoản thu mới chỉ có lệnh chuyển, chưa đủ điều kiện xác nhận | Không tạo phân bổ đã ghi nhận; hiển thị lý do và tác vụ xác minh |
| AC-02 | T01 có chỉ định A 6.400.000 và B 1.000.000, hợp lệ | Giới hạn tiền từng phạm vi đúng như chỉ định; không dùng toàn bộ T01 cho A |
| AC-03 | A-11 và A-12 cùng đủ điều kiện, tiền A 6.400.000 | Hoàn thành A-11 trước A-12; lưu cùng phiên bản quy tắc |
| AC-04 | B có 1.000.000, B-12 yêu cầu trọn 2.400.000 | B-12 chưa hoàn thành; giữ chờ 1.000.000 và hiển thị thiếu 1.400.000 |
| AC-05 | Có tiền thừa ở A nhưng không có căn cứ điều chuyển sang B | Không tự chuyển tiền; hướng dẫn xử lý chỉ định theo quy trình |
| AC-06 | Khách chỉ định kỳ mới nhưng quy tắc không cho vượt kỳ cũ | Tạo ngoại lệ xung đột; không âm thầm ghi nhận khác chỉ định |
| AC-07 | Khoản T02 1.400.000 hợp lệ và tiền chờ B còn khả dụng | Hoàn thành B-12 bằng hai nguồn; giữ liên kết T01 và T02; số dư chờ về 0 |
| AC-08 | Cùng thông báo T01 được gửi lại | Không tăng tổng tiền nhận và không tạo dòng phân bổ thứ hai |
| AC-09 | Hai khoản thu khác nhau cùng tranh chấp phần nghĩa vụ còn thiếu | Chỉ ghi nhận trên số dư còn hợp lệ; lượt sau tính lại và xử lý tiền dư đúng quy tắc |
| AC-10 | Lịch phí bị thay thế sau khi lập phương án nhưng trước ghi nhận | Chặn ghi nhận phương án cũ; yêu cầu dựng lại trên phiên bản mới |
| AC-11 | T02 bị đảo sau khi B-12 hoàn thành | Tạo dòng điều chỉnh liên kết nguồn; chuyển đánh giá tác động, không xóa lịch sử |
| AC-12 | Có sự kiện trước ngày phụ lục tăng quyền lợi có hiệu lực | Bàn giao phiên bản tại ngày sự kiện; không lấy phụ lục mới làm căn cứ mặc định |

Với mỗi tiêu chí cần có bằng chứng ở cả sổ khoản thu, sổ nghĩa vụ và lịch sử phân bổ. Kiểm thử chỉ nhìn thông báo “thành công” chưa đủ chứng minh bảo toàn tiền hoặc không thu trùng.

Các tổng kiểm soát nên theo dõi gồm: tổng tiền đã nhận nhưng chưa rõ đích, tiền thiếu đang giữ chờ theo độ tuổi xử lý, ngoại lệ xung đột chỉ định, phân bổ bị đảo và số phương án phải tính lại. Các chỉ số này dùng để phát hiện công việc còn tồn, không làm áp lực để nhân viên tự phân bổ cho hết số dư bằng mọi giá.

## 11. Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả trong nghiệp vụ bảo hiểm | Cách sửa |
|---|---|---|
| Chỉ ghi “FIFO” mà không định nghĩa phạm vi | Có thể trừ tiền cho hợp đồng không được chỉ định | Nêu rõ phạm vi, điều kiện vào, khóa xếp thứ tự và điểm dừng |
| Ưu tiên theo ngày tạo bản ghi | Kỳ nhập bù bị xếp sau kỳ mới | Dùng ngày đến hạn đã xác minh và lưu phiên bản lịch phí |
| Lấy tên người chuyển làm bên mua | Áp chỉ định của người không có thẩm quyền | Tách người trả, bên mua và hồ sơ được ủy quyền |
| Đánh dấu cả kỳ hoàn thành khi chỉ đủ phần chính | Hiển thị sai tình trạng nhóm có bổ trợ | Xác định đơn vị hoàn thành và phụ thuộc theo sản phẩm |
| Tự chia tiền theo tỷ lệ phí của các quyền lợi | Tạo nhiều phần thiếu nhưng báo “đã đóng” | Chỉ chia khi có quy tắc hợp lệ; giải thích trạng thái từng đơn vị |
| Ưu tiên quyền lợi “quan trọng” do nhân viên tự chọn | Vượt phạm vi quyết định và có thể làm mất tính nhất quán hợp đồng | Tách cảnh báo, phương án và xác nhận có thẩm quyền |
| Dùng giá trị hoàn lại như tiền tự do | Bỏ qua điều kiện và đồng ý cần thiết | Chuyển sang nghiệp vụ riêng có căn cứ, không tự bù |
| Nhận khoản bổ sung rồi sửa số tiền khoản cũ | Mất lịch sử nguồn tiền và thời điểm hoàn thành | Giữ riêng từng khoản thu, liên kết nhiều nguồn vào nghĩa vụ |
| Nhận tiền là khôi phục ngay | Gán sai tình trạng bảo hiểm | Nhận biết hồ sơ khôi phục và bàn giao đánh giá riêng |
| Đảo giao dịch bằng cách xóa bản ghi | Không giải thích được trạng thái đã thông báo trước đó | Dùng dòng điều chỉnh liên kết, giữ lịch sử và đánh giá tác động |
| Thu đủ phí thì đặt lại hạn mức quyền lợi | Chi trả vượt giới hạn hoặc xử lý sai hồ sơ trùng | Tách sổ phí và sổ sử dụng hạn mức; đối chiếu đúng kỳ |
| Dùng phiên bản hợp đồng mới nhất cho mọi sự kiện | Áp sai quyền lợi hoặc mức khấu trừ quá khứ | Truy xuất phiên bản có hiệu lực tại ngày sự kiện |

## 12. Bài thực hành

Mỗi bài dưới đây độc lập. Các số tiền là đồng và các điều kiện nêu trong đề là giả định học tập.

### Bài 1. Kỳ cũ trước nhưng tiền chỉ đủ một kỳ

Một hợp đồng có hai nhóm phí phải đóng trọn: G1 đến hạn 01/10 cần 2.500.000; G2 đến hạn 01/11 cần 2.500.000. Khoản thu xác nhận 4.000.000 được chỉ định hợp lệ cho hợp đồng, áp dụng kỳ cũ trước và giữ chờ phần thiếu.

Hãy tính phân bổ, số chờ và số cần bổ sung. Có được đánh dấu đã đóng liên tục đến G2 không?

<details>
<summary>Đáp án và lập luận</summary>

G1 nhận 2.500.000 và hoàn thành. Còn 1.500.000 giữ chờ cho phạm vi hợp đồng; G2 chưa hoàn thành và cần bổ sung 1.000.000. Đối chiếu 4.000.000 = 2.500.000 + 1.500.000. Không đánh dấu đã hoàn thành G2, cũng không hiển thị “đóng đủ đến tháng 11”. Nhận tiền một phần không tự làm thay đổi thời hạn hoặc phạm vi bảo hiểm.

</details>

### Bài 2. Cùng bên mua không phải cùng quyền sử dụng tiền

Hợp đồng X cần 3.000.000, hợp đồng Y cần 1.800.000. Cả hai cùng bên mua. Khoản thu 3.500.000 có chỉ định duy nhất cho X. X được phép hoàn thành nghĩa vụ và giữ chờ tiền dư, chưa có căn cứ sử dụng cho Y.

Hãy xác định trạng thái từng số tiền. Nhân viên muốn chuyển 500.000 dư sang Y để “giảm thiếu” thì cần làm gì?

<details>
<summary>Đáp án và lập luận</summary>

Phân bổ X 3.000.000; giữ chờ 500.000 trong phạm vi X. Y vẫn còn nghĩa vụ 1.800.000 và chưa có nguồn tiền hợp lệ từ khoản này. Nhân viên không tự chuyển. Cần kiểm tra quy tắc cho phép, hồ sơ điều chỉnh chỉ định và thẩm quyền; nếu chấp thuận, tạo giao dịch điều chỉnh có truy vết. Chuyển 500.000 cũng chưa đủ Y và không được gọi là đã duy trì Y.

</details>

### Bài 3. Sản phẩm chính và bổ trợ là một nhóm

Một nhóm phí cần 2.100.000 cho sản phẩm chính và 300.000 cho bổ trợ. Quy tắc yêu cầu đóng cả nhóm. Đã nhận 2.100.000; khách nhắn “đóng phần chính trước”, nhưng chưa có quyết định thay đổi hợp đồng hoặc cơ chế tách được phép.

Hệ thống nên ghi nhận thế nào? Cần bổ sung bao nhiêu để hoàn thành nhóm theo quy tắc hiện tại?

<details>
<summary>Đáp án và lập luận</summary>

Đã nhận tiền nhưng chưa hoàn thành nhóm. Giữ chờ hoặc xử lý xung đột chỉ định theo quy trình; không tự đánh dấu sản phẩm chính được thanh toán độc lập và không tự bỏ bổ trợ. Nhóm cần tổng 2.400.000 nên thiếu 300.000. Nếu có yêu cầu thay đổi quyền lợi, phải xác minh điều kiện, phê duyệt, ngày có hiệu lực và tác động đến kỳ hiện tại trước khi tính lại.

</details>

### Bài 4. Một nguồn bị đảo sau khi nhóm đã hoàn thành

Một nhóm 3.600.000 đã hoàn thành bằng khoản R1 là 2.000.000 và R2 là 1.600.000. Sau đó R2 bị xác nhận đảo toàn bộ. Quy tắc cho phép giữ chờ nguồn còn lại nếu nhóm không đủ; chưa có nguồn bù, chưa có hoàn tiền và chưa có quyết định hiệu lực mới.

Hãy nêu số tiền ròng, cách bảo toàn lịch sử và việc cần bàn giao.

<details>
<summary>Đáp án và lập luận</summary>

Tiền nhận ròng còn 2.000.000. Cần tạo điều chỉnh liên kết R2 và phần phân bổ tương ứng; theo mô hình đóng trọn, điều chỉnh trạng thái hoàn thành nhóm và đưa 2.000.000 còn lại về cách ghi nhận tiền chờ hợp lệ, không giữ đồng thời 2.000.000 ở cả phân bổ hoàn thành và số chờ. Nhóm cần bổ sung 1.600.000. Giữ toàn bộ lịch sử R1, R2 và quyết định ban đầu; bàn giao quản lý hợp đồng để đánh giá tác động, không tự tuyên bố mọi bảo hiểm trước đó bị hủy hồi tố.

</details>

### Bài 5. Không dùng phiên bản mới để xử lý sự kiện cũ

Nghĩa vụ phí đã hoàn thành hợp lệ. Một quyền lợi có phụ lục tăng hạn mức từ ngày 20/12. Có hai hồ sơ liên quan cùng hạn mức năm: hồ sơ H1 về sự kiện ngày 18/12 và H2 bổ sung chứng từ cho chính sự kiện đó, gửi ngày 22/12. Chưa có dữ liệu xác nhận H2 là yêu cầu mới độc lập.

Hãy nêu ba kiểm tra trước khi tính số còn được chi trả. Việc phí đã hoàn thành giải quyết được những câu hỏi nào và chưa giải quyết được những câu hỏi nào?

<details>
<summary>Đáp án và lập luận</summary>

Cần truy xuất phiên bản có hiệu lực ngày 18/12, không tự áp hạn mức tăng ngày 20/12; xác định H2 là tài liệu bổ sung của H1 hay yêu cầu độc lập để tránh lập trùng; đối chiếu số đã chi và các xử lý đang sử dụng cùng hạn mức theo đúng quy trình. Phí hoàn thành cung cấp bằng chứng về nghĩa vụ phí nhưng không tự xác nhận phạm vi, loại trừ, mức khấu trừ, tính hợp lệ của chứng từ hoặc hạn mức còn lại. Chưa đủ dữ kiện để đưa ra một số tiền chi trả cụ thể.

</details>

## 13. Câu hỏi tự kiểm tra

1. Vì sao phải lọc phạm vi và điều kiện trước khi xếp kỳ cũ trước?
2. “Đã nhận 40% phí” có đồng nghĩa “được bảo hiểm 40%” không?
3. Cần những dữ kiện nào để sử dụng một khoản tiền cho nhiều hợp đồng?
4. Khi chỉ định của khách mâu thuẫn với quy tắc sản phẩm, có được âm thầm chọn một bên không?
5. Vì sao phải lưu nguồn T01 và T02 riêng khi cùng hoàn thành một nhóm?
6. Một phương án đúng lúc lập có thể không còn đúng lúc ghi nhận trong trường hợp nào?
7. Đảo khoản thu có cho phép xóa quyết định phân bổ cũ và tự sửa lịch sử bảo hiểm không?
8. Vì sao sổ phí và sổ hạn mức quyền lợi phải được phân biệt?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Thứ tự chỉ có ý nghĩa giữa các đích được phép; xếp trước khi lọc có thể sử dụng tiền sai hợp đồng hoặc sai loại nghiệp vụ.
2. Không. Điều kiện hiệu lực và đơn vị hoàn thành được xác định theo sản phẩm, không suy theo tỷ lệ tiền.
3. Cần xác định nguồn tiền khả dụng, người có thẩm quyền chỉ định, hợp đồng đích, cách chia, bằng chứng xác nhận và điều kiện cho phép.
4. Không. Phải ghi nhận xung đột, giải thích phương án hợp lệ và xử lý theo cơ chế được phép.
5. Để đối chiếu thời điểm, nguồn tiền và điều chỉnh đúng phạm vi nếu một nguồn bị đảo hoặc tranh chấp.
6. Khi lịch phí, trạng thái hợp đồng, số dư nghĩa vụ, khoản thu hoặc chỉ định thay đổi; một kênh khác cũng có thể đã hoàn thành cùng nhóm.
7. Không. Phải tạo điều chỉnh có liên kết, giữ lịch sử và chuyển quy trình có thẩm quyền đánh giá tác động đến bảo hiểm.
8. Một sổ phản ánh nghĩa vụ đóng phí; sổ còn lại phản ánh sử dụng quyền lợi theo phạm vi và kỳ hạn mức. Đóng phí không tự đặt lại phần quyền lợi đã dùng.

</details>

## 14. Checklist nghiệm thu

- [ ] Đã xác định đúng sản phẩm, phiên bản và phạm vi nghiệp vụ.
- [ ] Đã tách bên mua, người được bảo hiểm, người thụ hưởng và người chuyển tiền.
- [ ] Đã quy định bằng chứng xác nhận tiền và số tiền khả dụng.
- [ ] Đã xác định người có quyền chỉ định và hồ sơ ủy quyền cần thiết.
- [ ] Đã xác định phạm vi một hoặc nhiều hợp đồng được phép sử dụng tiền.
- [ ] Đã định nghĩa đơn vị hoàn thành nghĩa vụ và nhóm phí liên quan.
- [ ] Đã mô tả phụ thuộc sản phẩm chính, bổ trợ và các điều kiện duy trì.
- [ ] Đã quy định cách giải quyết xung đột giữa chỉ định và quy tắc sản phẩm.
- [ ] Đã lọc nghĩa vụ đủ điều kiện trước khi sắp thứ tự.
- [ ] Đã nêu khóa xếp thứ tự và cách xử lý đồng hạng.
- [ ] Đã tách khoản thu, phương án, phân bổ, nghĩa vụ và hiệu lực.
- [ ] Đã có cách giữ chờ, tích lũy hoặc xử lý tiền thiếu phù hợp từng sản phẩm.
- [ ] Đã mô tả tiền dư, đóng trước, đóng thêm và giới hạn tự động hóa.
- [ ] Đã kiểm soát khoản thu trùng, thông báo lặp và ghi nhận đồng thời.
- [ ] Đã kiểm tra phiên bản dữ liệu ngay trước khi ghi nhận.
- [ ] Đã có phương trình bảo toàn tiền và quy tắc điều chỉnh không xóa lịch sử.
- [ ] Đã bàn giao đánh giá hiệu lực, khôi phục hoặc thay đổi quyền lợi qua quy trình riêng.
- [ ] Đã dùng phiên bản tại ngày sự kiện và tách kiểm tra hồ sơ trùng, hạn mức dùng chung.
- [ ] Đã có thông báo số đã nhận, số đã dùng, số chờ và việc khách cần làm tiếp.
- [ ] Đã xác định người xử lý ngoại lệ, bằng chứng nghiệm thu và quyền truy cập dữ liệu.

## 15. Kết luận

Một quy tắc phân bổ tốt không bắt đầu bằng câu “trừ kỳ cũ nhất”. Nó bắt đầu bằng việc xác định tiền được phép dùng vào đâu, nghĩa vụ nào hợp lệ và đơn vị nào phải hoàn thành để chuyển tiếp đánh giá bảo hiểm. Kỳ cũ trước chỉ được thực hiện bên trong phạm vi đó.

Khi thiếu tiền, đầu ra đáng tin cậy không phải cố làm mọi hợp đồng có trạng thái xanh, mà là một kết quả có thể giải thích: đã nhận bao nhiêu, đã hoàn thành nhóm nào, đang giữ chờ cho ai, còn thiếu bao nhiêu và quy trình nào phải đánh giá quyền lợi tiếp theo.

## 16. Tài liệu tham khảo

1. [Văn phòng Quốc hội, Luật Kinh doanh bảo hiểm, Văn bản hợp nhất 31/VBHN-VPQH ngày 13/03/2026, Điều 37](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf#page=21). Dùng để đối chiếu phạm vi đóng phí nhiều lần, gia hạn, khôi phục và giới hạn liên quan; không suy ra một thuật toán phân bổ chung cho mọi sản phẩm.
2. [Bảo Việt Nhân thọ, Quy tắc, Điều khoản An Tâm Hoạch Định, Điều 19](https://www.baovietnhantho.com.vn/storage/9e2ed752-4ea8-4c12-a62b-1433282e585c/Dieukhoan_CUVL06---AN-TAM-HOACH-DINH-%28gui-small%29.pdf). Ví dụ tài liệu sản phẩm gốc về phân biệt phí cơ bản, phí đóng thêm và cơ chế phân bổ; chỉ áp dụng trong phạm vi điều khoản của chính sản phẩm.
3. [Bảo Việt Nhân thọ, mẫu YCKH-04, Thay đổi điều kiện đóng phí, phần hướng dẫn mục 3](https://www.baovietnhantho.com.vn/storage/9143d3db-266d-4005-aa37-5ef22c557a13/YCKH-04-Thay-doi-dieu-kien-dong-phi.pdf#page=2). Tra cứu ví dụ điều kiện phí định kỳ còn thiếu khi đăng ký phí đóng thêm và yêu cầu tư vấn về phân bổ; cần xác minh phiên bản biểu mẫu áp dụng cho hồ sơ thực tế.

Nguồn được đối chiếu cho bài học ngày 17/12/2026. Khi áp dụng thực tế, cần xác minh văn bản hiện hành, đúng phiên bản hợp đồng và các phụ lục có liên quan. Mọi số tiền, mã và quy tắc giả định trong bài không phải bảng phí hoặc cam kết quyền lợi của các nguồn tham khảo.
