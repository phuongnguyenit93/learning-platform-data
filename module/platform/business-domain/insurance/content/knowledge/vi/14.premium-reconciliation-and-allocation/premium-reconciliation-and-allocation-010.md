# Tình huống đối soát phát hiện thu trùng sau khi hợp đồng có hiệu lực

> **Trọng tâm:** Phát hiện hai khoản tiền cho cùng một kỳ phí không có nghĩa phải hủy hiệu lực hợp đồng rồi phát hành lại. BA bảo hiểm phải xác định tiền nào thực sự tồn tại, nghĩa vụ nào đã được thanh toán hợp lệ và phần nào được phép hoàn, đồng thời giữ đúng căn cứ giải quyết quyền lợi tại ngày xảy ra sự kiện.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt thông báo bị gửi lặp, khoản thu thật bị lặp và một khoản tiền bị phân bổ hai lần.
- Dựng lại chuỗi bằng chứng từ giao dịch ngân hàng đến biên nhận, phân bổ phí và quyết định hiệu lực.
- Chọn đúng phần tiền cần xử lý mà không làm mất phần phí đang duy trì hợp đồng hợp lệ.
- Đặc tả quy trình hoàn tiền có xác minh người nhận, giữ quyền sử dụng nguồn và đối soát kết quả cuối.
- Tách quyết định sửa tiền khỏi quyết định về phạm vi bảo hiểm, phiên bản hợp đồng và quyền lợi.
- Kiểm soát hồ sơ bổ sung, hồ sơ trùng và nhiều hồ sơ cùng sử dụng một hạn mức quyền lợi.
- Viết tiêu chí nghiệm thu cho ca thu trùng phát hiện muộn, kể cả hoàn tiền mất phản hồi và giao dịch đến sai thứ tự.

## 1. Phạm vi và câu hỏi cần giải quyết

Bài học đặt người học vào giai đoạn sau phát hành: hợp đồng đã được chấp nhận, một kỳ phí đã được ghi nhận, rồi đối soát phát hiện dấu hiệu thu hai lần. Mục tiêu không phải nhắc lại quy trình thu phí thông thường, mà là ra quyết định sửa sai có kiểm soát khi nhiều bộ phận đã sử dụng thông tin “đã đóng phí”.

Một thông báo trên màn hình có thể dẫn đến bốn câu hỏi rất khác nhau:

1. Khách hàng có thực sự bị ghi nợ hai lần hay chỉ nhận hai thông báo?
2. Doanh nghiệp đã thực nhận bao nhiêu, qua nguồn nào và với kết quả cuối nào?
3. Sau khi loại bỏ ghi nhận sai, kỳ phí làm căn cứ duy trì hợp đồng còn được thanh toán đủ hay không?
4. Những hồ sơ quyền lợi đã tiếp nhận có thực sự bị ảnh hưởng, hay chỉ cần nhận một thông tin điều chỉnh hành chính?

Không được dùng một thao tác “hủy giao dịch” để trả lời cả bốn câu hỏi. Nếu sai ở lớp nhận thông báo, xử lý ở lớp thông báo. Nếu có hai khoản tiền thật, phải xử lý quyền sử dụng khoản dư và kết quả chi trả. Nếu sai ở phân bổ, điều chỉnh liên kết phân bổ. Nếu dữ kiện hiệu lực thay đổi thật, chuyển người có thẩm quyền đánh giá theo điều khoản, không để màn hình đối soát tự suy diễn.

