# Đối soát tiền đại lý đã thu nhưng chưa chuyển doanh nghiệp

> **Trọng tâm nghiệp vụ:** Đối soát khoản phí qua đại lý phải trả lời riêng ba câu hỏi: khách hàng đã thực hiện nghĩa vụ nào, đại lý còn phải chuyển nộp bao nhiêu và doanh nghiệp thực nhận dòng tiền nào. Một chênh lệch chuyển nộp cần được xử lý đến cùng, nhưng không được biến thành kết luận tự động rằng khách hàng chưa đóng phí hoặc sự kiện bảo hiểm không được bảo vệ.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt khoản khách giao đại lý, nghĩa vụ chuyển nộp của đại lý, tiền vào doanh nghiệp và phân bổ phí trên hợp đồng.
2. Xác định phạm vi ủy quyền và bằng chứng cần thiết tại thời điểm thu, thay vì chỉ kiểm tra trạng thái đại lý hiện tại.
3. Thiết kế đối soát ba phía giữa chứng từ thu, bảng kê chuyển nộp và giao dịch thực nhận.
4. Tính đúng tiền còn phải chuyển theo từng khoản thu, kể cả chuyển gộp, chuyển thiếu hoặc chưa xác định được nguồn.
5. Tách luồng bảo vệ quyền lợi khách hàng khỏi luồng thu hồi, tra soát và xử lý vi phạm đại lý.
6. Đặc tả việc nhận chứng từ bổ sung, chống ghi nhận trùng và điều chỉnh kết quả mà vẫn giữ lịch sử.
7. Viết tiêu chí nghiệm thu có thể kiểm tra bằng một bộ dữ kiện tiền và thời gian đầy đủ.

## 1. Phạm vi và ranh giới bài học

Bài học thuộc nghiệp vụ **đối soát và phân bổ phí bảo hiểm**, tập trung vào tình huống có thông tin cho thấy đại lý đã nhận tiền từ khách nhưng doanh nghiệp chưa xác nhận đủ tiền chuyển về. Đây có thể là lệch thời điểm, thiếu bảng kê, sai tham chiếu, chuyển thiếu, tranh chấp về việc thu hoặc vi phạm của đại lý. Nhãn “chưa chuyển” ban đầu là một giả thuyết đối soát, chưa phải kết luận về hành vi chiếm dụng.

Đầu vào thường đến từ một trong ba phía: khách phản ánh đã đóng, đại lý gửi danh sách đã thu, hoặc bộ phận quản lý hợp đồng phát hiện một kỳ phí chưa được ghi nhận. Đầu ra cần có hai kết luận độc lập nhưng liên kết: **kết luận xử lý nghĩa vụ của khách** và **kết luận chênh lệch chuyển nộp của đại lý**. Nếu còn chưa đủ chứng cứ, đầu ra phải chỉ rõ điều gì đang chờ, ai chịu trách nhiệm và ảnh hưởng nào cần được người có thẩm quyền xem xét.

Bài không hướng dẫn định khoản kế toán, ấn định thời hạn chuyển nộp chung cho mọi doanh nghiệp hay xây dựng một quy trình xử lý tố giác. Các mã trạng thái, ngưỡng cảnh báo, thời hạn nội bộ, sản phẩm và dữ kiện dưới đây là **đề xuất thiết kế hoặc giả lập học tập**, không phải thời hạn pháp luật mặc định. Khi triển khai phải đối chiếu pháp luật áp dụng, hợp đồng bảo hiểm, hợp đồng đại lý và quy trình được phê duyệt.

Cần tránh hai cực đoan. Cực đoan thứ nhất là cứ khách có ảnh chuyển tiền thì tự động ghi hoàn tất mọi kỳ phí. Cực đoan thứ hai là cứ tài khoản doanh nghiệp chưa có tiền thì coi khách chưa thực hiện nghĩa vụ. Phân tích đúng cần xác minh mối liên hệ giữa người nhận, phạm vi được phép thu, khoản tiền thực giao, chứng từ và hợp đồng cụ thể.

## 2. Cơ sở nghiệp vụ: trách nhiệm không dừng ở sao kê ngân hàng

### 2.1. Điểm pháp lý cần đưa vào đặc tả