Điều 17 và Điều 20 Luật Kinh doanh bảo hiểm đề cập các nội dung về phí, hiệu lực, quyền lợi trong hợp đồng và việc thu phí theo thỏa thuận. Điều đó là điểm xuất phát để BA tìm đúng hồ sơ hợp đồng, không phải một quy tắc cho phép tự động nhân đôi quyền lợi hoặc hủy hợp đồng khi phát hiện tiền trùng. [Luật Kinh doanh bảo hiểm, bản hợp nhất 31/VBHN-VPQH](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf#page=11).

**Giới hạn của bài:** Các mã, ngày, mức phí, hạn mức, mức khấu trừ, cách tính quyền lợi và quy tắc hoàn trong tình huống dưới đây đều là giả lập để luyện phân tích. Không suy rộng thành quy tắc chung của một doanh nghiệp hay mọi sản phẩm. Việc hạch toán, xử lý chứng từ và quyết định pháp lý cụ thể phải đi theo quy định áp dụng và người có thẩm quyền.

## 2. Nhận diện đúng loại trùng trước khi chọn cách sửa

### 2.1. Cùng số tiền chưa đủ để kết luận

Hai dòng cùng số hợp đồng, cùng số tiền và gần cùng thời gian chỉ là dấu hiệu để điều tra. Một gia đình có thể đóng cho hai kỳ khác nhau; một giao dịch có thể được gửi qua nhiều bản tin; cùng một khoản chuyển tiền có thể có mã ở ngân hàng và mã khác ở đối tác thu hộ.

| Hiện tượng | Sự thật cần kiểm tra | Kết luận có thể có | Hành động phù hợp |
|---|---|---|---|
| Hai thông báo thành công có cùng tham chiếu nguồn | Có bao nhiêu khoản tiền thật theo nguồn đối chiếu? | Một khoản thu, hai lần báo | Giữ một khoản thu; liên kết bản tin lặp, không tạo hoàn tiền |
| Hai tham chiếu khác nhau, cùng kỳ phí | Cả hai đã được xác nhận tiền thật? Có chỉ định khác? | Hai khoản thu thật cho cùng nghĩa vụ | Giữ nghĩa vụ đã thanh toán hợp lệ; xác minh xử lý khoản dư |
| Một khoản thu nhưng hai phân bổ cùng sử dụng toàn bộ tiền | Số dư nguồn có bị âm hoặc cùng một phần bị sử dụng hai lần? | Trùng phân bổ | Điều chỉnh phân bổ sai; chưa chắc có tiền để hoàn |
| Khách có hai dòng ghi nợ nhưng doanh nghiệp chỉ thấy một khoản nhận | Khoản còn lại đang chờ, đã hoàn, bị giữ hay đi qua đối tác nào? | Chưa rõ kết quả thanh toán | Mở tra soát theo nguồn; chưa cam kết đã có đủ tiền để hoàn |
| Hai khoản thu giống nhau nhưng cho hai hợp đồng | Chỉ định và tư cách người nộp của từng khoản | Có thể hoàn toàn hợp lệ | Không gộp chỉ vì số tiền bằng nhau |
| Khoản thu thứ hai là phí của yêu cầu tăng quyền lợi đã duyệt | Yêu cầu, phiên bản, ngày áp dụng và phí tương ứng | Không phải thu trùng của kỳ cũ | Giữ đúng liên kết; không lấy để hoàn cho khiếu nại kỳ cũ |

Bằng chứng về hai dòng ghi nợ từ phía khách rất quan trọng nhưng không tự chứng minh doanh nghiệp đã có hai nguồn khả dụng. Ngược lại, việc hệ thống nội bộ mới ghi một biên nhận cũng không đủ phủ nhận khoản thu thứ hai nếu dữ liệu ngân hàng đã xác nhận hai khoản nhận.

### 2.2. Các định danh phải được giữ riêng

- **Lần yêu cầu thanh toán:** ý định thực hiện một khoản thanh toán qua một kênh.
- **Tham chiếu thanh toán bên ngoài:** mã của ngân hàng hoặc đối tác, luôn đi kèm tên nguồn và phạm vi định danh.
- **Khoản thu nội bộ:** đại diện cho một dòng tiền thật đã được xác minh theo quy tắc.
- **Biên nhận:** xác nhận nghiệp vụ về việc tiếp nhận tiền; không phải mọi biên nhận đều tương ứng một khoản ngân hàng mới.
- **Phân bổ:** quyết định dùng một phần nguồn tiền cho một nghĩa vụ cụ thể.
- **Kỳ phí:** nghĩa vụ theo hợp đồng, loại phí, thời kỳ và phiên bản tính phí.
- **Hồ sơ xử lý thu trùng:** tập hợp bằng chứng và quyết định sửa sai; không phải một nguồn tiền.
- **Lệnh hoàn:** chỉ thị chi tiền với số tiền, nguồn và người nhận đã được duyệt.

Ví dụ, `BANK-A/TX-7101` và `PARTNER-B/RC-9008` có thể cùng chỉ một chuyển tiền nếu có bảng liên kết được đối tác xác nhận. Không được gộp chỉ vì trùng chuỗi ký tự, cũng không được coi là hai nguồn chỉ vì mã ở hai hệ thống khác nhau.

## 3. Chủ thể, thẩm quyền và dữ liệu được phép xem

Một người gọi điện báo “tôi bị thu hai lần” có thể là bên mua, người được bảo hiểm, người nộp hộ hoặc người được ủy quyền. Người nhận hoàn không được suy ra từ người đang nói chuyện hoặc từ người thụ hưởng của hợp đồng.

| Vai trò | Cần xác minh trong hồ sơ | Điều không được mặc định |
|---|---|---|
| Bên mua bảo hiểm | Quyền liên quan đến hợp đồng và chỉ định sử dụng phí | Luôn sở hữu mọi tài khoản đã nộp tiền |
| Người được bảo hiểm | Đối tượng được bảo vệ và quyền lợi tương ứng | Tự động có quyền đổi nơi nhận hoàn phí |
| Người thụ hưởng | Quyền nhận quyền lợi theo chỉ định và điều khoản | Được nhận mọi khoản hoàn thu trùng |
| Người nộp tiền thực tế | Nguồn chuyển, bằng chứng và tư cách nộp hộ | Có quyền hủy hợp đồng hoặc thay đổi quyền lợi |
| Người lập phương án | Bằng chứng, số tiền và căn cứ xử lý | Tự duyệt mọi khoản chi do mình lập |
| Người duyệt | Phạm vi được duyệt, giới hạn và lý do quyết định | Có thể bỏ qua kết quả tra soát đang mâu thuẫn |
| Bộ phận quyền lợi | Dữ kiện hiệu lực và quyền lợi cần thiết cho hồ sơ | Phải chờ mọi điều chỉnh tiền hoàn tất mới được tiếp tục |

Trong thiết kế giả lập của bài, khoản dư được xem xét hoàn về tài khoản nguồn đã xác minh. Đây là quy tắc kiểm soát của ca, không phải khẳng định pháp luật luôn bắt buộc mọi khoản hoàn về tài khoản nguồn. Nếu phải dùng người nhận khác, cần một nhánh riêng có căn cứ, hồ sơ, thẩm quyền và kiểm tra bổ sung; không sửa nhanh số tài khoản trên lệnh cũ đã duyệt.

Thông tin gửi cho người nộp hộ chỉ nên đủ để giải thích khoản tiền của họ. Không kèm toàn bộ hồ sơ sức khỏe, tên người thụ hưởng hoặc lịch sử quyền lợi nếu không có căn cứ chia sẻ. Gói bàn giao giữa các bộ phận cũng phải giới hạn theo nhiệm vụ.

## 4. Bộ bằng chứng để tái dựng sự kiện

### 4.1. Đối soát ba phía, thêm quyết định hiệu lực

Hồ sơ tối thiểu cần nối được ba phía tiền và một phía bảo hiểm:

| Nhóm | Nội dung cần có | Câu hỏi được trả lời |
|---|---|---|
| Ngân hàng hoặc đối tác thu | Tham chiếu, số tiền gốc, loại tiền, tài khoản liên quan đã che bớt, thời điểm, trạng thái cuối, khoản thu hồi hoặc hoàn | Có bao nhiêu dòng tiền thật? |
| Thu phí và biên nhận | Mã khoản thu, kênh, người nộp, liên kết tham chiếu ngoài, nội dung chỉ định, chứng từ | Tiền được doanh nghiệp nhận diện thế nào? |
| Phân bổ phí | Mã phân bổ, nguồn, số tiền, hợp đồng, kỳ phí, loại phí, phiên bản nghĩa vụ, lịch sử đảo | Tiền đang được dùng cho nghĩa vụ nào? |
| Quản lý hợp đồng | Chấp nhận bảo hiểm, điều kiện áp dụng, phiên bản, thời điểm hiệu lực, lịch sử thay đổi | Hợp đồng có căn cứ hiệu lực độc lập nào? |
| Hoàn tiền và tra soát | Hồ sơ yêu cầu, phê duyệt, quyền sử dụng nguồn, lệnh hoàn, kết quả cuối | Khoản dư đã được xử lý đến đâu? |
| Quyền lợi liên quan | Mã sự kiện, ngày sự kiện, phiên bản áp dụng, hồ sơ đã trả hoặc đang xử lý | Điều chỉnh này có ảnh hưởng thực tế gì? |

Trang hướng dẫn thanh toán của Manulife minh họa sự phân biệt giữa chứng từ thanh toán của khách và xác nhận phí đã được ghi nhận vào hợp đồng. Bài học rút ra cho đặc tả là lưu cả bằng chứng ở nguồn thu và bằng chứng ghi nhận nội bộ, thay vì coi một ảnh chụp là toàn bộ chuỗi xác nhận. Hướng dẫn đó thuộc quy trình riêng của doanh nghiệp này. [Hướng dẫn thanh toán phí bảo hiểm của Manulife](https://www.manulife.com.vn/vi/dich-vu/cac-kenh-dong-phi-bao-hiem.html).

### 4.2. Các mốc thời gian không được nhập làm một

Phải phân biệt thời điểm khách tạo lệnh, ngân hàng xác nhận, doanh nghiệp ghi nhận, phân bổ có hiệu lực, chấp nhận bảo hiểm, hợp đồng bắt đầu hiệu lực và phát hiện sai sót. Ngày nhập file đối soát không thay thế ngày tiền đến; ngày phát hiện thu trùng không tự trở thành ngày hủy hiệu lực.

Khi thông tin đến muộn, lưu cả **thời điểm sự kiện có hiệu lực** và **thời điểm hệ thống biết sự kiện**. Đây là yêu cầu để giải thích lịch sử, không phải quyền tùy tiện lùi ngày. Mọi điều chỉnh thời điểm có ảnh hưởng đến hợp đồng phải có bằng chứng và người chịu trách nhiệm.

Nếu hai nguồn có thời điểm khác nhau, phương án phải giải thích nguồn nào được dùng làm căn cứ cho kỳ phí và vì sao. Quy tắc “giữ giao dịch đến trước” có thể là một chính sách vận hành, nhưng không thay thế đánh giá tính hợp lệ, chỉ định thanh toán hoặc điều khoản hợp đồng.

## 5. Các bất biến cần bảo vệ trong suốt quá trình

### 5.1. Không tự tạo hoặc làm mất tiền

Với một nguồn tiền, dùng cùng một quy ước từ đầu đến cuối:

```text
Tiền gốc thực nhận đã xác minh
= Phân bổ còn hiệu lực
+ Tiền chưa phân bổ còn giữ
+ Hoàn đã chi thành công
+ Thu hồi nguồn đã được xác nhận
```

Công thức dùng số gốc trước hoàn và thu hồi; không dùng số ròng rồi cộng lại khoản đã trừ. Nếu có chuyển tiền ra một đích hợp lệ khác, phải mở đúng thành phần riêng và tránh tính lại như một khoản hoàn. Các khoản phí dịch vụ, quy đổi ngoại tệ và bù trừ cần mô hình riêng; ca chính giả định không có các yếu tố này.

**Giữ quyền sử dụng nguồn** là việc dành một phần số dư cho phương án đang xử lý để không bị một yêu cầu khác lấy mất. Số giữ quyền là tập con của tiền chưa phân bổ, không phải một khoản tiền mới được cộng vào tổng bảo toàn.

```text
Khả dụng cho yêu cầu mới
= Tiền chưa phân bổ còn giữ
- Phần đã dành cho các phương án chưa kết thúc
```

Một lệnh hoàn đã gửi nhưng chưa rõ kết quả chưa được tính là hoàn thành công. Tuy vậy, phần tiền tương ứng phải tiếp tục bị giữ quyền; không được vừa gửi lại một lệnh độc lập vừa cho phân bổ kỳ sau.

### 5.2. Một nghĩa vụ không được hoàn tất hai lần bằng cùng phần tiền

Việc một kỳ phí có trạng thái “đã đủ” không chứng minh phân bổ đúng. Cần tổng phân bổ hợp lệ cho từng loại phí và thời kỳ, kiểm tra nguồn không bị sử dụng vượt số đã có. Nếu khoản thứ hai bị tự động gán cho kỳ chưa đến hạn, phải xem có chỉ định và điều khoản cho phép hay không.

### 5.3. Chỉ bỏ phần sai, không làm đổ phần đúng

Sửa một phân bổ kỳ sau không đồng nghĩa đảo cả khoản thu đầu tiên, biên nhận đầu tiên hoặc quyết định phát hành. Nếu còn một khoản phí hợp lệ đáp ứng đầy đủ căn cứ của hợp đồng, phương án sửa phải thể hiện rõ phần đó được giữ nguyên.

Nếu điều tra phát hiện khoản từng được xem là hợp lệ thực ra chưa tồn tại hoặc đã bị thu hồi, đây là dữ kiện mới đáng kể. Khi đó cần đánh giá lại theo quy trình có thẩm quyền; không duy trì kết luận “không ảnh hưởng” chỉ vì đã dùng kết luận đó ở ca chính.

## 6. Quy trình xử lý có hai luồng liên kết nhưng không nhập một

```mermaid
flowchart TD
    A["Nhận dấu hiệu thu trùng"] --> B["Mở một hồ sơ và liên kết bằng chứng"]
    B --> C{"Xác minh được số khoản thu thật?"}
    C -->|"Chưa"| D["Tra soát nguồn; giữ phạm vi tiền tranh chấp"]
    D --> C
    C -->|"Rồi"| E{"Chỉ có thông báo hoặc ghi nhận lặp?"}
    E -->|"Có"| F["Sửa ghi nhận sai; không tạo hoàn tiền thật"]
    E -->|"Không"| G["Xác định khoản hợp lệ và khoản dư"]
    G --> H["Kiểm tra phân bổ và nguồn còn khả dụng"]
    H --> I{"Đủ căn cứ hoàn?"}
    I -->|"Chưa"| J["Bổ sung hồ sơ hoặc xử lý xung đột nguồn"]
    J --> H
    I -->|"Đủ"| K["Duyệt; giữ quyền nguồn; gửi lệnh hoàn"]
    K --> L{"Kết quả cuối đã rõ?"}
    L -->|"Chưa"| M["Tra cứu cùng lệnh; không chi lần hai"]
    M --> L
    L -->|"Rồi"| N["Đối soát tiền và thông báo kết quả"]
    G --> O["Đánh giá ảnh hưởng phí và hiệu lực"]
    F --> O
    O --> P["Bàn giao dữ kiện đúng cho hồ sơ quyền lợi"]
    N --> Q["Đủ bằng chứng; bàn giao rõ việc còn mở thì đóng hồ sơ"]
    P --> Q
```

Luồng tiền trả lời có bao nhiêu tiền được phép hoàn và tiền đã đến người nhận chưa. Luồng bảo hiểm trả lời có thay đổi căn cứ hiệu lực hoặc quyền lợi không. Hai luồng cùng dùng bằng chứng nhưng có trạng thái, người chịu trách nhiệm và tiêu chí kết thúc riêng.

Nguyên tắc sửa sai đúng khâu được nêu trong Điều 6 văn bản hợp nhất về dịch vụ thanh toán không dùng tiền mặt. Khi thiết kế kết nối, BA cần phân ranh việc điều chỉnh ở ngân hàng, đối tác và sổ nội bộ; không biến thao tác nội bộ thành xác nhận rằng ngân hàng đã hoàn. Các thời hạn tra soát của dịch vụ thanh toán cũng không được tự gán thành thời hạn hoàn phí chung của mọi sản phẩm bảo hiểm. [Văn bản hợp nhất 75/VBHN-NHNN, Điều 6](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/7/75-vbhn-nhnn.signed.pdf#page=6).

## 7. Ví dụ hoàn chỉnh: hai khoản 12 triệu sau một quyết định phát hành

### 7.1. Dữ kiện hợp đồng và giả định của ca

Mọi dữ kiện trong mục này là giả lập. Ca chỉ xem xét khoản thu trùng, không có tranh chấp về việc chấp nhận bảo hiểm hay tính xác thực của hồ sơ tham gia.

| Thuộc tính | Dữ kiện |
|---|---|
| Hợp đồng | `HD-2611-073` |
| Bên mua | Chị Lan |
| Người được bảo hiểm | Anh Minh |
| Người nộp hai khoản trong ca chính | Chị Lan, cùng một tài khoản đã được xác minh |
| Người thụ hưởng | Theo chỉ định riêng của quyền lợi tương ứng; không dùng để xác định người nhận hoàn khoản thu trùng |
| Phiên bản | `V1`, hiệu lực từ 00:00 ngày 01/11/2026 |
| Quyết định chấp nhận | Ngày 31/10/2026; các điều kiện phát hành khác đều đã hoàn tất |
| Nghĩa vụ kỳ đầu `KY-01` | 12.000.000 đồng: phí chính 8.000.000 và phí bổ trợ sức khỏe 4.000.000 |
| Kỳ phí tiếp theo | `KY-02`, đến hạn 01/11/2027; chưa có yêu cầu đóng trước trong ca |
| Quy tắc phân bổ của ca | Kỳ đầu đã đủ thì khoản tiền tiếp theo chờ chỉ định; không tự chuyển thành phí kỳ sau hoặc phí đóng thêm |
| Quy tắc hoàn của ca | Khoản dư chỉ hoàn sau xác minh, phê duyệt và kiểm tra nguồn; hoàn về tài khoản nguồn đã xác minh |
| Phí dịch vụ và lãi | Không có trong phép tính giả lập |

Căn cứ hiệu lực của `V1` đã được bộ phận có thẩm quyền xác nhận trên cơ sở hồ sơ chấp nhận và kỳ phí đầu được đáp ứng bằng nguồn `R1`. Không suy ra hiệu lực chỉ từ thời điểm ngân hàng nhận tiền.

### 7.2. Dòng thời gian và sai sót

| Mốc | Sự kiện | Bằng chứng hoặc tác động |
|---|---|---|
| 31/10, 10:00 | `TX-7101` được xác nhận nhận 12.000.000 | Tạo khoản thu `R1`, biên nhận `BN1` |
| 31/10, 10:10 | Phân bổ `A1` từ `R1` cho `KY-01` | 8.000.000 phí chính và 4.000.000 phí bổ trợ |
| 31/10, 16:00 | Hồ sơ được chấp nhận phát hành | Lưu quyết định và điều kiện hiệu lực |
| 01/11, 00:00 | `V1` bắt đầu có hiệu lực | Dựa trên căn cứ đã hoàn tất của ca |
| 01/11, 09:00 | Một lệnh thu tự động chưa được hủy tiếp tục thu 12.000.000 | Ngân hàng xác nhận `TX-7102`, tạo nguồn thật `R2` |
| 01/11, 09:05 | Bộ xử lý cũ thấy kỳ đầu đã đủ nên gán toàn bộ `R2` cho `KY-02` | Tạo phân bổ sai `A2`, không có chỉ định đóng trước |
| 03/11, 08:30 | Đối soát phát hiện hai khoản cùng mục đích kỳ đầu | Mở hồ sơ `TR-073` |
| 03/11, 09:00 | Bản sao file ngân hàng gửi lại chứa `TX-7102` | Là dữ liệu lặp của `R2`, không phải nguồn thứ ba |
| 03/11, 14:00 | Xác minh đủ nguồn, chỉ định và thẩm quyền | Chốt đề xuất giữ `R1/A1`, sửa `A2`, hoàn `R2` |

Trước sửa, tổng tiền thật là 24.000.000 đồng. Kỳ đầu đã đủ 12.000.000; kỳ sau đang bị hiển thị đã đóng do phân bổ sai. Việc màn hình đang hiển thị “hai kỳ đã đóng” không làm cho yêu cầu đóng trước trở thành hợp lệ.

### 7.3. Phương án được duyệt và các mốc tiền

Phương án `PA-073-01` không hủy hợp đồng, không đảo `R1/A1`, không thay đổi ngày hiệu lực `V1`. Phương án thực hiện:

1. Gắn toàn bộ chứng từ và dòng nhập lặp vào `TR-073`.
2. Xác nhận chỉ có hai nguồn tiền thật `R1` và `R2`.
3. Giữ `A1` thanh toán đủ `KY-01`; điều chỉnh `A2` bằng bản ghi đảo có liên kết và lý do.
4. Đưa 12.000.000 của `R2` về tiền chưa phân bổ, đồng thời dành quyền sử dụng cho phương án hoàn đã duyệt.
5. Tạo lệnh `HT-073-01` 12.000.000 về tài khoản nguồn đã xác minh.
6. Chỉ ghi hoàn thành công sau kết quả cuối và đối chiếu; cập nhật xác nhận kỳ sau chưa được thanh toán.
7. Bàn giao kết luận ảnh hưởng cho quản lý hợp đồng và hồ sơ quyền lợi.

| Mốc xử lý | Tiền gốc thật | Phân bổ còn hiệu lực | Chưa phân bổ còn giữ | Hoàn thành công | Phần giữ quyền trong số chưa phân bổ |
|---|---:|---:|---:|---:|---:|
| Trước sửa | 24.000.000 | 24.000.000 | 0 | 0 | 0 |
| Đã đảo `A2` và dành nguồn | 24.000.000 | 12.000.000 | 12.000.000 | 0 | 12.000.000 |
| Đã gửi `HT-073-01`, chưa rõ kết quả | 24.000.000 | 12.000.000 | 12.000.000 | 0 | 12.000.000 |
| Hoàn được xác nhận thành công | 24.000.000 | 12.000.000 | 0 | 12.000.000 | 0 |

Mỗi dòng thỏa `tiền gốc = phân bổ + chưa phân bổ + hoàn thành công`. Không cộng cột giữ quyền vào vế phải. Không ghi âm `R2` chỉ để làm tổng sổ giảm về 12 triệu, vì khoản thu 12 triệu đó đã thực sự xảy ra và phải còn lịch sử.

Sau khi hoàn, `KY-01` vẫn đủ từ `R1`, `KY-02` chưa được đóng và hợp đồng giữ căn cứ hiệu lực đã xác nhận của `V1`. Kết luận này áp dụng cho các dữ kiện đã kiểm tra của ca, không phải công thức rằng mọi vụ thu trùng đều không ảnh hưởng hợp đồng.

### 7.4. Ba quyết định thiết kế và lý do

**Quyết định 1: Điều chỉnh đúng `A2`, không hủy toàn bộ hồ sơ thu.** Hai khoản thật và hai liên kết phân bổ khác nhau có thể được giải thích riêng. Nếu dùng một nút hủy gộp, kỳ đầu có thể bị chuyển thành thiếu phí dù `R1` vẫn hợp lệ. Bản ghi đảo liên kết `A2` giữ được lịch sử kỳ sau bị ghi sai và cho phép đối chiếu lại.

**Quyết định 2: Dành nguồn `R2` trước khi gửi hoàn.** Giữa lúc lập đề xuất và lúc ngân hàng xử lý, một quy trình khác có thể tự phân bổ `R2` cho kỳ tiếp theo hoặc cho một yêu cầu thay đổi hợp đồng. Giữ quyền nguồn ngăn hai nghiệp vụ cùng hứa sử dụng 12 triệu; kiểm tra lại tại điểm chốt tránh phê duyệt trên số dư cũ.

**Quyết định 3: Bàn giao kết luận ảnh hưởng bằng dữ kiện, không chỉ bằng nhãn “đã hoàn”.** Bộ phận quyền lợi cần biết `R1` vẫn đủ kỳ đầu và không có thay đổi hiệu lực, chứ không cần suy luận từ một dòng chi hoàn. Điều này tránh vừa trì hoãn hồ sơ không liên quan, vừa tránh bỏ sót trường hợp nguồn được giữ lại sau đó bị thu hồi thật.

### 7.5. Ba nhánh ngoại lệ độc lập

Các nhánh dưới đây là thay thế cho một phần dữ kiện ca chính, không cộng dồn kết quả tiền với nhau.

**Nhánh A: Chỉ một khoản thu thật.** Ngân hàng xác nhận `TX-7102` chỉ là tham chiếu hiển thị khác của `TX-7101`, không có khoản nhận thứ hai. Tổng tiền thật chỉ 12.000.000. Phải sửa ghi nhận lặp và phân bổ sai đã dùng nguồn không tồn tại; không tạo hoàn 12.000.000 từ tiền của hợp đồng. Giữ hay đánh giá lại hiệu lực dựa trên khoản 12 triệu thật và hồ sơ chấp nhận, không dựa vào số lượng biên nhận.

**Nhánh B: Nguồn `R2` đã bị ngân hàng thu hồi đủ trước khi gửi hoàn.** Giả định `R1/A1` vẫn hợp lệ và `A2` đã được đảo. Khi thu hồi `R2` được xác nhận, tổng gốc vẫn 24.000.000, phân bổ còn 12.000.000, thu hồi nguồn 12.000.000, số chưa phân bổ bằng 0. Không tiếp tục lệnh hoàn từ doanh nghiệp. Đóng nhánh hoàn bằng bằng chứng thu hồi và giải thích khách đã được xử lý qua kênh nguồn; kiểm tra kết quả thực tế thay vì chỉ nhìn yêu cầu thu hồi.

**Nhánh C: Hai người nộp khác nhau.** Giả định `R1` của chị Lan và `R2` của một người thân. Dù mục đích đều ghi cùng hợp đồng, không dùng yêu cầu của chị Lan làm căn cứ duy nhất chuyển toàn bộ `R2` vào tài khoản của chị. Giữ phần tiền tranh chấp ở phạm vi cần thiết, xác minh người nộp, tư cách nộp hộ và căn cứ nhận hoàn theo quy trình. Nếu kỳ đầu vẫn đủ bằng `R1`, không tự khóa mọi quyền lợi chỉ vì chưa hoàn xong tiền của `R2`.

## 8. Liên hệ hồ sơ quyền lợi: không để sửa tiền làm sai trách nhiệm bảo hiểm

### 8.1. Gói kết luận phải trả lời đúng câu hỏi

Thông tin gửi sang bộ phận quyền lợi của ca chính cần nêu:

- Sự kiện bảo hiểm và ngày xảy ra phải được xác định từ hồ sơ riêng.
- Tại ngày sự kiện, phiên bản nào của hợp đồng và quyền lợi có hiệu lực?
- Kỳ phí nào liên quan, nguồn nào vẫn thanh toán hợp lệ sau điều chỉnh?
- Điều chỉnh thu trùng có thay đổi dữ kiện hiệu lực, phạm vi hoặc giới hạn không?
- Nếu không thay đổi, bằng chứng nào hỗ trợ kết luận đó và ai phê duyệt?
- Nếu còn nghi vấn thật sự, nghi vấn cụ thể nằm ở quyền lợi hoặc thời kỳ nào và ai xử lý?

Không dùng một cờ “đang tranh chấp thanh toán” để tự động chặn mọi quyền lợi của mọi người trong hợp đồng. Cũng không bỏ qua bằng chứng mới chỉ vì đã từng kết luận ca tiền không ảnh hưởng. Bất kỳ việc chờ bổ sung hoặc thay đổi quyết định quyền lợi nào phải có căn cứ, phạm vi và người chịu trách nhiệm phù hợp.

### 8.2. Một bộ số liệu quyền lợi độc lập với khoản hoàn

Tiếp tục dùng hợp đồng giả lập của ca chính. Quyền lợi bổ trợ `QL-SK` của anh Minh theo `V1` có các quy tắc giả lập:

| Quy tắc | Giá trị giả lập áp dụng cho ca |
|---|---|
| Kỳ quyền lợi | 01/11/2026 đến hết 31/10/2027 |
| Hạn mức chung cho anh Minh và `QL-SK` trong kỳ | 100.000.000 đồng |
| Mức khấu trừ | 2.000.000 đồng cho một sự kiện, không áp lại cho chứng từ bổ sung của cùng sự kiện |
| Cách tính | Chi phí đủ điều kiện trừ khấu trừ, không vượt hạn mức còn lại; không có đồng chi trả trong ca |
| Phạm vi đã kiểm tra | Các chi phí đưa vào phép tính đều thuộc phạm vi, đáp ứng điều kiện và không bị loại trừ |
| Sự kiện `E0` đã giải quyết | Đã chi 20.000.000 đồng, đã tiêu dùng hạn mức của cùng kỳ |

Thu thêm 12 triệu không làm hạn mức 100 triệu thành 200 triệu. Hoàn 12 triệu từ `R2` cũng không tự trừ 12 triệu vào hạn mức quyền lợi. Sổ phí và sổ quyền lợi có liên hệ về điều kiện hợp đồng nhưng là hai phép bảo toàn khác nhau.

Với sự kiện `E1` xảy ra ngày 02/11/2026, hồ sơ `YC-E1` ban đầu có chi phí đủ điều kiện 38.000.000. Hạn mức trước xét là 80.000.000, nên số được trả của lần đầu là:

```text
Chi phí sau khấu trừ = 38.000.000 - 2.000.000 = 36.000.000
Số được trả = min(36.000.000, 80.000.000) = 36.000.000
Hạn mức còn sau chi = 100.000.000 - 20.000.000 - 36.000.000 = 44.000.000
```

Sau đó khách bổ sung 7.000.000 chi phí đủ điều kiện thuộc chính `E1`. Phải tính lại toàn sự kiện, không coi tệp mới là sự kiện mới:

```text
Tổng chi phí E1 sau bổ sung = 38.000.000 + 7.000.000 = 45.000.000
Tổng quyền lợi E1 trước giới hạn = 45.000.000 - 2.000.000 = 43.000.000
Đã trả cho E1 = 36.000.000
Phần trả thêm = 43.000.000 - 36.000.000 = 7.000.000
Hạn mức còn sau trả thêm = 37.000.000
```

Một yêu cầu độc lập `YC-E2` cho sự kiện khác có chi phí đủ điều kiện 50.000.000 thì sau khấu trừ còn 48.000.000, nhưng tại thời điểm xét sau các khoản trên chỉ được dùng tối đa 37.000.000. Nếu đủ các điều kiện đã giả định, số chi là 37.000.000 và hạn mức còn 0. Không cộng khoản hoàn phí 12 triệu vào phép tính này.

Các phép tính trình bày theo thứ tự đã chốt kết quả. Nếu `YC-E2` và chứng từ bổ sung `E1` cùng chờ xử lý, phải tính cả các khoản giữ quyền hạn mức hợp lệ tại điểm duyệt; không để cả hai bộ phận đều nhìn thấy 44 triệu trống rồi cùng duyệt vượt phần còn lại. Thứ tự ưu tiên xét thuộc quy tắc sản phẩm và quy trình có thẩm quyền, không mặc định theo người bấm nút trước.

### 8.3. Phiên bản đúng theo ngày sự kiện

Giả sử sau đó có phiên bản `V2` với ngày áp dụng 01/12/2026. Một yêu cầu nộp tháng 12 cho sự kiện `E1` tháng 11 vẫn cần tra điều khoản `V1` đã áp dụng tại sự kiện và quy tắc chuyển tiếp nếu có, không lấy phiên bản mới chỉ vì hệ thống đang hiển thị mặc định.

Cần lưu khóa hợp đồng, người được bảo hiểm, quyền lợi, kỳ hạn mức, ngày sự kiện và phiên bản điều khoản áp dụng. Việc tạo phiên bản mới không tự tạo một hạn mức năm mới. Mọi thay đổi về hạn mức hoặc quy tắc chuyển tiếp phải được đặc tả theo điều khoản cụ thể, không suy ra từ số tiền nộp dư.

### 8.4. Hồ sơ trùng và chứng từ bổ sung

Hồ sơ `YC-E1-BS` chỉ là chứng từ bổ sung khi đã xác minh cùng sự kiện, đúng nguồn chi phí và chưa được tính. Nếu khách gửi lại hóa đơn đã có, ghi nhận lần nộp mới nhưng không cộng thêm chi phí đủ điều kiện. Nếu có cùng hóa đơn trong hai yêu cầu khác mã, phải phát hiện quan hệ và chặn dùng lại phần chi phí theo quy tắc áp dụng.

Không chỉ so tên tệp hoặc mã yêu cầu. Cần đối chiếu người được bảo hiểm, cơ sở điều trị, ngày dịch vụ, số chứng từ, khoản mục và liên kết sự kiện; trường hợp chưa rõ cần người có thẩm quyền xác minh. Một tệp bổ sung có thể chứa cả chứng từ mới lẫn bản sao cũ, vì vậy không chọn cách cộng cả tệp hoặc bỏ cả tệp.

## 9. Kiểm soát hoàn tiền, thông báo chậm và cạnh tranh nguồn

### 9.1. Một lệnh mất phản hồi không phải một lần chi thất bại

Sau khi gửi `HT-073-01`, ứng dụng có thể hết thời gian chờ nhưng ngân hàng vẫn xử lý thành công. Trạng thái phù hợp là chưa xác định kết quả cuối, kèm thời điểm gửi, tham chiếu, số tiền và người chịu trách nhiệm tra cứu. Nhân viên mở lại màn hình phải thấy hồ sơ đang có một lệnh chưa kết thúc.

Tra cứu hoặc gửi lại thông điệp kỹ thuật cho cùng một lệnh theo cơ chế đã thỏa thuận khác với tạo một lệnh hoàn nghiệp vụ mới. BA cần đặc tả kết quả kỳ vọng: cùng một quyết định hoàn không được sinh hai lần chi độc lập chỉ vì phản hồi chậm. Cách thực hiện ở hệ thống thanh toán phải được xác nhận với đội tích hợp và đối tác, không chỉ ghi “chống trùng” trong tài liệu.

Khi đã có xác nhận thất bại cuối cùng và đã kiểm tra không có khoản chi thành công, việc thử lại vẫn dùng cùng hồ sơ nghiệp vụ, có liên kết lần thử và kiểm tra nguồn. Không đánh dấu hồ sơ hoàn tất chỉ vì đã tạo được mã yêu cầu gửi đi.

### 9.2. Bản tin đến sai thứ tự

Một thông báo “đã tiếp nhận” đến sau thông báo “thành công” không được kéo lệnh từ thành công về đang chờ. Một bản tin thành công trùng cũng không cộng thêm số tiền hoàn. Nếu có một sự kiện đảo hoặc thu hồi thực sự xảy ra sau thành công, đó là sự kiện mới có bằng chứng, không phải việc sửa trạng thái tùy ý.

Cần nêu nguồn xác nhận cuối được chấp nhận, cách đối chiếu khi nguồn mâu thuẫn và quyền chuyển trạng thái thủ công. Nhật ký phải giữ dữ liệu đầu vào, quyết định đã áp dụng và lý do bỏ qua bản tin lặp. Không sửa nội dung sự kiện gốc để tạo cảm giác chúng luôn đến đúng thứ tự.

### 9.3. Hai yêu cầu cùng muốn dùng `R2`

Giả định trong lúc hoàn, khách gửi thêm yêu cầu dùng 5.000.000 từ `R2` cho một thay đổi hợp đồng. Nếu cả 12 triệu đã được dành cho `HT-073-01`, khả dụng cho yêu cầu mới là 0. Không thể vừa xác nhận hoàn đủ 12 triệu vừa hứa dùng 5 triệu cho quyền lợi khác.

Nếu khách đổi ý trước khi lệnh hoàn được gửi và quy trình cho phép thay đổi, phải thu hồi hoặc thay thế phương án cũ đúng thẩm quyền rồi mới phân bổ lại nguồn. Nếu lệnh đã gửi chưa rõ kết quả, trước tiên xác minh khả năng dừng và kết quả thực tế; lời yêu cầu mới không tự làm cho tiền trở lại khả dụng.

Quyền sử dụng nguồn cần kiểm tra lại ngay tại điểm chốt, không chỉ lúc mở màn hình. Mỗi thay đổi có phiên bản hoặc mốc kiểm tra để người duyệt biết số dư đã khác so với bản đề xuất họ đang xem.

## 10. Bàn giao, thông báo và điều kiện đóng hồ sơ

### 10.1. Bản ghi bàn giao có thể hành động

Một bản ghi ngắn của ca chính có thể có cấu trúc:

```text
Hồ sơ thu trùng: TR-073
Phạm vi: HD-2611-073, KY-01, hai nguồn R1 và R2
Kết luận tiền: hai khoản nhận thật, mỗi khoản 12.000.000
Giữ nguyên: R1/A1 thanh toán đủ KY-01
Điều chỉnh: đảo A2 đã gán sai KY-02; không đảo khoản thu R2
Xử lý khoản dư: HT-073-01, 12.000.000, tài khoản nguồn đã xác minh
Kết quả cuối: chỉ điền sau đối soát, chưa rõ thì ghi chưa rõ
Ảnh hưởng bảo hiểm: căn cứ V1 và hiệu lực kỳ đầu không đổi theo dữ kiện đã duyệt
Hồ sơ quyền lợi liên quan: chuyển dữ kiện cho YC-E1, không tự quyết định thay
Việc còn mở: kết quả hoàn hoặc bằng chứng bổ sung cụ thể
Người chịu trách nhiệm và thời điểm kiểm tra tiếp: theo phân công của hồ sơ
```

Không ghi “mọi quyền lợi đã được đảm bảo” nếu mới xác minh xong phần phí. Bộ phận quyền lợi vẫn phải kiểm tra phạm vi, loại trừ, chi phí đủ điều kiện và hạn mức theo hồ sơ riêng.

### 10.2. Thông báo đúng trạng thái

Khi mới xác định dư tiền, có thể thông báo đang xử lý và nêu số tiền, nguồn, bước tiếp theo đã được xác nhận. Sau gửi lệnh nhưng chưa rõ kết quả, không nói “đã hoàn về tài khoản”. Khi đối soát thành công, thông báo kết quả, tham chiếu phù hợp và kỳ phí nào còn được ghi nhận.

Đối với ca chính, thông báo cần tách hai ý: khoản 12 triệu thu thêm được hoàn; kỳ đầu vẫn được ghi nhận từ khoản đầu và kỳ sau chưa được thanh toán. Nếu chỉ nói “đã hủy giao dịch” khách có thể hiểu hợp đồng bị hủy. Nếu chỉ nói “đã đóng hai kỳ” sẽ duy trì thông tin sai sau điều chỉnh.

Mốc cam kết xử lý nội bộ phải lấy từ quy trình thực tế; các mốc thời gian trong bài không phải lời hứa chung cho khách hàng. Khi phải chờ xác minh, nêu việc gì đang chờ và đầu mối xử lý thay vì tự đưa một thời hạn pháp lý không đúng phạm vi.

### 10.3. Điều kiện kết thúc

Hồ sơ chỉ kết thúc khi loại trùng đã rõ, các điều chỉnh được ghi nhận, tổng tiền cân theo nguồn, kết quả chi hoặc thu hồi có bằng chứng cuối, số dư và quyền sử dụng nguồn nhất quán. Đồng thời, các hệ thống hợp đồng, chăm sóc khách hàng và quyền lợi đã nhận thông tin ảnh hưởng đúng phạm vi.

Nếu còn một yêu cầu tra soát độc lập chưa giải quyết, phải ghi rõ trách nhiệm chuyển tiếp; không dùng trạng thái đóng để làm mất việc cần theo dõi. Ngược lại, không giữ hồ sơ quyền lợi không liên quan ở trạng thái chờ vô hạn chỉ để đợi một báo cáo vận hành tổng hợp.

## 11. Tiêu chí nghiệm thu minh họa

Các tiêu chí sau dùng dữ kiện giả lập, cần được điều chỉnh theo sản phẩm và hệ thống thật.

**AC1 — Bản tin lặp không tạo tiền mới**

- Given: `R2` đã được xác minh từ `TX-7102`; file đối soát gửi lại cùng giao dịch.
- When: hệ thống tiếp nhận file lần nữa.
- Then: tổng nguồn thật vẫn 24.000.000, không tạo `R3`; bản tin lặp được truy vết tới `R2`.

**AC2 — Giữ căn cứ kỳ đầu**

- Given: `R1/A1` hợp lệ và đủ `KY-01`; `A2` sai ở kỳ sau.
- When: duyệt xử lý thu trùng theo ca chính.
- Then: chỉ điều chỉnh `A2`; `KY-01` vẫn đủ, không hủy `V1` hoặc tạo một lần phát hành mới.

**AC3 — Điều chỉnh phân bổ không xóa tiền đã nhận**

- Given: hai khoản tiền thật đã đối soát và `A2` cần đảo.
- When: hoàn tất đảo `A2`.
- Then: tổng gốc vẫn 24.000.000; `R2` có 12.000.000 chưa phân bổ, không bị xóa khỏi lịch sử.

**AC4 — Giữ quyền nguồn tại điểm chốt**

- Given: phương án hoàn cần 12.000.000 từ `R2`, một phương án khác đồng thời muốn dùng 5.000.000.
- When: hai phương án được chốt.
- Then: không thể cùng xác nhận sử dụng tổng 17.000.000 từ `R2`; phương án không đủ quyền nguồn phải chờ hoặc đánh giá lại, có lý do.

**AC5 — Mất phản hồi sau gửi hoàn**

- Given: `HT-073-01` đã gửi, chưa có kết quả cuối.
- When: nhân viên mở lại hồ sơ và yêu cầu xử lý tiếp.
- Then: tra cứu cùng lệnh, giữ quyền 12.000.000; không sinh lệnh chi mới độc lập và không thông báo đã hoàn thành công.

**AC6 — Người yêu cầu không tự quyết định người nhận**

- Given: người yêu cầu là bên mua nhưng nguồn thứ hai thuộc người nộp khác.
- When: đề nghị hoàn vào tài khoản mới của bên mua.
- Then: chuyển nhánh xác minh tư cách và căn cứ nhận; không tự duyệt chỉ vì số hợp đồng khớp.

**AC7 — Nguồn đã thu hồi không được hoàn thêm**

- Given: `A2` đã đảo; thu hồi đủ `R2` được xác nhận trước gửi lệnh hoàn.
- When: nhân viên thực hiện phương án cũ.
- Then: chặn chi thêm 12.000.000, cập nhật phương án và bảo toàn tiền với thành phần thu hồi nguồn.

**AC8 — Thông báo cũ không kéo lùi kết quả cuối**

- Given: `HT-073-01` đã được xác nhận thành công và đối soát.
- When: nhận lại bản tin đã tiếp nhận của cùng lệnh.
- Then: không quay về đang chờ, không giữ quyền lại hoặc cộng thêm tiền hoàn.

**AC9 — Không nhân đôi hạn mức vì thu hai lần**

- Given: `QL-SK` của `V1` có hạn mức năm 100.000.000 trong ca.
- When: phát hiện hai khoản thu 12.000.000 và hoàn khoản dư.
- Then: hạn mức không tăng thành 200.000.000 và không giảm 12.000.000 chỉ do khoản hoàn phí.

**AC10 — Chứng từ bổ sung tính theo sự kiện**

- Given: `E1` có chi phí đủ điều kiện ban đầu 38.000.000, đã chi 36.000.000; bổ sung hợp lệ 7.000.000, hạn mức còn đủ.
- When: xét bổ sung cùng sự kiện.
- Then: tổng quyền lợi `E1` là 43.000.000 và chỉ trả thêm 7.000.000; không khấu trừ thêm 2.000.000 lần nữa.

**AC11 — Hồ sơ trùng không tiêu dùng hạn mức lần hai**

- Given: hóa đơn của `E1` đã được tính, khách gửi lại trong hồ sơ khác mã.
- When: kiểm tra chi phí đủ điều kiện.
- Then: liên kết và xác minh phần trùng; không cộng thêm chi phí hoặc trừ hạn mức thêm cho cùng phần đã xử lý.

**AC12 — Nhiều hồ sơ cùng hạn mức**

- Given: sau `E0` và lần đầu `E1`, còn 44.000.000; bổ sung `E1` cần 7.000.000 và `E2` có nhu cầu 48.000.000.
- When: hai hồ sơ được duyệt gần đồng thời.
- Then: áp dụng thứ tự và kiểm soát đã quy định, tổng phần mới tiêu dùng không vượt 44.000.000; không cùng duyệt đủ 55.000.000.

**AC13 — Phiên bản theo ngày sự kiện**

- Given: `E1` xảy ra 02/11 dưới `V1`; tại ngày nhận chứng từ bổ sung đã có `V2` áp dụng từ 01/12.
- When: tính quyền lợi `E1`.
- Then: dùng phiên bản áp dụng tại sự kiện và quy tắc chuyển tiếp liên quan; không chọn `V2` chỉ vì là bản mới nhất.

**AC14 — Chỉ đóng khi có kết quả kiểm chứng**

- Given: đề xuất đã duyệt và lệnh hoàn có mã gửi đi, nhưng kết quả ngân hàng chưa rõ.
- When: yêu cầu đóng hồ sơ với lý do đã gửi lệnh.
- Then: chưa ghi hoàn thành công; giữ việc đối soát và người chịu trách nhiệm, đồng thời không tự chặn hồ sơ quyền lợi không bị ảnh hưởng.

## 12. Lỗi thường gặp và cách sửa

| Lỗi phân tích | Hậu quả trong tình huống | Cách sửa cụ thể |
|---|---|---|
| Thấy hai dòng bằng tiền thì kết luận hai khoản thật | Hoàn tiền từ một nguồn chưa tồn tại | Đối chiếu định danh theo nguồn và kết quả tiền cuối trước khi chốt |
| Gộp thu trùng với trùng thông báo | Xóa mất một khoản thu thật hoặc tạo thêm tiền phải hoàn | Phân loại riêng dòng tiền, bản tin và phân bổ |
| Hủy cả cụm thu để sửa `A2` | Làm `KY-01` thành thiếu phí không đúng thực tế | Giữ `R1/A1`, đảo có liên kết đúng phân bổ sai |
| Xóa khoản thu `R2` sau khi hoàn | Không giải thích được tổng tiền đã nhận và đã trả | Giữ nguồn gốc, ghi riêng sự kiện chi hoàn và tham chiếu |
| Cộng khoản giữ quyền vào tổng tiền | Báo cáo tăng thêm 12 triệu không có thật | Xem giữ quyền là phần bị hạn chế trong số dư, không là nguồn mới |
| Màn hình hết chờ thì gửi lệnh hoàn mới | Khách có thể được chi hai lần | Tra cứu cùng lệnh và xác định kết quả cuối trước lần thử tiếp |
| Hoàn cho người gọi điện mà không xác minh | Tiền có thể đến sai người, phát sinh tranh chấp | Xác minh chủ thể, quyền yêu cầu, nguồn và căn cứ nhận hoàn |
| Tự động dùng dư cho kỳ sau hoặc tăng quyền lợi | Thực hiện khác chỉ định và điều khoản | Đưa khoản dư về chờ chỉ định; chỉ chuyển theo căn cứ được duyệt |
| Dùng việc hoàn phí làm lý do khóa mọi quyền lợi | Trì hoãn hồ sơ không bị ảnh hưởng | Đánh giá ảnh hưởng theo kỳ phí, quyền lợi, ngày sự kiện và nguồn còn hợp lệ |
| Dùng phiên bản mới nhất cho hồ sơ cũ | Tính sai phạm vi, khấu trừ hoặc hạn mức | Chọn phiên bản có hiệu lực tại sự kiện và lưu căn cứ |
| Mỗi hồ sơ bổ sung được trừ khấu trừ và cấp hạn mức mới | Trả thiếu hoặc vượt quyền lợi | Gộp đúng sự kiện, tính lũy kế và trừ phần đã trả |
| Đóng hồ sơ ngay khi số tiền sổ nội bộ đã cân | Bỏ sót chi hoàn chưa đến nơi hoặc việc còn mở | Kiểm tra kết quả ngoài, trạng thái hợp đồng và bàn giao trước đóng |

## 13. Bài thực hành

Mỗi bài độc lập, không mang số tiền hoặc kết quả của bài trước sang bài sau. Tất cả quy tắc trong đề là giả lập.

### Bài 1 — Hai thông báo hay hai nguồn?

Một kỳ phí cần 9.000.000. Hệ thống nhận ba thông báo: `NH-A/551` nhận 9.000.000; bản gửi lại cũng `NH-A/551`; và `TH-B/990` nhận 9.000.000. Ngân hàng và đối tác xác nhận `TH-B/990` chính là mã thu hộ của cùng khoản `NH-A/551`, không có dòng tiền thứ hai. Sổ nội bộ đang tạo hai nguồn và ghi đủ hai kỳ.

Hãy xác định tổng tiền thật, loại sai sót, số có thể hoàn theo các dữ kiện này và cách giữ lịch sử khi sửa. Nêu thêm một bằng chứng cần lưu để người khác kiểm tra lại kết luận.

<details>
<summary>Gợi ý đáp án bài 1</summary>

Tổng tiền thật chỉ 9.000.000, không phải 27.000.000 hoặc 18.000.000. Đây là ghi nhận lặp từ bản tin và liên kết mã khác nguồn, không phải khách đã đóng hai khoản thật. Phải điều chỉnh nguồn/phân bổ được tạo lặp theo quy trình, giữ một khoản thật và nghĩa vụ hợp lệ. Không có khoản dư thật 9 triệu được chứng minh để tạo hoàn tiền. Lưu bản xác nhận liên kết `TH-B/990` với `NH-A/551`, dữ liệu gốc và bản ghi điều chỉnh; không xóa các dấu vết gửi lặp.

</details>

### Bài 2 — Hoàn một phần sau khi kỳ đầu đã đủ

Kỳ đầu của một hợp đồng cần 15.000.000. Nguồn `S1` là 15.000.000 đã thanh toán hợp lệ kỳ đầu và các điều kiện hiệu lực khác đều hoàn tất. Nguồn thật `S2` là 6.000.000 bị thu thêm cho cùng kỳ, chưa có chỉ định hợp lệ khác. Hai nguồn của cùng người đã xác minh. Quy tắc ca cho phép hoàn khoản dư; không phí, không thu hồi nguồn.

Lập bảng bảo toàn tiền ở ba mốc: trước xử lý, đã dành đủ nguồn cho hoàn nhưng chưa có kết quả cuối, và hoàn thành công. Giải thích có phải hủy hiệu lực hợp đồng không theo dữ kiện đề.

<details>
<summary>Gợi ý đáp án bài 2</summary>

Tổng gốc là 21.000.000. Trước xử lý: phân bổ 15.000.000, chưa phân bổ 6.000.000, hoàn thành công 0. Khi dành nguồn và gửi hoàn: ba số đó chưa đổi; 6.000.000 giữ quyền nằm trong tiền chưa phân bổ, khả dụng mới bằng 0. Khi hoàn thành công: phân bổ 15.000.000, chưa phân bổ 0, hoàn thành công 6.000.000. Mỗi mốc đều cân 21.000.000. Không hủy hiệu lực chỉ để xử lý khoản dư, vì kỳ đầu vẫn đủ từ `S1` và đề xác nhận các điều kiện khác đã hoàn tất. Kết luận cần lưu căn cứ thay vì phát biểu thành quy tắc cho mọi sản phẩm.

</details>

### Bài 3 — Lệnh hoàn mất phản hồi và yêu cầu đến sau

Một nguồn dư có 8.000.000 chưa phân bổ. Phương án hoàn đủ 8.000.000 đã duyệt, đã gửi lệnh `H-81` nhưng màn hình hết thời gian chờ. Cùng lúc khách yêu cầu dùng 3.000.000 từ nguồn đó để đóng một khoản phí thay đổi hợp đồng. Chưa có kết quả cuối hay xác nhận hủy `H-81`.

Có được gửi lệnh hoàn mới hoặc phân bổ 3.000.000 ngay không? Nêu trạng thái tiền, bước tiếp theo và thông tin cần báo khách. Nếu sau đó xác nhận `H-81` đã thành công, số dư nguồn còn bao nhiêu?

<details>
<summary>Gợi ý đáp án bài 3</summary>

Không gửi một lệnh chi mới độc lập, cũng không phân bổ ngay 3.000.000. Nguồn vẫn có 8.000.000 chưa phân bổ nhưng toàn bộ đang giữ quyền cho `H-81`, nên khả dụng cho yêu cầu mới bằng 0. Phải tra cứu kết quả cùng lệnh và khả năng dừng theo quy trình nếu khách muốn đổi phương án. Báo khách lệnh đang được xác minh, không khẳng định tiền đã về hoặc hứa cùng lúc cả hai cách sử dụng. Khi `H-81` được xác nhận thành công, ghi hoàn thành công 8.000.000, số chưa phân bổ còn 0 và không còn nguồn cho yêu cầu 3.000.000 đó.

</details>

### Bài 4 — Hoàn tiền khác với quyền lợi bổ sung

Một quyền lợi sức khỏe giả lập có hạn mức năm 70.000.000, đã trả cho các sự kiện trước 15.000.000. Sự kiện `M1` có chi phí đủ điều kiện ban đầu 22.000.000, khấu trừ 2.000.000 một sự kiện, đã trả 20.000.000. Khách nộp thêm 5.000.000 chi phí mới thuộc cùng `M1`, không trùng chứng từ cũ. Hợp đồng đang được hoàn khoản thu dư 10.000.000 nhưng nguồn phí hợp lệ vẫn đáp ứng điều kiện và không đổi hiệu lực.

Tính số trả thêm cho `M1`, hạn mức còn lại sau đó và giải thích vì sao không trừ khoản hoàn 10.000.000 vào hạn mức quyền lợi.

<details>
<summary>Gợi ý đáp án bài 4</summary>

Tổng chi phí `M1` là 27.000.000, sau khấu trừ một lần còn 25.000.000. Đã trả 20.000.000 nên trả thêm 5.000.000 khi các điều kiện đã giả định đều đúng. Hạn mức còn là `70.000.000 - 15.000.000 - 20.000.000 - 5.000.000 = 30.000.000`. Không khấu trừ lại 2.000.000 cho hồ sơ bổ sung. Khoản 10.000.000 hoàn từ tiền thu dư không phải quyền lợi bảo hiểm đã trả; đề cũng xác nhận không đổi căn cứ hiệu lực. Vì vậy không đưa vào sổ tiêu dùng hạn mức. Vẫn phải theo dõi riêng kết quả hoàn tiền và tính hợp lệ của chứng từ bổ sung.

</details>

### Bài 5 — Hai hồ sơ cùng dùng hạn mức và một bản gửi trùng

Một người được bảo hiểm có hạn mức chung còn 25.000.000, chưa có khoản giữ quyền nào. Theo thứ tự xét hợp lệ đã được sản phẩm quy định, hồ sơ `A` được xét trước `B`. Nhu cầu sau khấu trừ và kiểm tra phạm vi của `A` là 18.000.000, của `B` là 12.000.000. Một bản sao hồ sơ `A` được gửi thêm mã `A2` với toàn bộ cùng sự kiện và chứng từ. Cả ba tới trước khi đợt thanh toán cuối kết thúc.

Nêu số tối đa cho `A`, cho `B`, cách xử lý `A2` và một tiêu chí nghiệm thu chống duyệt vượt hạn mức khi hai nhân viên làm đồng thời. Không giả định thêm nguồn tiền hoặc một kỳ hạn mức mới.

<details>
<summary>Gợi ý đáp án bài 5</summary>

Theo thứ tự đã cho, `A` sử dụng tối đa 18.000.000, phần còn cho `B` là 7.000.000; tổng hai hồ sơ không vượt 25.000.000. `A2` phải được nhận diện và liên kết để không duyệt chi hoặc giữ hạn mức lần hai cho cùng sự kiện/chứng từ. Tiêu chí có thể là: Given hai nhân viên mở màn hình khi còn 25 triệu; When `A` đã giữ quyền hợp lệ 18 triệu và `B` được chốt; Then `B` kiểm tra lại chỉ còn 7 triệu khả dụng, không duyệt 12 triệu từ số dư màn hình cũ. Quy tắc xử lý khoản giữ quyền và kết quả chi cuối phải nhất quán, không trừ lại hai lần khi chuyển từ giữ quyền sang đã chi.

</details>

## 14. Câu hỏi tự kiểm tra

1. Hai dòng cùng số hợp đồng và số tiền vì sao chưa đủ chứng minh thu hai lần?
2. Khác biệt giữa đảo một phân bổ sai và hoàn một khoản tiền thật là gì?
3. Khi nào có thể kết luận sửa thu trùng không làm đổi căn cứ hiệu lực trong một ca cụ thể?
4. Vì sao không mặc định người thụ hưởng là người nhận hoàn phí thu trùng?
5. Một lệnh hoàn mất phản hồi phải ảnh hưởng thế nào tới số tiền khả dụng?
6. Hồ sơ bổ sung cùng sự kiện cần tính lại khấu trừ và số đã trả ra sao?
7. Phiên bản hợp đồng mới có tự tạo thêm hạn mức năm cho sự kiện cũ không?
8. Điều kiện nào còn thiếu nếu sổ nội bộ đã cân nhưng kết quả hoàn ngoài ngân hàng chưa rõ?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Có thể là bản tin lặp, mã khác nguồn của cùng khoản hoặc các nghĩa vụ hợp lệ khác nhau. Cần liên kết tham chiếu theo nguồn và xác minh dòng tiền thật, chỉ định và kỳ phí.
2. Đảo phân bổ giải phóng hoặc sửa cách sử dụng tiền giữa nghĩa vụ; tiền có thể vẫn nằm ở doanh nghiệp. Hoàn tiền là một khoản chi thực tế cần nguồn khả dụng, người nhận, phê duyệt và kết quả cuối. Không suy ra việc chi chỉ từ bút toán đảo.
3. Khi đã xác minh nguồn còn giữ lại đáp ứng nghĩa vụ liên quan, các điều kiện hiệu lực khác còn đúng, điều chỉnh không làm đổi dữ kiện áp dụng và người có thẩm quyền đã chốt căn cứ. Không thể kết luận chỉ từ nhãn “thu trùng”.
4. Quyền nhận quyền lợi bảo hiểm và quyền nhận khoản tiền dư có căn cứ khác nhau. Phải xác minh nguồn, tư cách, chỉ định và quy trình hoàn, không lấy vai trò thụ hưởng thay cho các kiểm tra đó.
5. Giữ quyền phần tiền đã gửi lệnh, chưa ghi hoàn thành công và chưa mở lại khả dụng. Tra cứu cùng lệnh trước khi tạo lần xử lý tiếp theo; tránh chi hoặc phân bổ cùng nguồn lần hai.
6. Xác minh chứng từ mới và cùng sự kiện; tính lại quyền lợi lũy kế theo điều khoản, chỉ trừ khấu trừ theo đơn vị đã quy định, trừ phần đã trả và kiểm tra hạn mức còn lại. Không cộng phần chứng từ đã được tính trước.
7. Không. Sự kiện cũ dùng phiên bản áp dụng tại ngày sự kiện và quy tắc chuyển tiếp nếu có. Hạn mức theo đúng người, quyền lợi và kỳ; không được đặt lại chỉ vì tạo một bản hợp đồng mới.
8. Thiếu bằng chứng kết quả chi hoặc thu hồi cuối và đối soát nguồn ngoài; có thể còn nghĩa vụ theo dõi, giữ quyền nguồn và thông báo khách. Không dùng số sổ cân để tuyên bố tiền đã về hoặc đóng việc chưa hoàn tất.

</details>

## 15. Checklist nghiệm thu

- [ ] Định nghĩa riêng trùng thông báo, thu trùng thật và trùng phân bổ.
- [ ] Đối chiếu tham chiếu theo nguồn, không chỉ theo số tiền và thời gian.
- [ ] Có bằng chứng số khoản tiền thật và kết quả thu hồi hoặc hoàn liên quan.
- [ ] Nhận diện đúng bên mua, người được bảo hiểm, người thụ hưởng và người nộp.
- [ ] Xác minh căn cứ người yêu cầu và người nhận hoàn, kể cả người nộp hộ.
- [ ] Nối mỗi phần tiền với hợp đồng, loại phí, kỳ và phiên bản nghĩa vụ.
- [ ] Giữ riêng thời điểm giao dịch, ghi nhận, phân bổ, hiệu lực và phát hiện sai.
- [ ] Chỉ rõ phần hợp lệ được giữ và phần sai cần điều chỉnh.
- [ ] Bản ghi đảo liên kết đúng bản gốc, không xóa lịch sử tiền thật.
- [ ] Công thức bảo toàn nhất quán giữa số gốc, số dư, hoàn và thu hồi.
- [ ] Số giữ quyền là tập con của số dư, không được cộng thành tiền mới.
- [ ] Kiểm tra lại quyền nguồn tại điểm chốt và xử lý cạnh tranh đồng thời.
- [ ] Lệnh mất phản hồi không bị coi là thất bại để chi thêm lần nữa.
- [ ] Bản tin lặp hoặc đến muộn không kéo lùi hay nhân đôi kết quả cuối.
- [ ] Kết luận ảnh hưởng hiệu lực có dữ kiện, phạm vi và người chịu trách nhiệm.
- [ ] Không tự chặn toàn bộ quyền lợi chỉ vì có hồ sơ hoàn phí đang mở.
- [ ] Quyền lợi dùng phiên bản tại ngày sự kiện và đúng kỳ hạn mức.
- [ ] Chứng từ bổ sung và hồ sơ trùng không bị tính lại cùng chi phí hoặc khấu trừ.
- [ ] Nhiều hồ sơ không cùng tiêu dùng vượt phần hạn mức còn khả dụng.
- [ ] Đóng hồ sơ dựa trên kết quả ngoài, thông báo đúng và việc chuyển tiếp rõ.

## 16. Kết luận

Một ca thu trùng sau hiệu lực chỉ được giải quyết tốt khi BA bảo vệ đồng thời sự thật về tiền và sự thật về bảo hiểm. Giữ đúng khoản phí hợp lệ, sửa đúng liên kết sai, hoàn đúng nguồn và đúng người là một phần công việc; phần còn lại là bảo đảm các bộ phận không suy diễn sai hiệu lực, phiên bản hay quyền lợi từ một thao tác sửa tiền.

Bài kiểm tra cuối cùng rất thực tế: một người khác có thể đọc hồ sơ và giải thích từng khoản tiền đã đi đâu, kỳ phí nào còn đủ, vì sao hợp đồng giữ hoặc đổi kết luận, và hồ sơ quyền lợi dùng hạn mức nào hay không. Nếu chỉ có một nhãn “đã hủy” hoặc “đã hoàn”, đặc tả vẫn chưa đủ để vận hành an toàn.

## 17. Tài liệu tham khảo

1. [Văn phòng Quốc hội, Luật Kinh doanh bảo hiểm, bản hợp nhất 31/VBHN-VPQH ngày 13/03/2026](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf): Điều 17 và Điều 20 là căn cứ đọc các nội dung phí, hiệu lực, quyền lợi và trách nhiệm theo hợp đồng; không thay điều khoản sản phẩm của ca cụ thể.
2. [Ngân hàng Nhà nước, văn bản hợp nhất 75/VBHN-NHNN về cung ứng dịch vụ thanh toán không dùng tiền mặt](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/7/75-vbhn-nhnn.signed.pdf): Điều 6 để phân biệt xử lý sai sót, tra soát và điều chỉnh ở dịch vụ thanh toán với xử lý nghiệp vụ bảo hiểm.
3. [Manulife Việt Nam, Hướng dẫn thanh toán phí bảo hiểm](https://www.manulife.com.vn/vi/dich-vu/cac-kenh-dong-phi-bao-hiem.html): ví dụ nguồn sơ cấp về chứng từ khách lưu và xác nhận ghi nhận phí; chỉ áp dụng trong phạm vi hướng dẫn của doanh nghiệp công bố.