Luật Kinh doanh bảo hiểm, hợp nhất tại **31/VBHN-VPQH ngày 13/03/2026**, quy định hoạt động thu phí thuộc hoạt động đại lý theo ủy quyền. Điều 128 khoản 2 điểm g đề cập trách nhiệm của doanh nghiệp đối với nghĩa vụ hợp đồng do đại lý thu xếp, kể cả trường hợp vi phạm của đại lý làm thiệt hại quyền lợi hợp pháp của khách. Điều 129 khoản 2 điểm g quy định nghĩa vụ bồi hoàn tương ứng của đại lý. Vì vậy, việc doanh nghiệp chưa nhận đủ tiền cần được xem xét cùng quan hệ đại lý và hồ sơ hợp đồng, không dùng như căn cứ duy nhất để đẩy toàn bộ hậu quả cho khách. [Luật Kinh doanh bảo hiểm, Điều 128–129](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf#page=70).

Bộ Tài chính cũng đã trả lời một phản ánh liên quan đến tiền phí qua đại lý bằng việc dẫn các quy định về ủy quyền, quản lý đại lý và trách nhiệm thực hiện hợp đồng; cơ quan này không kết luận thay doanh nghiệp cho toàn bộ tình tiết của vụ việc. Bài học vận hành rút ra là phải mở đường xác minh và xử lý quyền lợi, thay vì chỉ yêu cầu khách nộp lại rồi mới xem xét. [Trả lời chính thức của Bộ Tài chính](https://portal.mof.gov.vn/hoidapcstc/home/cthoidap/163064).

### 2.2. Cách chuyển thành câu hỏi phân tích

BA cần làm rõ với pháp chế và chủ nghiệp vụ ít nhất sáu điểm:

- Cá nhân hoặc tổ chức nhận tiền có quan hệ đại lý nào, với doanh nghiệp nào, tại lúc nhận?
- Phạm vi ủy quyền có bao gồm thu loại phí, sản phẩm, kênh và khu vực đang xét không?
- Người thực tế thu có phải người được phép thực hiện hoạt động trong tổ chức đại lý không?
- Bằng chứng nào đủ để xác nhận việc giao nhận, và ai có quyền kết luận khi chứng cứ mâu thuẫn?
- Quyết định xác nhận nghĩa vụ khách hàng được ghi vào kỳ phí nào, với ngày nghiệp vụ nào?
- Khi đang chờ kết luận, nhắc phí, thay đổi trạng thái hợp đồng hoặc hồ sơ quyền lợi đang có sẽ được rà soát ra sao?

Các câu hỏi trên phải có câu trả lời theo sản phẩm và tình huống. Không thay chúng bằng một cờ chung “đại lý hợp lệ” lấy từ danh sách hiện tại. Người đã ngừng hoạt động hôm nay vẫn có thể đã có ủy quyền tại ngày thu trước đó; ngược lại, một đại lý còn hoạt động không đồng nghĩa mọi khoản nhận vào tài khoản của người đó đều thuộc phạm vi được phép thu.

## 3. Tách đúng chủ thể và bốn lớp ghi nhận

### 3.1. Ai là ai trong khoản phí qua đại lý?

| Chủ thể | Vai trò cần xác minh | Điều không được suy diễn |
|---|---|---|
| Bên mua bảo hiểm | Chủ thể có nghĩa vụ đóng phí theo hợp đồng | Luôn là người trực tiếp chuyển tiền |
| Người nộp tiền thực tế | Người giao tiền hoặc ra lệnh chuyển | Được tự thay đổi quyền lợi, người thụ hưởng hoặc nơi hoàn tiền |
| Người được bảo hiểm | Người có đối tượng rủi ro được bảo vệ | Đương nhiên được nhận mọi thông tin tài chính của bên mua |
| Người thụ hưởng | Người nhận quyền lợi theo căn cứ áp dụng | Là chủ khoản phí hoặc được quyết định phân bổ tiền |
| Đại lý tổ chức/cá nhân | Bên nhận ủy quyền và có nghĩa vụ chuyển nộp tương ứng | Có quyền tự giữ lại phí làm hoa hồng |
| Nhân viên trực tiếp thu | Cá nhân thực hiện giao nhận thực tế | Đồng nhất với pháp nhân chịu nghĩa vụ chuyển nộp |
| Doanh nghiệp bảo hiểm | Quản lý hợp đồng, tiền nhận và trách nhiệm với khách | Chỉ cần kiểm tra một tài khoản ngân hàng là đủ kết luận |

Một khoản tiền có thể được người thân nộp thay bên mua qua nhân viên của tổ chức đại lý. Khi đó, hồ sơ cần giữ cả người nộp, bên mua, nhân viên thu và tổ chức đại lý chịu trách nhiệm. Nếu chỉ lưu tên người đang phục vụ hợp đồng, việc điều chuyển đại lý sau này có thể làm mất dấu người thu ban đầu.

### 3.2. Bốn lớp có thể tiến triển khác nhau

| Lớp | Câu hỏi | Ví dụ trạng thái đề xuất |
|---|---|---|
| Giao nhận khách–đại lý | Đã giao tiền thật, bao nhiêu, lúc nào, cho ai? | Khai báo; chờ chứng cứ; xác nhận; tranh chấp |
| Nghĩa vụ phí trên hợp đồng | Khoản giao nhận được công nhận cho nghĩa vụ nào? | Chờ quyết định; được công nhận một phần; được công nhận đủ |
| Chuyển nộp đại lý–doanh nghiệp | Đại lý đã chuyển đủ phần phải chuyển chưa? | Chưa đến hạn; còn phải chuyển; quá hạn; hoàn tất |
| Dòng tiền thực nhận | Tiền vào tài khoản/quỹ doanh nghiệp nào, đã đối soát chưa? | Chờ ngân hàng; đã nhận chưa gắn; đã gắn; bị đảo |

Tên trạng thái không quan trọng bằng định nghĩa và điều kiện chuyển. Một khoản thu có thể đã được công nhận đủ cho khách, trong khi đại lý còn phải chuyển 5.000.000 đồng. Một giao dịch ngân hàng có thể đã vào doanh nghiệp nhưng chưa xác định được khách nào. Cả hai tình huống đều hợp lý; không ép chúng về một cờ “đã thanh toán”.

**Quyết định thiết kế đề xuất:** kết quả công nhận nghĩa vụ không được sinh thêm một giao dịch tiền ngân hàng giả. Hệ thống có thể tạo bản ghi nghiệp vụ liên kết bằng chứng thu qua đại lý và theo dõi phần phải chuyển, còn tài chính xử lý cách ghi sổ theo chính sách đã được phê duyệt. BA cần mô tả bất biến nghiệp vụ này mà không tự chọn tài khoản kế toán.

## 4. Bằng chứng cần đủ để nối ba phía

Đối soát có giá trị khi nối được **chứng từ thu từ khách → nghĩa vụ chuyển nộp → khoản doanh nghiệp thực nhận**. Mỗi mũi nối cần căn cứ riêng. Tổng tiền bằng nhau chỉ là tín hiệu hỗ trợ, không thay thế định danh khoản thu.

### 4.1. Bộ hồ sơ tối thiểu đề xuất

| Nhóm | Dữ liệu cần có | Mục đích |
|---|---|---|
| Định danh hợp đồng | Mã hợp đồng, sản phẩm, kỳ phí, phiên bản nghĩa vụ phí | Tránh nhận đúng tiền nhưng sai kỳ hoặc sai hợp đồng |
| Chủ thể thu | Mã đại lý, tổ chức chủ quản nếu có, cá nhân thu, căn cứ ủy quyền | Xác định quan hệ và trách nhiệm tại ngày thu |
| Giao nhận | Mã chứng từ, ngày giờ giao, số tiền, tiền tệ, phương thức | Xác định khoản khách thực giao |
| Bằng chứng độc lập | Biên nhận, xác nhận từ kênh được phép, đối chiếu ngân hàng hoặc quỹ | Kiểm tra lời khai và tính xác thực |
| Chuyển nộp | Mã bảng kê, từng dòng khoản thu, hạn chuyển, lô chuyển | Nối nghĩa vụ với dòng tiền về doanh nghiệp |
| Thực nhận | Mã giao dịch ngân hàng/quỹ, số tiền, ngày ghi nhận, tài khoản nhận | Xác nhận dòng tiền thực có |
| Quyết định | Người lập, người duyệt, nội dung, căn cứ, thời điểm, phiên bản | Có thể giải thích và điều chỉnh có kiểm soát |
| Ảnh hưởng | Nhắc phí, trạng thái hợp đồng, hồ sơ quyền lợi có liên quan | Không bỏ sót hậu quả ngoài sổ đối soát |

Không phải mọi hồ sơ đều có mọi loại chứng từ. Khi khách nộp tiền mặt, không thể yêu cầu sao kê chuyển khoản của khách như một điều kiện duy nhất. Khi khách chuyển khoản, ảnh màn hình cần được nối với giao dịch có thể xác thực, đúng tài khoản nhận và nội dung liên quan. Bằng chứng bổ sung phải làm tăng khả năng kết luận, không chỉ làm dày danh sách tệp đính kèm.

### 4.2. Tin nhắn, ảnh và tệp điện tử

Điều 11 Luật Giao dịch điện tử đặt trọng tâm vào độ tin cậy, tính toàn vẹn và khả năng xác định chủ thể khi đánh giá giá trị chứng cứ của thông điệp dữ liệu. Do đó, hồ sơ đối soát nên giữ nguồn, thời điểm tiếp nhận và quan hệ với giao dịch, thay vì coi mọi ảnh gửi qua ứng dụng nhắn tin đều tương đương một xác nhận đã kiểm chứng. [Luật Giao dịch điện tử, Điều 11](https://mst.gov.vn/van-ban-phap-luat/24987.htm).

Một bản chụp biên nhận và bản quét rõ hơn của chính biên nhận đó là hai bằng chứng cho cùng một sự kiện, không phải hai lần thu. Hồ sơ bổ sung nên gắn vào mã sự kiện thu đã có. Nếu chưa tìm được sự kiện phù hợp, tạo yêu cầu đối chiếu để người phụ trách quyết định liên kết, không cộng tiền ngay khi tải tệp lên.

### 4.3. Không thu thập quá mức

Nhân viên đối soát cần giao dịch liên quan, không cần toàn bộ lịch sử chi tiêu của khách. Có thể yêu cầu bản sao kê được che những dòng không liên quan nếu vẫn đủ trường xác thực cần thiết theo quy trình. Tài liệu cho bộ phận thu hồi đại lý cũng nên giới hạn thông tin khách và sức khỏe; phần nhạy cảm của hồ sơ quyền lợi chỉ được chia sẻ theo thẩm quyền và mục đích đã xác định.

## 5. Các mốc thời gian không được ghi đè lên nhau

Khi khoản phí được đối soát muộn, việc sửa một trường “ngày đóng” có thể gây sai toàn bộ lịch sử. Đặc tả cần phân biệt ít nhất các mốc sau:

| Mốc | Ý nghĩa | Có được thay bằng ngày nhập liệu không? |
|---|---|---|
| Ngày khách giao tiền | Sự kiện giao nhận đang được xác minh | Không |
| Ngày nghĩa vụ phí đến hạn | Mốc theo kỳ phí/hợp đồng áp dụng | Không |
| Hạn đại lý chuyển nộp | Mốc theo thỏa thuận/quy trình áp dụng cho khoản thu | Không |
| Ngày doanh nghiệp thực nhận | Sự kiện dòng tiền vào ngân hàng/quỹ | Không |
| Ngày có quyết định công nhận | Lúc người có thẩm quyền phê duyệt kết luận | Không |
| Ngày hiệu lực nghiệp vụ của kết luận | Mốc được quyết định áp dụng cho khoản phí | Không tự suy ra từ ngày duyệt |
| Ngày hệ thống ghi bản ghi | Dấu vết xử lý kỹ thuật/nghiệp vụ | Lưu riêng |

Ví dụ, khách giao tiền ngày 14/12, doanh nghiệp duyệt xác minh ngày 17/12, tiền đại lý về ngày 18/12. Cả ba ngày đều có thật và phục vụ câu hỏi khác nhau. Nếu kết luận được phê duyệt xác nhận nghĩa vụ phí từ ngày 14/12, hệ thống vẫn phải thể hiện quyết định được lập ngày 17/12 và tiền thật về ngày 18/12. Không sửa sao kê thành ngày 14/12 và không che khuất khoảng thời gian đại lý đang giữ tiền.

Thời hạn chuyển nộp trong hợp đồng đại lý có thể dùng giờ làm việc, ngày làm việc hoặc mốc chốt lô. BA cần ghi rõ lịch, múi giờ, ngày nghỉ, điểm bắt đầu tính và trường hợp ngoại lệ được duyệt. Không cài cứng “sau 24 giờ là vi phạm” chỉ vì một bộ phận đang theo dõi bằng bảng tính như vậy.

## 6. Tính số tiền còn phải chuyển: bắt đầu từ khoản thu

### 6.1. Công thức và phạm vi tính

Với một khoản thu đã được xác minh, dùng mô hình học tập sau:

```text
Còn phải chuyển của khoản thu
= Số phải chuyển đã được xác lập
- Số tiền thực nhận đã đối soát cho khoản thu
- Điều chỉnh giảm nghĩa vụ chuyển đã được phê duyệt
+ Điều chỉnh tăng nghĩa vụ chuyển đã được phê duyệt
```

Mỗi điều chỉnh phải có lý do, bằng chứng và đối tượng bị tác động. Không cho phép nhập một con số “điều chỉnh” để làm số dư về không mà không nói rõ đã giảm nghĩa vụ nào. Công thức là mô hình quản lý chênh lệch, không phải hướng dẫn ghi nhận doanh thu hay công nợ theo chuẩn kế toán.

Nếu tiền nhận được gắn vượt số phải chuyển, phần vượt trở thành **ngoại lệ cần xác định**, không dùng số âm để tự đóng thêm một khoản thu khác. Nếu giao dịch thực nhận bị đảo, phải đảo liên kết trước đó theo phần bị ảnh hưởng và mở lại số còn phải chuyển phù hợp. Không xóa giao dịch nhận cũ để làm như tiền chưa từng về.

### 6.2. Không tự trừ hoa hồng

Trong các ví dụ của bài, quy tắc giả lập là **chuyển nộp toàn bộ số phí đã thu; hoa hồng được xử lý riêng**. Đại lý thu 12.000.000 đồng, có khoản hoa hồng dự kiến 1.000.000 đồng rồi chỉ chuyển 11.000.000 đồng thì chênh lệch chuyển nộp vẫn là 1.000.000 đồng theo giả định này. Không biến khoản thiếu thành “đã đủ” vì đại lý giải thích đã giữ lại hoa hồng.

Nếu một cơ chế bù trừ thực sự được phép áp dụng, phải có căn cứ, điều kiện, phạm vi và phê duyệt rõ ràng. Khi đó đặc tả phải tách số phí gốc, khoản bù trừ hợp lệ và tiền chuyển ròng, đồng thời vẫn chứng minh được khách đã đóng bao nhiêu. Không thiết kế một nút chung cho đại lý tự chọn giữ lại bất cứ khoản chi phí nào.

### 6.3. Phân bổ một lô chuyển gộp

Một khoản ngân hàng 15.000.000 đồng có thể thanh toán cho ba biên nhận. Bảng kê chi tiết cần chỉ ra mỗi khoản được đối soát bao nhiêu; tổng phần gắn không vượt tiền thực nhận còn khả dụng. Khi bảng kê nói 15.000.000 nhưng ngân hàng chỉ có 14.900.000, phần 100.000 không được tự coi là phí ngân hàng do khách chịu. Cần xác minh số ghi nợ, số ghi có, thỏa thuận phí và trách nhiệm chịu phần chênh.

Nếu chưa có chỉ dẫn đủ tin cậy, trạng thái hợp lý là “tiền đã nhận, chờ xác định khoản thu”. Không phân bổ theo thứ tự hợp đồng tăng dần chỉ để hết chênh lệch trên màn hình. Một quy tắc tự động chỉ được dùng khi đã được chủ nghiệp vụ phê duyệt, có điều kiện áp dụng và có cách giải thích kết quả.

## 7. Quy trình đối soát có hai nhánh xử lý song song

```mermaid
flowchart TD
    A[Tiếp nhận phản ánh hoặc chênh lệch] --> B[Tìm hồ sơ và sự kiện thu đã có]
    B --> C{Có trùng yêu cầu không}
    C -->|Có| D[Gắn bằng chứng vào hồ sơ gốc]
    C -->|Không| E[Mở hồ sơ đối soát]
    D --> F[Xác minh người thu và ủy quyền tại ngày thu]
    E --> F
    F --> G[Kiểm tra giao nhận và nghĩa vụ phí]
    G --> H{Đủ căn cứ kết luận không}
    H -->|Chưa| I[Chỉ rõ chứng cứ thiếu và người xử lý]
    H -->|Đủ| J[Phê duyệt kết luận khoản khách đã đóng]
    J --> K[Rà soát ảnh hưởng hợp đồng và quyền lợi]
    J --> L[Đối chiếu bảng kê với tiền doanh nghiệp nhận]
    L --> M{Còn chênh lệch chuyển nộp không}
    M -->|Có| N[Theo dõi đại lý và thu hồi theo quy trình]
    M -->|Không| O[Đóng phần chuyển nộp]
    N --> P[Nhận tiền hoặc điều chỉnh có căn cứ]
    P --> L
    K --> Q[Thông báo kết quả đúng người đúng phạm vi]
    O --> Q
```

Sơ đồ không có mũi tên bắt buộc “đại lý chuyển đủ rồi mới xét khách đã đóng”. Kết luận về giao nhận và nghĩa vụ khách có thể được phê duyệt trước khi thu hồi xong tiền từ đại lý. Ngược lại, tiền đã về doanh nghiệp cũng không tự giải quyết một tranh chấp về nguồn tiền hoặc phạm vi ủy quyền.

### 7.1. Tiếp nhận và chống mở hồ sơ trùng

Nhân viên tra theo mã hợp đồng, kỳ phí, mã biên nhận, người thu và khoảng ngày trước khi tạo hồ sơ mới. Nếu khách gọi tổng đài sau khi đã gửi ứng dụng, cần bổ sung kênh liên hệ vào hồ sơ gốc. Hai kênh tiếp nhận không tạo hai khoản phí hoặc hai khoản phải thu từ đại lý.

Trường hợp nghi trùng nhưng chưa chắc chắn phải được người phụ trách xác nhận. Hai khoản tiền bằng nhau do cùng khách nộp ở hai thời điểm có thể là hai sự kiện thật. Không dùng riêng số tiền làm khóa chống trùng.

### 7.2. Xác minh và quyết định

Người lập hồ sơ chuẩn bị bằng chứng và đề xuất; người có thẩm quyền phê duyệt kết luận độc lập theo mức ảnh hưởng. Người trực tiếp thu tiền không nên là người duy nhất được xác nhận tiền mình đã thu hoặc tự đóng khoản thiếu. Nguyên tắc phân tách này cần thể hiện cả trên quyền thao tác, không chỉ trong văn bản quy trình.

Kết luận có thể công nhận đủ, công nhận một phần, không đủ căn cứ hoặc phát hiện cần xử lý tranh chấp. Mỗi kết luận phải kèm cách xử lý nghĩa vụ phí, không chỉ một dòng “đồng ý”. Nếu không đủ căn cứ, phải giữ trạng thái chưa kết luận và yêu cầu xác minh tiếp; không biến thiếu chứng cứ hiện tại thành kết luận chắc chắn khách chưa giao tiền.

### 7.3. Thu hồi và đóng chênh lệch

Phần thu hồi được theo dõi theo khoản thu, đại lý chịu trách nhiệm, hạn áp dụng và lần chuyển. Có thể nhận tiền nhiều đợt. Một cam kết “sẽ chuyển cuối tuần” chỉ là thông tin theo dõi, không phải giao dịch thực nhận và không làm giảm số còn phải chuyển.

Đóng chênh lệch khi toàn bộ phần phải chuyển đã được đối soát hoặc đã có quyết định điều chỉnh hợp lệ cho từng phần. Hồ sơ vẫn giữ lịch sử quá hạn nếu từng xảy ra; không thay ngày hoàn tất bằng ngày thu ban đầu để làm sạch chỉ tiêu.

## 8. Ví dụ hoàn chỉnh: khách đã đóng 24 triệu, đại lý mới chuyển 15 triệu

### 8.1. Dữ kiện và giả định

Tất cả tên, mã, sản phẩm và số liệu trong ca này đều giả lập. Tổ chức đại lý `DL-T01` có ủy quyền thu phí cho sản phẩm `SK-GD` trong các ngày của ca. Nhân viên `NV-07` thuộc tổ chức này trực tiếp thu. Phí được chuyển nộp gộp nhưng phải có bảng kê; không được giữ lại hoa hồng. Hạn chuyển giả lập là **17:00 ngày làm việc kế tiếp sau ngày thu**, theo lịch thứ Hai đến thứ Sáu, không có ngày nghỉ khác trong khoảng xét.

Ba bên mua khác nhau đã giao đủ khoản tiền sau vào thứ Hai 14/12/2026. Quy trình giả lập cho phép người có thẩm quyền xác nhận việc hoàn tất nghĩa vụ phí tại ngày giao cho đại lý khi đủ bằng chứng và đúng phạm vi ủy quyền. Việc công nhận trong ca này dựa trên kết luận đã được phê duyệt, không phải quy tắc tự động cho mọi giao dịch qua đại lý.

| Khoản thu | Hợp đồng / nghĩa vụ | Số khách giao | Bằng chứng đã xác minh |
|---|---|---:|---|
| `TH-01` | `HD-A` / `PH-A-2027` | 12.000.000 | Biên nhận `BN-01`, xác nhận giao nhận và sổ thu hợp lệ |
| `TH-02` | `HD-B` / `PH-B-2027` | 8.000.000 | Biên nhận `BN-02`, giao dịch vào kênh thu được phép, sổ thu |
| `TH-03` | `HD-C` / `PH-C-2027` | 4.000.000 | Biên nhận `BN-03`, xác nhận giao nhận và sổ thu hợp lệ |
| **Tổng** | **Ba nghĩa vụ độc lập** | **24.000.000** | **Không có khoản hoàn hoặc điều chỉnh** |

Doanh nghiệp nhận giao dịch `NH-15` là 15.000.000 đồng lúc 16:00 thứ Ba 15/12. Bảng kê hợp lệ `BK-15` chỉ dẫn dùng 12.000.000 cho `TH-01`, 3.000.000 cho `TH-02`, chưa chuyển phần nào cho `TH-03`. Đến 09:00 ngày 16/12 không có khoản chuyển nào khác được xác nhận.

### 8.2. Kết luận đối soát ban đầu

| Khoản thu | Phí khách đã được công nhận | Phải chuyển ban đầu | Đã đối soát từ `NH-15` | Còn phải chuyển |
|---|---:|---:|---:|---:|
| `TH-01` | 12.000.000 | 12.000.000 | 12.000.000 | 0 |
| `TH-02` | 8.000.000 | 8.000.000 | 3.000.000 | 5.000.000 |
| `TH-03` | 4.000.000 | 4.000.000 | 0 | 4.000.000 |
| **Tổng** | **24.000.000** | **24.000.000** | **15.000.000** | **9.000.000** |

Tổng kiểm tra: `24.000.000 = 15.000.000 + 9.000.000`. Tiền đã dùng từ giao dịch `NH-15` đúng 15.000.000, không vượt số thực nhận. Số được công nhận cho khách không bị giảm còn 15.000.000 chỉ vì đại lý đang thiếu chuyển nộp.

Tại 09:00 ngày 16/12, `TH-02` và `TH-03` đã vượt hạn chuyển giả lập 17:00 ngày 15/12. Kết quả quản lý đại lý là còn phải chuyển quá hạn tổng 9.000.000. Kết quả nghĩa vụ khách, theo quyết định đã được phê duyệt của ca, vẫn là đủ cho cả ba khoản phí.

### 8.3. Ba quyết định thiết kế và lý do

**Quyết định 1: ghi nhận nghĩa vụ khách đủ theo từng khoản thu, không theo tổng tiền về.** Nếu lấy 15.000.000 chia tỷ lệ cho ba hợp đồng rồi báo khách nợ phần còn lại, hệ thống sẽ biến lỗi chuyển nộp thành thiếu phí khách. Gắn quyết định với `TH-01`, `TH-02`, `TH-03` giữ được bằng chứng và căn cứ của từng kết luận.

**Quyết định 2: dùng bảng kê được kiểm chứng để gắn giao dịch gộp.** Phân bổ tùy ý 15.000.000 cho hợp đồng có hạn sớm nhất sẽ làm sai trách nhiệm theo từng khoản thu. Bảng kê `BK-15` cho phép giải thích vì sao `TH-01` đã chuyển đủ, `TH-02` còn thiếu 5.000.000 và `TH-03` còn thiếu 4.000.000. Nếu bảng kê không đáng tin cậy, tiền phải chờ xác định thay vì suy đoán.

**Quyết định 3: thu hồi từ đại lý không tạo thêm một khoản đóng của khách.** Khi doanh nghiệp nhận phần thiếu sau đó, sự kiện cần cập nhật là hoàn tất chuyển nộp cho khoản thu đã có. Nếu ghi như lần khách đóng mới, `HD-B` có thể bị ghi thừa phí, phát sinh hoàn tiền sai hoặc thay ngày hoàn tất nghĩa vụ.

### 8.4. Hồ sơ xử lý và diễn biến tiếp theo

| Mốc giả lập | Sự kiện | Cập nhật đúng |
|---|---|---|
| 14/12 | Đại lý thu ba khoản | Mở ba sự kiện thu, giữ từng chứng từ |
| 15/12 16:00 | Nhận `NH-15`, đủ bảng kê `BK-15` | Gắn 12.000.000 vào `TH-01`, 3.000.000 vào `TH-02` |
| 16/12 09:00 | Đối soát xác định còn thiếu | Theo dõi 9.000.000 quá hạn chuyển, không nhắc ba khách nộp lại |
| 16/12 11:00 | Nhận ảnh rõ hơn của `BN-02` | Gắn bằng chứng bổ sung vào `TH-02`, không tăng số tiền |
| 16/12 14:00 | Đại lý cam kết chuyển 9.000.000 | Ghi cam kết; số thực nhận và số còn thiếu chưa đổi |
| 17/12 10:00 | Ngân hàng xác nhận `NH-09` 9.000.000, bảng kê đủ | Gắn 5.000.000 vào `TH-02`, 4.000.000 vào `TH-03` |
| 17/12 10:30 | Kiểm tra cuối | Đóng phần chuyển nộp, giữ lịch sử quá hạn và quyết định khách đã đóng |

Sau `NH-09`, số đã chuyển của `TH-02` là `3.000.000 + 5.000.000 = 8.000.000`; của `TH-03` là 4.000.000. Tổng tiền doanh nghiệp thực nhận từ hai giao dịch là 24.000.000. Không có tiền dư và không có khoản khách phải nộp bổ sung trong ca chính.

### 8.5. Ngoại lệ độc lập: bảng kê chuyển tiền chưa đủ căn cứ

Xét một nhánh thay thế, không cộng vào ca chính: doanh nghiệp có `NH-15` 15.000.000 nhưng chưa xác thực được `BK-15`. Các chứng từ khách giao tổng 24.000.000 vẫn đã đủ căn cứ cho quyết định công nhận nghĩa vụ. Tiền 15.000.000 được giữ ở trạng thái chờ gắn khoản thu. Khi đó, ở cấp danh mục có thể nói đã nhận 15.000.000 và còn thiếu dòng tiền ròng 9.000.000 cho nhóm đã xác định, nhưng **chưa thể kết luận chính xác khoản thu nào đã được chuyển đủ**.

Báo cáo chi tiết phải thể hiện 24.000.000 chưa được gắn đối soát theo khoản thu và 15.000.000 thực nhận chờ gắn, tránh gọi toàn bộ 24.000.000 là số tiền doanh nghiệp chưa nhận. Khi bảng kê được xác minh, mới chuyển sang bảng phân bổ của ca chính. Cách hiển thị này ngăn việc cộng cả 24.000.000 chưa gắn với 9.000.000 thiếu ròng thành một số nợ giả.

## 9. Ngoại lệ cần thiết kế trước khi chạy vận hành

| Tình huống | Nguy cơ kết luận sai | Cách xử lý nghiệp vụ đề xuất |
|---|---|---|
| Khách có biên nhận, đại lý phủ nhận | Một bên được tin tuyệt đối | Kiểm tra nguồn phát hành, mã chứng từ, ủy quyền, đối chứng và lập kết luận có thẩm quyền |
| Tiền chuyển vào tài khoản cá nhân | Mặc định hợp lệ hoặc mặc định vô hiệu | Xác minh kênh thu, chỉ dẫn đã cung cấp, phạm vi đại lý và tình tiết; chuyển pháp chế nếu cần |
| Đại lý đã ngừng hoạt động | Áp trạng thái hiện tại cho quá khứ | Tra quan hệ và ủy quyền tại ngày thu, giữ bản tham chiếu |
| Chuyển gộp nhiều khách | Tổng bằng nhau được coi là đủ | Cần bảng kê và liên kết từng phần, kiểm tra số tiền còn khả dụng |
| Hai giao dịch cùng số tiền | Gắn nhầm tiền từ nguồn khác | Dùng định danh ngân hàng, tài khoản gửi, nội dung và bằng chứng liên quan |
| Đại lý giữ lại hoa hồng | Khoản thiếu bị xóa | Đối chiếu cơ chế được duyệt; trong ca chuyển đủ phí thì vẫn theo dõi phần thiếu |
| Chuyển nộp bị ngân hàng đảo | Hệ thống vẫn báo đủ | Tạo sự kiện đảo, mở lại phần chuyển nộp; rà soát ảnh hưởng riêng |
| Khách nộp thêm trực tiếp vì bị nhắc sai | Hai khoản tiền đều bị tiêu thụ cho một nghĩa vụ | Xác minh khoản thứ hai, xử lý dư/hoàn theo thẩm quyền, không xóa khoản đầu |
| Có yêu cầu hoàn tiền khi đại lý chưa chuyển | Dùng việc chưa thu hồi làm câu trả lời duy nhất | Đánh giá quyền và nguồn hoàn theo hồ sơ; tách luồng giải quyết khách và thu hồi đại lý |
| Tổ chức đại lý nộp một phần, nhân viên nghỉ việc | Nghĩa vụ bị chuyển sang sai cá nhân | Giữ bên chịu nghĩa vụ theo hồ sơ quan hệ và quyết định, không đổi chỉ vì người phụ trách nghỉ |
| Hợp đồng bị ghi mất hiệu lực trong thời gian chờ | Ép khách khôi phục để sửa sai thu phí | Rà soát nguyên nhân, căn cứ và quyết định điều chỉnh phù hợp; không tạo lịch sử khôi phục giả |
| Có dấu hiệu gian lận chứng từ | Tự xóa bằng chứng hoặc kết tội ngay | Bảo toàn hồ sơ, hạn chế quyền sửa, chuyển tuyến kiểm tra có thẩm quyền |

**Trường hợp chuyển thiếu rồi bổ sung:** mỗi lần bổ sung chỉ giảm phần còn phải chuyển khi có tiền thực nhận hoặc căn cứ điều chỉnh được chấp thuận. Không nhập đè tổng cũ bằng tổng mới mà mất quan hệ với từng giao dịch. Nếu ngân hàng gửi lại cùng một xác nhận, xử lý lặp phải cho cùng kết quả, không tăng gấp đôi số đã nhận.

**Trường hợp quyết định ban đầu sai:** lập phiên bản quyết định thay thế có lý do và người duyệt; xác định nghĩa vụ khách, khoản phải chuyển và các hệ thống bị tác động. Không hủy lịch sử hay tự đảo tiền đã thực nhận chỉ vì kết luận pháp lý về khoản thu thay đổi. Các sự kiện thật và cách diễn giải được sửa là hai lớp khác nhau.

## 10. Mối liên hệ với hiệu lực và quyền lợi bảo hiểm

### 10.1. Không dùng số còn phải chuyển để quyết định bảo hiểm

Số tiền còn phải chuyển của đại lý là đầu vào kiểm tra tài chính và trách nhiệm trung gian. Nó không thay thế việc xác định tình trạng hợp đồng, điều kiện đóng phí, phạm vi bảo vệ hoặc hồ sơ yêu cầu quyền lợi. Khi phát sinh sự kiện trong lúc đối soát đang mở, bộ phận quyền lợi cần biết có tranh chấp thu phí và quyết định nào đã có; không chỉ nhận một trường “nợ phí” không rõ bên nào đang nợ.

Trong ca chính, nếu `HD-B` phát sinh sự kiện ngày 16/12, hệ thống không được tự từ chối chỉ vì đại lý còn phải chuyển 5.000.000 cho `TH-02`. Kết luận khách đã hoàn tất nghĩa vụ tại ngày 14/12 đã được phê duyệt theo dữ kiện giả lập. Hồ sơ quyền lợi vẫn phải được xét theo hợp đồng và sự kiện; công nhận phí không đồng nghĩa mọi yêu cầu đều được trả.

### 10.2. Dùng phiên bản hợp đồng tại ngày xảy ra sự kiện

Giả sử một thay đổi quyền lợi có hiệu lực ngày 01/01/2027, còn sự kiện xảy ra ngày 16/12/2026. Bộ phận quyền lợi phải lấy phiên bản có hiệu lực tại 16/12, không lấy quyền lợi mới chỉ vì đến ngày giải quyết đã sang tháng 01. Việc đại lý chuyển tiền muộn cũng không tự dịch ngày xảy ra sự kiện hoặc làm một thay đổi chưa có hiệu lực trở thành có hiệu lực sớm.

Bản bàn giao nên có mã phiên bản hợp đồng, mốc sự kiện, khoản phí liên quan, quyết định công nhận và phạm vi kết luận. Đối soát viên xác nhận chứng cứ thu tiền, không tự xác nhận phạm vi bồi thường nằm ngoài thẩm quyền.

### 10.3. Hồ sơ bổ sung, yêu cầu trùng và hạn mức dùng chung

Một khách có thể gửi chứng từ thu phí trong cả hồ sơ khiếu nại và hồ sơ quyền lợi. Tài liệu đó cần liên kết về cùng sự kiện thu. Nếu hai yêu cầu quyền lợi là bản trùng của một sự kiện, phải phát hiện quan hệ trùng trước khi giữ chỗ hạn mức hoặc chi trả; nếu là hai sự kiện độc lập, vẫn cần kiểm tra phần hạn mức cùng dùng theo sản phẩm.

Ví dụ độc lập, chỉ để minh họa kiểm soát: phiên bản hợp đồng tại hai ngày sự kiện quy định hạn mức chung năm 100.000.000 đồng, không có cơ chế tái lập trong ca; đã chi 20.000.000, đã giữ chỗ 30.000.000 cho hồ sơ `BT-01`. Theo quy tắc giữ chỗ giả lập, phần còn có thể giữ mới là `100.000.000 - 20.000.000 - 30.000.000 = 50.000.000`. Hồ sơ mới `BT-02` đề nghị 70.000.000 không được tự giữ thêm 70.000.000. Cần xét điều kiện, mức khấu trừ và số đủ điều kiện trước, rồi áp quy tắc hạn mức còn lại. Nếu `BT-02` là bản trùng của `BT-01`, không giữ thêm chỉ vì có một mã tiếp nhận mới.

Các con số này không liên quan đến 24.000.000 tiền phí của ca chính và không được cộng với tiền đại lý phải chuyển. Chúng cho thấy vì sao một bản ghi thu phí đúng vẫn phải bàn giao sang cơ chế kiểm soát quyền lợi riêng.

## 11. Báo cáo chênh lệch và bàn giao có thể hành động

### 11.1. Báo cáo cần có cả số tiền và trạng thái kết luận

Báo cáo chỉ có cột “đại lý nợ” dễ che mất khách nào đang bị ảnh hưởng. Báo cáo chỉ có “phí khách chưa ghi nhận” lại có thể đẩy sai trách nhiệm. Đề xuất hiển thị ít nhất:

- Mã đại lý chịu nghĩa vụ và cá nhân thu thực tế.
- Mã khoản thu, hợp đồng, kỳ phí và ngày khách giao tiền.
- Số được xác minh đã thu; số được công nhận cho nghĩa vụ khách.
- Số phải chuyển đã xác lập; số thực nhận đã gắn; số còn phải chuyển.
- Tiền thực nhận đang chờ gắn, không cộng trùng vào phần đã gắn.
- Hạn chuyển, tuổi quá hạn theo quy tắc áp dụng và ngày dữ liệu được chốt.
- Trạng thái xác minh, căn cứ quyết định và người phụ trách tiếp theo.
- Cờ hồ sơ quyền lợi, khiếu nại hoặc thay đổi trạng thái hợp đồng cần xem xét.

Có thể tổng hợp theo đại lý, nhưng người dùng phải mở được chi tiết từng khoản. Nếu một khoản thu đang tranh chấp, báo cáo cần phân biệt số đã xác lập nghĩa vụ với số khai báo chưa được kết luận. Không trộn hai loại thành một khoản phải thu chắc chắn.

### 11.2. Mẫu bàn giao cho ca chính

```text
Hồ sơ đối soát: DS-DL-T01-20261216
Phạm vi: TH-01, TH-02, TH-03; tổng thu được xác minh 24.000.000 VND.
Nghĩa vụ khách: ba kỳ phí được công nhận đủ theo quyết định đã duyệt.
Căn cứ: ba chứng từ thu, xác minh ủy quyền tại ngày thu, hồ sơ quyết định.
Thực nhận đã gắn: NH-15 = 15.000.000 VND theo BK-15.
Còn phải chuyển: TH-02 = 5.000.000; TH-03 = 4.000.000 VND.
Hạn áp dụng: 17:00 15/12/2026, theo giả định quy trình của ca.
Ảnh hưởng cần rà soát: nhắc phí gửi sai; hồ sơ quyền lợi của HD-B nếu phát sinh.
Hành động: đơn vị quản lý đại lý theo dõi 9.000.000; đối soát xác nhận lần nhận sau.
Điều kiện đóng: tiền nhận được gắn đủ từng khoản hoặc có điều chỉnh được duyệt.
Không được làm: yêu cầu khách nộp lại chỉ để bù thiếu chuyển nộp; ghi tiền nhận giả.
```

Mẫu thực tế cần thêm mã quyết định, người phụ trách và hạn xử lý cụ thể theo quy trình doanh nghiệp. Không chép dữ liệu sức khỏe vào mẫu thu hồi nếu người nhận không có nhiệm vụ xử lý quyền lợi.

### 11.3. Thông báo với khách và đại lý

Thông báo với khách phải phân biệt “đã tiếp nhận bằng chứng”, “đang xác minh” và “đã có quyết định công nhận”. Không hứa chắc sẽ được chi trả mọi quyền lợi trong lúc mới xác nhận tiền đã giao. Khi đã có kết luận đủ phí, cần nói rõ kỳ phí và ngày nghiệp vụ được công nhận, cùng kênh liên hệ nếu khách đã nhận thông báo trái ngược.

Thông báo nội bộ hoặc cho đại lý phải chỉ rõ khoản thu, phần thiếu, căn cứ và cách phản hồi. Không cần đưa toàn bộ hồ sơ riêng tư của khách vào bảng kê chuyển nộp. Một chênh lệch đang kiểm tra nên được mô tả trung tính; nhãn vi phạm phải theo kết luận có thẩm quyền, không do hệ thống tự suy từ một lần trễ dữ liệu.

## 12. Tiêu chí nghiệm thu minh họa

Các tiêu chí sau áp dụng cho mô hình và giả định của ca chính, không thay quy định sản phẩm thực tế.

| Mã | Cho trước | Khi | Kết quả phải kiểm tra được |
|---|---|---|---|
| AC01 | Ba khoản thu được xác minh 24.000.000 và quyết định công nhận đủ | Ghi nhận kết luận nghĩa vụ khách | Ba nghĩa vụ được công nhận đúng số; không sinh giao dịch ngân hàng 24.000.000 giả |
| AC02 | `NH-15` 15.000.000 và `BK-15` hợp lệ | Đối soát lô | Gắn 12.000.000 vào `TH-01`, 3.000.000 vào `TH-02`; tổng gắn đúng 15.000.000 |
| AC03 | Hạn chuyển 17:00 15/12 và còn thiếu 9.000.000 | Chốt dữ liệu 09:00 16/12 | `TH-02` quá hạn 5.000.000, `TH-03` quá hạn 4.000.000; không phát sinh nợ phí khách mới |
| AC04 | `BN-02` đã gắn `TH-02` | Nhận ảnh rõ hơn cùng biên nhận | Bổ sung chứng cứ vào hồ sơ cũ, số đã thu không tăng |
| AC05 | Đã xử lý `NH-15` đầy đủ | Ngân hàng gửi lại xác nhận cùng giao dịch | Số thực nhận và số đã gắn không đổi; giữ dấu vết tiếp nhận lặp |
| AC06 | Tiền 15.000.000 đã về nhưng bảng kê chưa đủ căn cứ | Người dùng yêu cầu đóng từng khoản | Không tự gắn theo số tiền; hiển thị tiền chờ gắn và nhu cầu xác minh |
| AC07 | Đại lý chỉ cam kết chuyển 9.000.000 | Lưu cam kết | Số còn phải chuyển vẫn 9.000.000 đến khi đủ căn cứ khác |
| AC08 | Có `NH-09` 9.000.000 và bảng kê hợp lệ | Gắn 5.000.000, 4.000.000 cho hai khoản thiếu | Còn phải chuyển bằng 0; không cộng phí khách lần thứ hai; giữ lịch sử quá hạn |
| AC09 | Sự kiện quyền lợi xảy ra 16/12 ở `HD-B`, nghĩa vụ phí được công nhận theo ca | Tiếp nhận yêu cầu quyền lợi | Không tự từ chối do thiếu chuyển nộp; bàn giao đúng quyết định phí và phiên bản hợp đồng tại ngày sự kiện |
| AC10 | Khoản ngân hàng đã gắn bị đảo một phần 2.000.000 | Xử lý thông báo đảo hợp lệ | Mở lại đúng phần chuyển nộp liên quan; không xóa lịch sử, không tự quyết định khách mất bảo vệ |
| AC11 | Người thu hiện tại không có quyền duyệt hồ sơ của mình | Người đó đề nghị công nhận và đóng thiếu | Không cho tự phê duyệt; chuyển đúng người có thẩm quyền và lưu dấu vết |
| AC12 | Hai nhân viên cùng gắn phần tiền thực nhận còn lại | Cả hai gửi quyết định | Tổng gắn được chấp nhận không vượt tiền khả dụng; yêu cầu còn lại nhận kết quả rõ để xử lý tiếp |

AC12 không bắt buộc một kỹ thuật triển khai cụ thể. Điều cần nghiệm thu là một đồng tiền thực nhận không được dùng hai lần, kể cả khi hai thao tác xảy ra đồng thời hoặc một thao tác được gửi lại sau khi mất phản hồi.

## 13. Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả trong bảo hiểm | Cách sửa |
|---|---|---|
| Chỉ so sao kê doanh nghiệp với số phí đến hạn | Khách đã giao đúng cho đại lý vẫn bị báo chưa đóng | Bổ sung lớp sự kiện thu, ủy quyền và quyết định công nhận |
| Dùng một cờ “paid” cho mọi lớp | Không biết khách thiếu hay đại lý thiếu | Tách nghĩa vụ khách, chuyển nộp và thực nhận |
| Tra đại lý theo trạng thái hôm nay | Bác khoản thu hợp lệ trong quá khứ hoặc chấp nhận sai khoản mới | Tra quan hệ, phạm vi và mốc thời gian tại ngày thu |
| Cộng mọi ảnh biên nhận thành tiền | Một khoản thu được ghi nhiều lần | Gắn tệp bổ sung vào sự kiện gốc, kiểm tra định danh |
| Gắn chuyển gộp theo tổng bằng nhau | Sai khoản nào đã đủ, khó thu hồi hoặc giải thích | Yêu cầu bảng kê và căn cứ gắn từng phần |
| Trừ hoa hồng chỉ theo lời đại lý | Che phần phí chưa chuyển | Dùng cơ chế được duyệt, tách số gốc và khoản bù trừ nếu có |
| Ghi cam kết thành tiền thực nhận | Báo cáo thiếu hụt biến mất dù chưa có tiền | Lưu cam kết riêng, giảm thiếu khi có căn cứ xác nhận |
| Đổi ngày ngân hàng thành ngày khách giao | Mất dấu giữ tiền và làm sai chuỗi sự kiện | Lưu từng mốc, dùng quyết định riêng cho ngày hiệu lực nghiệp vụ |
| Đòi khách đóng lại để nhanh khôi phục | Thu trùng và tạo lịch sử hợp đồng sai nguyên nhân | Xử lý tranh chấp thu phí, rà soát trạng thái theo thẩm quyền |
| Đợi thu hồi xong mới mở hồ sơ quyền lợi | Chậm xem xét quyền lợi vì lỗi nội bộ | Vận hành hai luồng song song, chuyển thông tin và căn cứ cần thiết |
| Xóa quyết định cũ khi phát hiện sai | Không giải thích được thông báo, số tiền và trạng thái trước đây | Tạo quyết định thay thế và chuỗi điều chỉnh |
| Đóng hồ sơ khi tổng bằng không nhưng chi tiết còn treo | Một khách thừa bị bù cho khách khác mà không có căn cứ | Kiểm tra điều kiện đóng từng khoản rồi mới tổng hợp |

## 14. Bài thực hành

Các bài tập dưới đây độc lập với nhau và với ca chính, trừ khi đề nói rõ. Đơn vị là VND. Các quy tắc chuyển nộp là giả định của đề; không suy rộng thành quy định bắt buộc cho mọi sản phẩm.

### Bài 1. Thu đủ của khách, chuyển thiếu của đại lý

Đại lý được ủy quyền thu hai khoản `T-A` 9.000.000 và `T-B` 6.000.000. Bằng chứng và quyết định công nhận nghĩa vụ khách đều đã đủ. Doanh nghiệp nhận 10.000.000, có bảng kê được xác minh: gắn 9.000.000 cho `T-A`, 1.000.000 cho `T-B`. Không có khoản hoàn, điều chỉnh hoặc bù trừ.

1. Tính số còn phải chuyển từng khoản và tổng.
2. Có được nhắc bên mua của `T-B` đóng thêm phần đại lý thiếu không?
3. Nếu nhận lại cùng xác nhận ngân hàng 10.000.000 lần nữa, kết quả đúng là gì?

<details>
<summary>Đáp án và lập luận</summary>

- `T-A` còn 0; `T-B` còn `6.000.000 - 1.000.000 = 5.000.000`; tổng còn 5.000.000.
- Khách `T-B` đã được công nhận đủ theo dữ kiện, không tạo nhắc nộp lại 5.000.000 chỉ để bù nghĩa vụ đại lý. Cần theo dõi bên đại lý và rà soát thông báo phí đã gửi.
- Cùng một giao dịch thực nhận không được ghi thêm lần nữa. Tổng nhận vẫn 10.000.000 và tổng còn phải chuyển vẫn 5.000.000; có thể ghi dấu vết thông điệp lặp.

</details>

### Bài 2. Tiền về đủ số nhưng thiếu bảng kê

Có ba khoản thu đã xác minh thuộc một tổ chức đại lý: `T-1` 4.000.000, `T-2` 7.000.000, `T-3` 5.000.000. Doanh nghiệp xác nhận đã nhận 11.000.000 từ chính tổ chức đó cho nhóm thu này, nhưng chưa có căn cứ phân bổ theo từng khoản. Không có điều chỉnh. Người vận hành muốn tự gắn 4.000.000 và 7.000.000 rồi đóng `T-1`, `T-2` vì cộng vừa đủ.

Hãy nêu số thiếu dòng tiền ròng của nhóm, số tiền chờ gắn và điều chưa thể kết luận ở cấp khoản thu. Đề xuất bước tiếp theo.

<details>
<summary>Đáp án và lập luận</summary>

Tổng thu là 16.000.000, dòng tiền thực nhận 11.000.000 nên thiếu ròng 5.000.000 cho nhóm đã được xác định. Có 11.000.000 tiền nhận chờ gắn; ở cấp chi tiết chưa khoản thu nào có kết luận chuyển đủ chỉ bằng phép cộng số tiền. Không gọi 16.000.000 chưa gắn là 16.000.000 doanh nghiệp chưa nhận, cũng không cộng thêm với 5.000.000 thành 21.000.000 nợ.

Yêu cầu bảng kê hoặc căn cứ phân bổ đáng tin cậy; người có thẩm quyền kiểm chứng rồi mới gắn từng phần. Không dùng việc “cộng vừa đủ” làm chỉ dẫn thay thế. Quyết định nghĩa vụ khách được xử lý theo hồ sơ riêng, không phụ thuộc việc chọn hai khoản cho khớp tổng.

</details>

### Bài 3. Giữ lại hoa hồng và nhận tiền bổ sung

Theo quy tắc giả lập, đại lý phải chuyển toàn bộ phí thu, hoa hồng xử lý riêng. Đại lý đã thu và được xác minh 18.000.000 cho một kỳ phí, chuyển 16.500.000 và giải thích đã giữ hoa hồng 1.500.000. Chưa có cơ chế bù trừ được duyệt. Sau đó đại lý chuyển thêm 1.000.000, khoản này đã được doanh nghiệp thực nhận và gắn đúng.

Tính số còn phải chuyển trước và sau lần bổ sung. Những thông tin nào không được thay đổi chỉ để làm hồ sơ trông đã hoàn tất?

<details>
<summary>Đáp án và lập luận</summary>

Trước bổ sung, còn `18.000.000 - 16.500.000 = 1.500.000`. Sau bổ sung, tổng thực nhận đã gắn là 17.500.000 và còn 500.000. Lời giải thích hoa hồng không làm giảm nghĩa vụ trong giả định của đề.

Không đổi số khách đã giao thành 17.500.000, không tạo một khoản bù trừ không có căn cứ, không sửa ngày nhận tiền, không ghi cam kết trả nốt thành tiền đã nhận. Khoản hoa hồng nếu có phải được xác minh và xử lý theo luồng riêng có thẩm quyền. Hồ sơ chuyển nộp vẫn mở cho 500.000 còn thiếu.

</details>

### Bài 4. Chứng từ bổ sung và ủy quyền theo thời điểm

Khách đã mở hồ sơ `DS-X` cho biên nhận `BN-X` 6.000.000 thu ngày 10/12. Ngày 17/12 khách tải bản quét rõ hơn cùng biên nhận qua kênh khác. Đại lý hiện đã ngừng hoạt động từ 12/12. Hồ sơ quan hệ xác nhận đại lý có ủy quyền thu đúng sản phẩm vào ngày 10/12; bằng chứng giao nhận đang được kiểm tra, chưa có kết luận cuối. Nhân viên đề nghị mở khoản thu mới, rồi bác cả hai vì đại lý không còn hoạt động.

Chỉ ra hai lỗi trong đề nghị. Nêu dữ liệu và bước xử lý đúng mà không tự kết luận khách chắc chắn đã đóng đủ.

<details>
<summary>Đáp án và lập luận</summary>

Lỗi thứ nhất là biến bản quét bổ sung thành sự kiện thu mới, có thể cộng thành 12.000.000 dù chỉ một biên nhận. Lỗi thứ hai là dùng trạng thái sau ngày 12/12 để phủ nhận ủy quyền ngày 10/12.

Gắn bản quét vào hồ sơ `DS-X` và sự kiện liên quan `BN-X`, giữ nguồn và ngày nhận bản bổ sung. Tra cứu bản ủy quyền tại ngày 10/12, tiếp tục kiểm tra tính xác thực biên nhận và giao nhận. Người có thẩm quyền mới phê duyệt công nhận, công nhận một phần hoặc kết luận khác dựa trên hồ sơ. Sự tồn tại của ủy quyền đúng ngày là dữ kiện cần, không thay thế bằng chứng khách thực giao tiền.

</details>

### Bài 5. Bàn giao quyền lợi trong khi đại lý còn phải chuyển

Đây là ca độc lập. Theo quyết định có thẩm quyền, bên mua đã hoàn tất phí của hợp đồng `HD-Q` ngày 08/12/2026 qua đại lý đúng phạm vi; đại lý còn phải chuyển 3.000.000. Sự kiện xảy ra 11/12. Phiên bản `V1` có hiệu lực đến hết 31/12 quy định hạn mức chung năm 80.000.000; thay đổi tăng lên 120.000.000 chỉ có hiệu lực từ 01/01/2027. Hồ sơ được xử lý tháng 01/2027. Không có tái lập hạn mức. Theo quy tắc giả lập của `V1`, hạn mức còn có thể giữ mới phải trừ 10.000.000 đã trả và 20.000.000 đã giữ cho hồ sơ khác. Yêu cầu mới có số đủ điều kiện sơ bộ sau khấu trừ là 60.000.000, chưa giữ chỗ; đã xác minh không trùng hồ sơ trước.

1. Có được tự từ chối vì thiếu chuyển nộp 3.000.000 không?
2. Dùng phiên bản và số hạn mức nào?
3. Tính phần còn có thể giữ mới theo quy tắc giả lập; nêu điểm chưa đồng nghĩa một quyết định trả tiền cuối cùng.

<details>
<summary>Đáp án và lập luận</summary>

1. Không tự từ chối theo lý do đó. Nghĩa vụ khách đã có quyết định công nhận; 3.000.000 là phần phải theo dõi từ đại lý. Hồ sơ quyền lợi vẫn phải được đánh giá đầy đủ.
2. Dùng `V1` tại ngày sự kiện 11/12, hạn mức 80.000.000; không dùng 120.000.000 chỉ vì xử lý sau 01/01.
3. Phần còn có thể giữ mới là `80.000.000 - 10.000.000 - 20.000.000 = 50.000.000`. Với số đủ điều kiện sơ bộ 60.000.000, không giữ thêm quá 50.000.000 theo giả định này. Đây là kiểm soát hạn mức, chưa thay thế toàn bộ kiểm tra phạm vi, chứng từ, điều kiện, phê duyệt và quyết định chi trả cuối cùng.

Khoản đại lý thiếu 3.000.000 không cộng vào hoặc trừ khỏi hạn mức quyền lợi 80.000.000 theo phép tính tùy ý. Hai đối tượng quản lý khác nhau phải được giữ riêng.

</details>

## 15. Câu hỏi tự kiểm tra

1. Vì sao “doanh nghiệp chưa có tiền trong ngân hàng” chưa đủ để kết luận khách chưa đóng phí?
2. Bốn lớp giao nhận, nghĩa vụ khách, chuyển nộp và thực nhận giúp tránh lỗi nào?
3. Tại sao cần kiểm tra ủy quyền tại ngày thu, không chỉ ngày đối soát?
4. Trong lô chuyển gộp, điều gì phân biệt một căn cứ phân bổ với phép cộng trùng số tiền?
5. Một ảnh biên nhận gửi lại rõ hơn có làm tăng số phí đã thu không?
6. Vì sao một cam kết chuyển tiền không làm giảm số còn phải chuyển?
7. Khi nhận tiền đại lý chuyển bù, vì sao không ghi như lần khách đóng mới?
8. Bản bàn giao cho bộ phận quyền lợi cần những mốc và phiên bản nào?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Còn phải xác minh việc thu qua đại lý, phạm vi ủy quyền, bằng chứng và căn cứ hợp đồng; nghĩa vụ đại lý chuyển về và nghĩa vụ khách không phải cùng một kết luận.
2. Tránh ghi tiền ngân hàng giả, nhắc khách nộp lại sai, đóng thiếu của đại lý quá sớm hoặc dùng một dòng tiền hai lần.
3. Quan hệ đại lý có thể đã thay đổi; dữ kiện hiện tại không mô tả đầy đủ quyền thu trong quá khứ.
4. Căn cứ phải nối được giao dịch với từng khoản thu bằng bảng kê hoặc bằng chứng đáng tin cậy đã được xác minh. Tổng bằng nhau chỉ hỗ trợ đối chiếu.
5. Không. Đó có thể là bằng chứng bổ sung của cùng sự kiện thu, cần liên kết và kiểm tra trùng.
6. Cam kết không chứng minh tiền đã vào doanh nghiệp hoặc nghĩa vụ đã được điều chỉnh hợp lệ.
7. Khách đã được công nhận khoản đóng gốc; lần chuyển bù giảm chênh lệch của đại lý. Ghi khách đóng mới sẽ tạo thừa phí và sai lịch sử.
8. Ngày khách giao, kỳ phí, quyết định công nhận, ngày hiệu lực nghiệp vụ của quyết định, ngày sự kiện và phiên bản hợp đồng tại ngày đó; kèm các ảnh hưởng còn chờ xem xét.

</details>

## 16. Checklist nghiệm thu đặc tả

- [ ] Xác định bên mua, người nộp thực tế, người được bảo hiểm và người thụ hưởng riêng.
- [ ] Lưu được tổ chức đại lý chịu trách nhiệm và cá nhân trực tiếp thu.
- [ ] Kiểm tra phạm vi ủy quyền theo sản phẩm và ngày giao nhận.
- [ ] Tách sự kiện thu, công nhận nghĩa vụ khách, chuyển nộp và tiền thực nhận.
- [ ] Không tự tạo tiền ngân hàng khi công nhận khoản phí qua đại lý.
- [ ] Mỗi bằng chứng có nguồn, mốc tiếp nhận và liên kết sự kiện cần chứng minh.
- [ ] Bản bổ sung và yêu cầu đa kênh không làm tăng tiền thu trùng.
- [ ] Phân biệt thời điểm giao, đến hạn, chuyển nộp, thực nhận và quyết định.
- [ ] Hạn chuyển có lịch, mốc chốt và căn cứ áp dụng rõ ràng.
- [ ] Lô chuyển gộp có căn cứ gắn từng khoản, không chỉ khớp tổng.
- [ ] Tổng gắn không vượt số tiền thực nhận còn khả dụng.
- [ ] Tiền chờ gắn được hiển thị riêng để không cộng trùng số thiếu.
- [ ] Hoa hồng và bù trừ không tự làm mất phần phí còn phải chuyển.
- [ ] Cam kết chuyển không được ghi như tiền đã nhận.
- [ ] Chuyển bổ sung và thông báo lặp không tạo lần đóng mới của khách.
- [ ] Quyết định sai được thay thế có lịch sử, không xóa chứng cứ cũ.
- [ ] Xử lý đảo tiền có liên kết đúng phần đối soát và rà soát ảnh hưởng.
- [ ] Hồ sơ quyền lợi dùng phiên bản tại ngày sự kiện, không tự từ chối vì chênh lệch đại lý.
- [ ] Yêu cầu trùng và hạn mức dùng chung được kiểm soát ở luồng quyền lợi theo sản phẩm.
- [ ] Điều kiện đóng hồ sơ được kiểm tra đến từng khoản, có người chịu trách nhiệm và thông báo phù hợp.

## 17. Kết luận

Đối soát phí qua đại lý kết thúc khi có thể giải thích được **khách đã giao gì, nghĩa vụ nào được công nhận, đại lý còn phải chuyển gì và doanh nghiệp đã nhận tiền nào**. Khớp tổng chỉ là một bước. Bản đặc tả tốt giữ được bằng chứng theo từng khoản, cho phép giải quyết quyền lợi và thu hồi tiền đúng luồng, đồng thời không dùng kết quả hôm nay để viết lại các sự kiện đã thực sự xảy ra.

## 18. Tài liệu tham khảo

Các nguồn chính thức sau được kiểm tra ngày 17/12/2026. Nội dung pháp lý được diễn giải ngắn để đặt ranh giới nghiệp vụ; mọi bộ số liệu, mã trạng thái, thời hạn chuyển và quy tắc ví dụ trong bài là giả lập hoặc đề xuất thiết kế cần được phê duyệt trước khi áp dụng thực tế.

1. [Văn bản hợp nhất 31/VBHN-VPQH — Luật Kinh doanh bảo hiểm](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf#page=70), trọng tâm Điều 128–129 về hoạt động đại lý.
2. [Bộ Tài chính — Trả lời về phản ánh liên quan đến phí bảo hiểm qua đại lý](https://portal.mof.gov.vn/hoidapcstc/home/cthoidap/163064), dùng phần trả lời chính thức; không dùng lời phản ánh làm kết luận đã được xác minh.
3. [Bộ Khoa học và Công nghệ — Luật Giao dịch điện tử số 20/2023/QH15](https://mst.gov.vn/van-ban-phap-luat/24987.htm), trọng tâm Điều 11 về giá trị chứng cứ của thông điệp dữ liệu.
