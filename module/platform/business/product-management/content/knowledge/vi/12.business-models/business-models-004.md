# Xác định cấu trúc chi phí cố định, biến đổi và chi phí phục vụ khách hàng

> **Trọng tâm bài học:** Xây dựng cấu trúc chi phí theo hành vi sử dụng và công suất để đánh giá quyết định sản phẩm, không chỉ chia tổng chi cho số khách hàng. **Nguyên tắc cốt lõi:** Phân bổ chi phí không đồng nghĩa với tiết kiệm tiền; luôn so sánh khoản chi thực sự thay đổi giữa phương án nền và phương án mới trong cùng phạm vi.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Chọn phạm vi, kỳ đo và đơn vị phân tích trước khi phân loại chi phí.
- Phân biệt chi phí cố định, biến đổi, hỗn hợp và tăng theo bậc công suất.
- Nhận diện chi phí phục vụ khách hàng, kể cả những phần đang nằm trong lương hoặc công việc thủ công khó thấy.
- Gắn khoản chi với tác nhân tạo chi phí thay vì chia đều mọi khoản cho số khách hàng.
- Tách chi phí bình quân, chi phí tăng thêm và chi phí có thể tránh được khi đánh giá một lựa chọn sản phẩm.
- Dùng cấu trúc chi phí để kiểm tra giá bán, ưu tiên tính năng và xác định dữ liệu cần đo tiếp.

Một sản phẩm có doanh thu tăng vẫn có thể tạo ra ít giá trị kinh tế hơn trước nếu mỗi khách hàng mới kéo theo quá nhiều hạ tầng, thao tác thủ công hoặc yêu cầu hỗ trợ. Ngược lại, chi phí bình quân giảm chưa chắc có nghĩa là sản phẩm vận hành hiệu quả hơn: đó có thể chỉ là kết quả phân bổ cùng một khoản lương cố định cho nhiều khách hàng hơn.

Trong quản lý sản phẩm, hiểu cấu trúc chi phí giúp nối quyết định về vấn đề người dùng, tính năng, định vị, giá bán và lộ trình với khả năng duy trì mô hình kinh doanh. Mục đích của bài này là xây dựng một mô hình đủ rõ để ra quyết định, không thay thế hệ thống kế toán của doanh nghiệp.

## 1. Chốt phạm vi trước khi tính

Câu “chi phí một khách hàng là bao nhiêu?” chưa đủ rõ để trả lời. Trước hết cần thống nhất bốn điều.

### 1.1. Đối tượng chịu chi phí

Đối tượng chịu chi phí là đơn vị mà bạn muốn biết chi phí để tạo ra hoặc phục vụ nó. Tùy mô hình, đó có thể là:

- Một tài khoản doanh nghiệp đang trả tiền.
- Một người dùng hoạt động trong tháng.
- Một đơn hàng hoàn tất.
- Một lượt đặt chỗ, chuyến đi hoặc giao dịch thành công.
- Một yêu cầu xử lý bằng mô hình AI.

Không dùng lẫn tài khoản trả tiền, người dùng đăng ký và người dùng hoạt động. Một tài khoản doanh nghiệp có 200 người dùng không tương đương một tài khoản cá nhân chỉ có một người dùng, dù cả hai đều được đếm là “một khách hàng”.

Với sản phẩm có nhiều nhóm người dùng, nên duy trì nhiều góc nhìn: chi phí trên tài khoản để đánh giá gói giá, chi phí trên giao dịch để tối ưu luồng xử lý và chi phí theo phân khúc để nhận ra chênh lệch hành vi.

### 1.2. Kỳ đo và phạm vi hoạt động

Một khoản lương có thể gần như cố định trong tháng, nhưng thay đổi khi doanh nghiệp lập kế hoạch nhân sự cho năm sau. Chi phí thuê máy chủ có thể cố định theo hợp đồng hiện tại, nhưng tăng khi lưu lượng vượt ngưỡng phải mua thêm công suất.

Mỗi mô hình cần ghi rõ:

> Kỳ đo: một tháng. Đơn vị: triệu đồng. Phạm vi: sản phẩm X, tại thị trường Y. Công suất hiện tại: tối đa Z đơn vị hoạt động với mức chất lượng đã cam kết.

“Cố định” luôn gắn với một khoảng thời gian và một vùng hoạt động thích hợp, không có nghĩa là bất biến mãi mãi.

### 1.3. Góc nhìn kinh tế hay dòng tiền

Chi phí trong kỳ và tiền thực chi trong kỳ có thể khác nhau. Trả trước hợp đồng dịch vụ một năm tạo ra dòng tiền ra ngay, nhưng khi phân tích vận hành hàng tháng thường cần phân bổ phần sử dụng theo tháng. Khấu hao có thể xuất hiện trong chi phí nhưng không tạo thêm khoản tiền chi ra ở tháng đó.

Đối với một tính năng mới, cần nhìn cả:

- Khoản đầu tư ban đầu để xây dựng, triển khai hoặc chuyển đổi.
- Chi phí vận hành lặp lại sau khi phát hành.
- Thời điểm phải thanh toán và khả năng thu tiền từ khách hàng.

Giữ bảng chi phí vận hành và bảng dòng tiền riêng nếu hai mục đích khác nhau. Cách ghi nhận chính thức cần được thống nhất với bộ phận tài chính.

### 1.4. Quyết định đang cần hỗ trợ

| Câu hỏi sản phẩm | Góc nhìn chi phí hữu ích |
|---|---|
| Có nên nhận thêm một khách hàng trong tháng này? | Chi phí tăng thêm, công suất còn trống, nghĩa vụ hỗ trợ mới |
| Giá của gói hiện tại có bền vững không? | Chi phí phục vụ theo phân khúc và mức dùng, cộng phần đóng góp để trang trải chi phí chung |
| Có nên tự động hóa một tác vụ? | Chi phí triển khai, chi phí chạy mới, khoản chi thực sự tránh được và công suất giải phóng |
| Có nên dừng một tính năng? | Chi phí có thể loại bỏ sau khi dừng, chi phí chuyển đổi và tác động lên giá trị khách hàng |
| Có đủ tiền để mở rộng không? | Dòng tiền, điều khoản thanh toán, chi phí theo bậc và thời điểm phải tăng công suất |

Không dùng một con số “chi phí bình quân” để trả lời tất cả các câu hỏi này.

## 2. Bốn dạng hành vi chi phí

### 2.1. Chi phí cố định

Chi phí cố định là tổng chi phí ít thay đổi theo mức hoạt động trong kỳ và trong vùng công suất đang xét.

Ví dụ: tiền thuê văn phòng theo hợp đồng, phí nền tảng tối thiểu, lương của đội ngũ hiện tại hoặc phí phần mềm nội bộ tính theo gói cố định.

Nếu tổng chi phí cố định là 100 triệu đồng/tháng:

- 500 khách hàng: phần chi phí cố định bình quân là 200.000 đồng/khách hàng.
- 1.000 khách hàng: phần bình quân là 100.000 đồng/khách hàng, **chỉ khi vẫn dùng cùng mức công suất và tổng chi phí chưa tăng**.

Khoản chi không tự giảm khi một khách hàng rời đi. Vì vậy, phần chi phí cố định đã phân bổ cho khách hàng đó không đương nhiên là tiền sẽ tiết kiệm được.

### 2.2. Chi phí biến đổi

Tổng chi phí biến đổi thay đổi theo một tác nhân hoạt động. Trong một khoảng phù hợp, có thể mô tả bằng đơn giá nhân với lượng sử dụng.

Ví dụ:

- Phí cổng thanh toán theo phần trăm doanh thu và phí trên mỗi giao dịch.
- Phí gửi SMS theo số tin đã gửi.
- Phí dịch vụ bản đồ theo số lượt gọi.
- Phí xử lý hoặc giao hàng trên mỗi đơn.
- Chi phí xử lý dữ liệu theo lượng tính toán hoặc dung lượng truyền tải.

Tác nhân tạo chi phí không nhất thiết là số khách hàng. Hai khách hàng cùng trả một mức phí có thể có lượng sử dụng khác nhau hàng chục lần.

Đơn giá biến đổi cũng có thể đổi theo bậc chiết khấu, loại thao tác, khu vực hoặc tỷ lệ xử lý lỗi. Không giả định một đơn giá duy nhất nếu hóa đơn thực tế có nhiều mức giá.

### 2.3. Chi phí hỗn hợp

Chi phí hỗn hợp gồm một phần cố định và một phần theo mức dùng:

```text
Chi phí hỗn hợp = Phí nền tối thiểu + Đơn giá sử dụng × Lượng sử dụng
```

Ví dụ một nhà cung cấp thu 5 triệu đồng/tháng để duy trì dịch vụ, cộng 200 đồng cho mỗi giao dịch. Với 20.000 giao dịch, tổng chi phí là:

```text
5.000.000 + 200 × 20.000 = 9.000.000 đồng/tháng
```

Nếu hợp đồng có hạn mức miễn phí, phải tính phần vượt hạn mức thay vì nhân đơn giá với toàn bộ lượng dùng. Chẳng hạn, “5 triệu đồng gồm 10.000 giao dịch đầu, sau đó 200 đồng/giao dịch” tạo ra chi phí 7 triệu đồng ở mức 20.000 giao dịch, không phải 9 triệu đồng.

### 2.4. Chi phí tăng theo bậc

Một đội hỗ trợ có thể phục vụ lượng yêu cầu nhất định. Khi vượt ngưỡng, doanh nghiệp cần thêm người hoặc mua thêm ca hỗ trợ. Tổng chi phí có dạng bậc thang, không tăng đều theo từng khách hàng.

```text
Trong công suất hiện tại:      F
Vượt ngưỡng cần thêm công suất: F + Chi phí của bậc mới
```

Lương hỗ trợ thường thuộc loại cố định theo bậc trong kỳ, dù khối lượng công việc có quan hệ với số khách hàng. Nếu thuê ngoài và trả theo phút xử lý, cùng hoạt động hỗ trợ đó lại có thể tạo ra chi phí biến đổi.

Phân loại phải dựa vào cách doanh nghiệp thực sự trả tiền và điều kiện hợp đồng, không dựa riêng vào tên của hoạt động.

## 3. Những trục phân loại không nên trộn lẫn

| Trục phân loại | Câu hỏi mà trục này trả lời | Ví dụ |
|---|---|---|
| Cố định / biến đổi / hỗn hợp / theo bậc | Chi phí thay đổi thế nào khi mức hoạt động đổi? | Phí nền cộng phí API theo lượt gọi |
| Trực tiếp / gián tiếp | Có gắn được khoản chi với một đối tượng cụ thể không? | Phí SMS có mã tài khoản là trực tiếp; máy chủ dùng chung cần quy tắc phân bổ |
| Một lần / định kỳ | Khoản chi lặp lại với nhịp nào? | Phí tích hợp ban đầu và phí vận hành hàng tháng |
| Có thể tránh được / chưa thể tránh được | Nếu chọn phương án khác, khoản chi nào thực sự biến mất trong thời hạn quyết định? | Hủy một tính năng không làm giảm ngay tiền thuê máy chủ đã cam kết |
| Đã phát sinh / tương lai | Quyết định hiện tại còn thay đổi được khoản chi này không? | Chi phí nghiên cứu đã trả là chi phí chìm đối với quyết định tiếp tục hay dừng hôm nay |

Một khoản có thể đồng thời là chi phí cố định, trực tiếp cho một khách hàng và định kỳ hàng tháng. Ví dụ, một môi trường triển khai riêng có phí máy chủ cố định cho duy nhất một khách hàng doanh nghiệp.

Chi phí chìm không phải lý do để tiếp tục một tính năng không còn triển vọng. Tuy nhiên, chi phí chấm dứt hợp đồng, hoàn tiền, di chuyển dữ liệu hoặc hỗ trợ chuyển đổi là chi phí tương lai cần xét nếu chúng phát sinh do quyết định dừng.

## 4. Chi phí phục vụ khách hàng gồm những gì?

Chi phí phục vụ khách hàng, thường gọi là *cost-to-serve*, là chi phí để thực hiện lời hứa sản phẩm và duy trì dịch vụ cho một khách hàng hoặc nhóm khách hàng trong phạm vi đã định.

Một bản đồ thực hành có thể gồm:

| Nhóm hoạt động | Khoản chi thường gặp | Tác nhân cần xem xét |
|---|---|---|
| Cung cấp dịch vụ cốt lõi | Tính toán, lưu trữ, băng thông, giấy phép dịch vụ bên thứ ba | Lượt xử lý, độ nặng tác vụ, GB-tháng, dung lượng truyền |
| Triển khai và kích hoạt | Nhập dữ liệu, cấu hình, đào tạo ban đầu, thiết lập tích hợp | Số khách hàng mới, giờ triển khai, độ phức tạp |
| Hỗ trợ trong quá trình sử dụng | Nhân sự hỗ trợ, công cụ hỗ trợ, xử lý sự cố | Số yêu cầu, thời gian xử lý, cấp độ hỗ trợ |
| Duy trì quan hệ dịch vụ | Kiểm tra vận hành, tư vấn sử dụng, họp theo cam kết | Giờ chăm sóc, số lần tương tác, loại hợp đồng |
| Thu tiền và xử lý giao dịch | Phí thanh toán, đối soát, xử lý tranh chấp | Doanh thu qua từng kênh, số giao dịch, số vụ việc |
| Thực hiện nghĩa vụ sau giao dịch | Đổi trả, hoàn tiền, bồi hoàn theo cam kết dịch vụ | Tỷ lệ sự cố, số trường hợp đủ điều kiện, giá trị phải chi |

Các khoản hoàn tiền, ưu đãi và thuế cần được xử lý nhất quán với cách tính doanh thu. Nếu đã trừ một khoản khỏi doanh thu thuần thì không tiếp tục tính chính khoản đó vào chi phí, làm giảm kết quả hai lần. Với thuế gián thu, chỉ đưa phần thực sự là chi phí của doanh nghiệp vào mô hình phù hợp, không mặc nhiên coi mọi khoản thu hộ là doanh thu hoặc chi phí.

### Những khoản cần để riêng

- **Chi phí thu hút khách hàng:** quảng cáo, hoa hồng bán hàng và hoạt động bán hàng thường được theo dõi trong nhóm thu hút khách hàng, không gộp tùy tiện vào chi phí phục vụ định kỳ.
- **Nghiên cứu và phát triển sản phẩm dùng chung:** cần được mô hình kinh doanh trang trải, nhưng thường không phải chi phí tăng thêm để phục vụ một khách hàng hiện hữu.
- **Chi phí quản trị chung:** kế toán, pháp lý hoặc quản lý có thể được đưa vào góc nhìn đầy đủ, nhưng phải trình bày riêng với chi phí phục vụ trực tiếp.

Một đội customer success có thể vừa hỗ trợ sử dụng vừa bán thêm. Cần tách hoạt động hoặc phân bổ thời gian hợp lý, tránh đưa toàn bộ lương vào cả chi phí thu hút lẫn chi phí phục vụ.

### Chi phí phục vụ không đồng nhất với giá vốn kế toán

Phạm vi giá vốn phụ thuộc mô hình kinh doanh và chính sách ghi nhận. Mô hình cost-to-serve phục vụ quyết định quản trị có thể có phạm vi khác báo cáo tài chính.

Hãy công bố rõ khoản nào được tính, khoản nào để ngoài và cách đối chiếu với sổ kế toán. Không gọi một tỷ lệ là “biên lợi nhuận gộp chính thức” khi nó chỉ là kết quả từ một bảng quản trị nội bộ.

## 5. Gắn chi phí với tác nhân tạo chi phí

Một quy trình phân bổ theo hoạt động có ba lớp:

Khoản chi được nối với hoạt động sử dụng nguồn lực, sau đó mới gán cho khách hàng hoặc phân khúc tạo ra hoạt động. Quy trình ra quyết định đầy đủ cần cả bước đối chiếu tổng và kiểm tra công suất:

```mermaid
flowchart TD
    A["Chốt kỳ, đơn vị và câu hỏi quyết định"] --> B["Thu thập khoản chi và điều khoản hợp đồng"]
    B --> C["Gắn tác nhân tạo chi phí và công suất"]
    C --> D["Phân bổ theo tài khoản và phân khúc"]
    D --> E{"Tổng đã đối chiếu khớp?"}
    E -->|Chưa| B
    E -->|Rồi| F["So sánh phương án nền và thay thế"]
    F --> G{"Vượt ngưỡng công suất?"}
    G -->|Có| H["Thêm chi phí bậc và tính lại"]
    H --> I["Chọn hành động và chỉ số bảo vệ"]
    G -->|Không| I
```

Ví dụ:

```text
Lương hỗ trợ → Phút hỗ trợ thực tế → Tài khoản và loại yêu cầu tương ứng
Hóa đơn lưu trữ → GB-tháng sử dụng → Tài khoản sở hữu dữ liệu
Phí thanh toán → Giao dịch đã xử lý → Tài khoản tạo giao dịch
```

### 5.1. Chọn tác nhân có quan hệ nhân quả hợp lý

Chia đều theo số khách hàng rất dễ làm nhưng có thể che khuất khác biệt lớn. Đối với hỗ trợ, số yêu cầu chưa chắc phản ánh đúng chi phí: mười câu hỏi đơn giản có thể cần ít thời gian hơn một vụ lỗi tích hợp.

Ưu tiên các tác nhân:

- Có quan hệ hợp lý với việc tiêu thụ nguồn lực.
- Có thể đo tương đối ổn định.
- Đủ chi tiết để phân biệt hành vi quan trọng.
- Không tốn công thu thập nhiều hơn giá trị quyết định mà chúng mang lại.

Dữ liệu chưa đầy đủ thì dùng ước lượng có nhãn, khoảng dao động và kế hoạch kiểm chứng. Không trình bày số có nhiều chữ số thập phân như thể chúng chính xác hơn dữ liệu đầu vào.

### 5.2. Phân biệt công suất sử dụng và công suất chưa sử dụng

Giả sử một nhóm hỗ trợ có chi phí 30 triệu đồng/tháng và công suất thực tế khả dụng 15.000 phút/tháng, sau khi đã dành thời gian cho họp, nghỉ, đào tạo và công việc cần thiết khác.

```text
Đơn giá công suất = 30.000.000 / 15.000 = 2.000 đồng/phút
```

Nếu khách hàng chỉ sử dụng 12.000 phút:

- Chi phí công suất đã sử dụng: 24 triệu đồng.
- Chi phí công suất chưa sử dụng: 6 triệu đồng.
- Tổng chi phí nhóm hỗ trợ vẫn là 30 triệu đồng.

Cách này cho thấy rõ phần công suất còn lại. Nếu chia toàn bộ 30 triệu đồng cho 12.000 phút thực tế, đơn giá phân bổ là 2.500 đồng/phút. Cách chia sau có thể dùng trong một góc nhìn khác, nhưng sẽ làm chi phí trên phút tăng khi nhóm ít việc hơn.

Không cộng đồng thời 30 triệu đồng tiền lương và 24 triệu đồng chi phí công suất đã gán cho khách hàng vào tổng chi phí. Khoản 24 triệu là cách phân bổ cùng quỹ lương, không phải một hóa đơn mới.

### 5.3. Phân bổ không chứng minh khả năng tiết kiệm

Gán 20 triệu đồng chi phí nền tảng dùng chung cho phân khúc A không có nghĩa là bỏ phân khúc A sẽ tiết kiệm 20 triệu đồng. Có thể hợp đồng nền tảng vẫn giữ nguyên.

Với quyết định cắt giảm hoặc đầu tư, luôn bổ sung cột:

> Nếu chọn phương án này, khoản chi nào thay đổi, bao nhiêu, từ thời điểm nào và với điều kiện gì?

## 6. Công thức tối thiểu để dùng trong quyết định sản phẩm

Trong một kỳ:

```text
Tổng chi phí = Chi phí cố định
             + Tổng của (Đơn giá từng tác nhân × Lượng hoạt động tương ứng)
             + Chi phí các bậc công suất mới phát sinh
```

Nếu sản phẩm đủ đồng nhất, có thể rút gọn:

```text
C(Q) = F + v × Q

Chi phí bình quân = C(Q) / Q = F / Q + v
Số dư đảm phí trên một đơn vị = Giá bán thuần trên đơn vị - v
Kết quả vận hành theo phạm vi mô hình = Tổng số dư đảm phí - F
```

Trong đó:

- `Q` là số đơn vị được định nghĩa nhất quán trong kỳ.
- `F` là chi phí cố định trong vùng hoạt động đang xét.
- `v` là chi phí biến đổi trên cùng đơn vị đó.
- Số dư đảm phí là phần còn lại để trang trải chi phí cố định và sau đó tạo kết quả dương. Nó chưa phải lợi nhuận ròng.

Với nhiều phân khúc, tính số dư đảm phí riêng rồi cộng lại. Không lấy giá bán bình quân của nhóm này trừ chi phí biến đổi bình quân của nhóm khác.

### Chi phí tăng thêm và chi phí bình quân

Chi phí tăng thêm của một phương án là chênh lệch tổng chi phí giữa hai phương án:

```text
Chi phí tăng thêm = Tổng chi phí khi chọn phương án mới
                 - Tổng chi phí của phương án nền
```

Khi còn công suất, nhận thêm một khách hàng có thể chỉ tăng một số khoản biến đổi. Nếu khách hàng đó làm vượt ngưỡng phải mua thêm công suất, chi phí tăng thêm bao gồm cả bậc mới.

Một thương vụ có số dư đảm phí dương vẫn có thể không phù hợp nếu buộc đội ngũ ngừng phục vụ nhóm giá trị hơn, làm giảm chất lượng hoặc tạo nghĩa vụ tùy biến kéo dài. Chi phí cơ hội cần được mô tả riêng; nó không nhất thiết có trên hóa đơn kế toán.

### Ngưỡng hòa vốn trong mô hình đơn giản

```text
Q hòa vốn = F / (Giá bán thuần trên đơn vị - v)
```

Chỉ dùng khi mẫu số dương, cơ cấu sản phẩm ổn định và chưa có bậc công suất mới. Làm tròn lên theo đơn vị bán thực tế. Nếu tăng sản lượng làm phát sinh chi phí cố định mới, phải tính lại từng khoảng công suất.

## 7. Sản phẩm mẫu: mô hình chi phí và quyết định phục vụ cửa hàng

Toàn bộ số liệu dưới đây là giả định học tập, không phải mức giá hay chuẩn chi phí thị trường.

Một sản phẩm SaaS có hai phân khúc khách hàng trả phí theo tháng. Đơn vị phân tích là **tài khoản trả phí trong một tháng**, không phải người dùng đăng ký. Doanh thu trong ví dụ là doanh thu thuần trước phí thanh toán; bỏ qua thuế, nợ xấu và các khoản ngoài phạm vi để tập trung vào cấu trúc chi phí.

### 7.1. Dữ kiện đầu vào

| Chỉ tiêu | Nhóm A: cửa hàng nhỏ | Nhóm B: chuỗi nhỏ |
|---|---:|---:|
| Số tài khoản trả phí | 400 | 100 |
| Giá thuần mỗi tài khoản/tháng | 300.000 đồng | 800.000 đồng |
| Hạ tầng theo mức dùng mỗi tài khoản/tháng | 40.000 đồng | 140.000 đồng |
| Phút hỗ trợ mỗi tài khoản/tháng | 10 | 80 |
| Phí thanh toán | 2% doanh thu | 2% doanh thu |

Chi phí cố định hiện tại là 100 triệu đồng/tháng, gồm:

- 25 triệu đồng chi phí nền tảng dùng chung.
- 30 triệu đồng lương hai nhân viên hỗ trợ, mỗi người 15 triệu đồng.
- 45 triệu đồng phát triển sản phẩm và quản trị chung theo phạm vi mô hình.

Nhóm hỗ trợ có tổng công suất thực tế khả dụng 15.000 phút/tháng; thêm một người cùng mức chi phí sẽ bổ sung 7.500 phút/tháng. Giả định nền tảng còn đủ công suất cho các kịch bản được tính trong bài. Đơn giá hạ tầng theo mức dùng giữ nguyên trong các kịch bản đó.

### 7.2. Tính số dư đảm phí trước

Đơn vị trong bảng sau: triệu đồng/tháng.

| Chỉ tiêu | Nhóm A | Nhóm B | Tổng |
|---|---:|---:|---:|
| Doanh thu | 120 | 80 | 200 |
| Hạ tầng biến đổi | 16 | 14 | 30 |
| Phí thanh toán | 2,4 | 1,6 | 4 |
| Tổng chi phí biến đổi | 18,4 | 15,6 | 34 |
| Số dư đảm phí | 101,6 | 64,4 | 166 |

Kết quả vận hành theo phạm vi mô hình:

```text
200 - 34 - 100 = 66 triệu đồng/tháng
```

Số dư đảm phí trên mỗi tài khoản:

```text
Nhóm A: 300.000 - 40.000 - 2% × 300.000 = 254.000 đồng/tháng
Nhóm B: 800.000 - 140.000 - 2% × 800.000 = 644.000 đồng/tháng
```

Hai nhóm đều góp phần trang trải chi phí cố định. Chưa thể kết luận nhóm nào nên được ưu tiên chỉ từ giá bán hoặc số lượng yêu cầu hỗ trợ.

### 7.3. Mở thêm góc nhìn chi phí phục vụ

Lượng hỗ trợ đang dùng:

```text
Nhóm A: 400 × 10 = 4.000 phút
Nhóm B: 100 × 80 = 8.000 phút
Tổng:             12.000 phút
```

Với đơn giá công suất hỗ trợ 2.000 đồng/phút:

- Gán cho A: 8 triệu đồng.
- Gán cho B: 16 triệu đồng.
- Công suất chưa sử dụng: 3.000 phút, tương ứng 6 triệu đồng.

Trong ví dụ này, đội ngũ chọn phân bổ 25 triệu đồng nền tảng dùng chung theo số tài khoản trả phí: A nhận 20 triệu đồng, B nhận 5 triệu đồng. Đây là **quy ước quản trị**, không phải kết luận rằng mỗi tài khoản thật sự dùng hạ tầng nền bằng nhau. Phần hạ tầng theo mức dùng đã được ghi trực tiếp riêng ở bảng trước.

Đơn vị trong bảng sau: triệu đồng/tháng.

| Thành phần chi phí phục vụ | Nhóm A | Nhóm B | Chưa phân bổ cho tài khoản | Tổng |
|---|---:|---:|---:|---:|
| Hạ tầng biến đổi và phí thanh toán | 18,4 | 15,6 | 0 | 34 |
| Hỗ trợ theo công suất sử dụng | 8 | 16 | 6 | 30 |
| Nền tảng dùng chung | 20 | 5 | 0 | 25 |
| Tổng chi phí phục vụ | 46,4 | 36,6 | 6 | 89 |

Chi phí phục vụ được gán trên mỗi tài khoản:

```text
Nhóm A: 46,4 triệu / 400 = 116.000 đồng/tháng
Nhóm B: 36,6 triệu / 100 = 366.000 đồng/tháng
```

Đối chiếu lại toàn mô hình:

```text
Doanh thu:                                 200 triệu
Trừ tổng chi phí phục vụ:                    89 triệu
Còn lại trước phát triển và quản trị chung: 111 triệu
Trừ phát triển và quản trị chung:            45 triệu
Kết quả vận hành theo mô hình:               66 triệu
```

Kết quả vẫn là 66 triệu đồng như trước. Bảng mới chỉ phân tích sâu hơn cùng một tập chi phí, không tạo ra khoản chi mới.

Nhóm B có mức hỗ trợ trên tài khoản cao gấp 8 lần nhóm A, nhưng cũng có giá bán và số dư đảm phí cao hơn. Câu hỏi hữu ích là hoạt động hỗ trợ nào tạo ra giá trị cần thiết, hoạt động nào đến từ lỗi trải nghiệm, và gói giá đã phản ánh nghĩa vụ dịch vụ hay chưa.

### 7.4. Ước tính ngưỡng hòa vốn với cơ cấu không đổi

Giả sử giữ tỷ lệ 4 tài khoản A : 1 tài khoản B. Một cụm 5 tài khoản tạo ra:

```text
Doanh thu:          4 × 300.000 + 800.000 = 2.000.000 đồng
Chi phí biến đổi:   4 × 46.000 + 156.000 =   340.000 đồng
Số dư đảm phí:                               1.660.000 đồng
```

Để trang trải 100 triệu đồng cố định:

```text
100.000.000 / 1.660.000 ≈ 60,24 cụm
```

Nếu giữ đúng cơ cấu từng cụm, cần tối thiểu 61 cụm, tương ứng 305 tài khoản. Khi đó số dư đảm phí là 101,26 triệu đồng, cao hơn 100 triệu đồng chi phí cố định.

Đây là ngưỡng theo các giả định hiện tại, chưa bao gồm thay đổi giá, churn, chi phí thu hút khách hàng hoặc bậc công suất ngoài mô hình. Không biến con số này thành mục tiêu tăng trưởng độc lập với chất lượng khách hàng.

### 7.5. Đầu ra hoàn chỉnh: phiếu quyết định cho kỳ kế tiếp

Đây là phiếu quản trị đã điền từ dữ kiện trên, dùng để chốt hành động ban đầu trước khi thử thay đổi sản phẩm. Các ngưỡng thử nghiệm dưới đây là đề xuất riêng cho tình huống học tập, không phải chuẩn ngành.

| Trường quyết định | Nội dung đã chốt |
|---|---|
| Câu hỏi | Có cần thay gói giá hoặc giảm dịch vụ của nhóm B chỉ vì chi phí phục vụ trên tài khoản cao hơn A không? |
| Phạm vi | Một tháng; 400 tài khoản A, 100 tài khoản B; doanh thu thuần trước phí thanh toán; không có bậc nền tảng mới |
| Kết quả nền | Doanh thu 200 triệu; biến đổi 34 triệu; cố định 100 triệu; kết quả vận hành 66 triệu đồng |
| Chi phí phục vụ | A: 46,4 triệu; B: 36,6 triệu; công suất chưa dùng: 6 triệu; tổng 89 triệu, cộng 45 triệu phát triển và quản trị = 134 triệu đồng tổng chi |
| Cơ chế khác biệt | B dùng 80 phút hỗ trợ/tài khoản, A dùng 10 phút; hỗ trợ vẫn là quỹ lương cố định theo bậc, không phải phí biến đổi theo phút |
| Quyết định hiện tại | Chưa cắt hỗ trợ hoặc đổi giá chỉ từ số bình quân. Phân loại nguyên nhân hỗ trợ của B để chọn một luồng tự phục vụ đáng thử |
| Dữ liệu và người phụ trách | Vận hành tổng hợp mã tài khoản, nhóm yêu cầu và phút xử lý theo tuần; tài chính đối chiếu hóa đơn và quỹ lương; PM ghi giả định và tác động đến hoàn tất công việc |
| Cổng quyết định tiếp theo | Sau một tháng đo nền, chỉ đề xuất thử nghiệm khi xác định được tác nhân, chi phí triển khai, khoản chi thay đổi và chỉ số chất lượng có thể đo cùng kỳ |
| Giới hạn diễn giải | 116.000 đồng/A và 366.000 đồng/B là chi phí phục vụ đã gán, không gồm toàn bộ chi phí chung và không phải chi phí tăng thêm của một tài khoản mới |

Ba điểm phân tích thiết kế:

1. **Tách số dư đảm phí khỏi chi phí phục vụ được gán:** cả A và B đều có số dư đảm phí dương; xóa nhóm B chỉ vì tốn hỗ trợ có thể làm mất phần đóng góp lớn trong khi lương không giảm.
2. **Để riêng công suất chưa dùng:** 6 triệu đồng giúp đối chiếu đủ quỹ lương 30 triệu, đồng thời tránh đẩy chi phí phút hỗ trợ lên chỉ vì tháng đó ít việc. Không cộng khoản gán theo phút thêm lần nữa vào lương.
3. **Công khai quy ước nền tảng dùng chung:** chia 25 triệu theo tài khoản là một lựa chọn quản trị, không phải quan hệ nhân quả đã chứng minh. Nếu thay quy tắc phân bổ, tổng kết quả 66 triệu phải giữ nguyên khi các khoản chi thật không đổi.

Quy tắc nghiệm thu phiếu:

- **Given** tổng chi trong kỳ là 134 triệu đồng, **When** cộng chi phí đã gán, công suất chưa dùng và khoản để ngoài cost-to-serve, **Then** phải khớp 134 triệu và ghi rõ mọi điều chỉnh kỳ đo.
- **Given** không có thay đổi lương hoặc hợp đồng, **When** thời gian hỗ trợ giảm, **Then** chỉ ghi công suất giải phóng, không ghi giảm chi tiền lương.
- **Given** lượng hỗ trợ dự báo vượt 15.000 phút, **When** lập phương án phục vụ kỳ kế tiếp, **Then** bổ sung bậc nhân sự 15 triệu đồng để có 22.500 phút, hoặc mô tả phương án giữ chất lượng khác trước khi chấp thuận tăng trưởng.

**Ngoại lệ cần chặn:** Nếu thiếu mã tài khoản ở một phần nhật ký hỗ trợ, không gán hết phần thiếu cho A hoặc B theo suy đoán. Để riêng mục “chưa xác định”, đối chiếu tổng phút với vận hành và nêu khoảng chi phí từng phân khúc có thể dao động. Chưa dùng bảng thiếu dữ liệu để cắt dịch vụ của một nhóm. Các mục tiếp theo kiểm tra hai ngoại lệ kinh tế khác: tự động hóa khi lương không giảm và mức dùng vượt ngưỡng công suất.

## 8. Đánh giá tính năng tự động hóa mà không nhầm tiết kiệm thời gian với tiết kiệm tiền

Đội sản phẩm đề xuất tính năng tự động tổng hợp báo cáo cho nhóm B. Giả định:

- Chi phí xây dựng một lần: 18 triệu đồng.
- Phí dịch vụ bên thứ ba mới: 30.000 đồng/tài khoản B/tháng, tức 3 triệu đồng/tháng ở quy mô hiện tại.
- Tính năng giảm 30 phút hỗ trợ/tài khoản B/tháng, tức 3.000 phút/tháng.
- Không thay đổi giá bán, số khách hàng hoặc các khoản chi khác trong kịch bản nền.

### Trường hợp 1: hỗ trợ do đội nhân sự cố định thực hiện

Giảm 3.000 phút giúp lượng hỗ trợ đang dùng từ 12.000 xuống 9.000 phút. Công suất còn trống tăng từ 3.000 lên 6.000 phút.

Tuy nhiên, tiền lương vẫn là 30 triệu đồng. Nếu không giảm nhân sự, giờ làm trả phí hoặc hợp đồng liên quan, chi phí vận hành hàng tháng **tăng 3 triệu đồng** do phí dịch vụ mới. Kết quả vận hành theo mô hình giảm từ 66 xuống 63 triệu đồng/tháng, chưa tính khoản xây dựng một lần.

Lợi ích vẫn có thể đáng giá nếu tính năng:

- Giúp khách hàng hoàn thành công việc tốt hơn và giảm lý do rời bỏ.
- Giảm thời gian chờ hỗ trợ vào giờ cao điểm.
- Giải phóng công suất để phục vụ tăng trưởng mà chưa cần tuyển thêm người.
- Cho phép chuyển thời gian sang các hoạt động có giá trị hơn.

Nhưng các lợi ích đó cần có giả thuyết và cách kiểm chứng riêng. Không ghi “tiết kiệm 6 triệu đồng tiền lương mỗi tháng” chỉ vì lấy 3.000 phút nhân với đơn giá phân bổ 2.000 đồng/phút.

### Trường hợp 2: hỗ trợ được thuê ngoài và trả theo phút

Đây là một **kịch bản thay thế độc lập**, không cộng chung với quỹ lương cố định của trường hợp 1. Giả sử cùng 3.000 phút có thể giảm trực tiếp từ hóa đơn thuê ngoài, với đơn giá 2.000 đồng/phút và không có mức chi tối thiểu:

```text
Chi phí hỗ trợ tránh được: 3.000 × 2.000 = 6 triệu đồng/tháng
Trừ phí dịch vụ mới:                       3 triệu đồng/tháng
Tiết kiệm ròng lặp lại:                    3 triệu đồng/tháng
Thời gian hoàn vốn đơn giản: 18 / 3 =      6 tháng
```

Ước tính này chỉ đúng nếu số phút thật sự giảm, điều khoản hợp đồng cho phép giảm hóa đơn và không có khoản triển khai hoặc vận hành bổ sung. Phép tính hoàn vốn đơn giản chưa xét giá trị thời gian của tiền hay rủi ro hiệu quả không đạt kỳ vọng.

Cùng một cải tiến sản phẩm nhưng cơ chế trả tiền khác nhau sẽ tạo ra tác động kinh tế khác nhau.

## 9. Kiểm tra khi mức dùng tăng nhanh hơn số khách hàng

Giả sử vẫn có 400 tài khoản A và 100 tài khoản B, nhưng hành vi của B thay đổi:

- Hạ tầng biến đổi trên mỗi tài khoản B tăng từ 140.000 lên 280.000 đồng/tháng.
- Phút hỗ trợ trên mỗi tài khoản B tăng từ 80 lên 160 phút/tháng.
- Doanh thu và các dữ kiện còn lại giữ nguyên.

Tác động hạ tầng:

```text
100 × (280.000 - 140.000) = tăng 14 triệu đồng/tháng
```

Nhu cầu hỗ trợ mới:

```text
400 × 10 + 100 × 160 = 20.000 phút/tháng
```

Công suất hiện tại chỉ có 15.000 phút. Nếu phải thêm một người theo giả định của ví dụ, chi phí cố định tăng 15 triệu đồng và công suất tăng lên 22.500 phút.

Kết quả vận hành mới:

```text
66 - 14 - 15 = 37 triệu đồng/tháng
```

Không có khách hàng mới nhưng kết quả vẫn giảm mạnh. Điều này chỉ ra rủi ro của gói “dùng không giới hạn” khi tác nhân tạo chi phí tăng mà doanh thu không tăng tương ứng.

Các hướng cần kiểm chứng có thể là tối ưu thao tác nặng, sửa nguyên nhân phát sinh hỗ trợ, thiết kế hạn mức minh bạch, bổ sung gói theo nhu cầu hoặc tách dịch vụ triển khai riêng. Không mặc nhiên áp dụng phụ phí ngay khi thấy chi phí cao; cần hiểu nhu cầu thực và kiểm tra tác động lên định vị, trải nghiệm và khả năng trả tiền.

## 10. Cách dựng mô hình chi phí trong công việc thực tế

### Bước 1: Viết câu hỏi quyết định

Ví dụ: “Có nên đưa báo cáo nâng cao vào gói hiện tại hay thu phí riêng?” Câu hỏi này giúp chọn phạm vi thay vì cố lập một mô hình bao quát mọi chi phí của công ty.

### Bước 2: Lập danh mục khoản chi

Với mỗi khoản, ghi:

| Trường dữ liệu | Nội dung cần ghi |
|---|---|
| Tên và nguồn | Hóa đơn, hợp đồng, bảng lương hoặc ước lượng của nhóm vận hành |
| Kỳ và đơn vị tiền | Tháng nào, tiền tệ nào, đã gồm khoản thuế liên quan hay chưa |
| Hành vi chi phí | Cố định, biến đổi, hỗn hợp hoặc theo bậc |
| Tác nhân và đơn giá | Theo tài khoản, giao dịch, phút, dung lượng hoặc yếu tố khác |
| Công suất và ngưỡng | Khi nào cần mua thêm hoặc có thể giảm công suất |
| Đối tượng được gán | Sản phẩm, phân khúc, gói giá, khách hàng hoặc phần dùng chung |
| Quy tắc phân bổ | Gán trực tiếp hay phân bổ bằng tác nhân nào |
| Mức độ tin cậy | Số thực đo, số ước lượng, khoảng dao động và ngày kiểm tra |
| Khả năng thay đổi | Có thể tránh được trong bao lâu, điều kiện hợp đồng nào chi phối |

Không cần thu thập nội dung riêng tư trong yêu cầu hỗ trợ nếu mã tài khoản, loại vấn đề và thời lượng xử lý đã đủ cho phân tích. Chỉ dùng dữ liệu cần thiết, với quyền truy cập phù hợp.

### Bước 3: Ghép dữ liệu sử dụng và dữ liệu chi phí

Cần các khóa nối ổn định như mã tài khoản, mã giao dịch và kỳ sử dụng. Kiểm tra:

- Sự kiện lỗi, thử lại hoặc giao dịch trùng có bị đếm thiếu hay đếm hai lần không?
- Tài khoản thử nghiệm, miễn phí và nội bộ đang tiêu thụ tài nguyên ở đâu?
- Chi phí tháng này có đang bị chia cho số khách hàng cuối tháng thay vì mức hiện diện thực tế trong cả tháng không?
- Có tác vụ nền hoặc khách hàng đã rời đi nhưng vẫn còn lưu trữ dữ liệu cần thanh toán không?

Nếu khách hàng vào và ra nhiều trong tháng, dùng đơn vị phù hợp như tài khoản-tháng quy đổi từ ngày hoạt động hoặc tách cohort theo thời điểm gia nhập. Luôn giải thích mẫu số.

### Bước 4: Đối chiếu tổng trước khi diễn giải

Tổng chi phí đã gán cho các nhóm cộng chi phí chung và công suất chưa sử dụng phải khớp tổng chi phí trong phạm vi mô hình. Giải thích chênh lệch do kỳ thanh toán, trả trước hoặc khoản ngoài phạm vi.

Một mô hình có tổng không khớp dễ tạo ra “khách hàng sinh lời” chỉ vì một số khoản chi chưa được đưa vào đâu.

### Bước 5: Tính theo phân khúc và kịch bản

Ít nhất nên có:

- Kịch bản nền với mức sử dụng quan sát được.
- Kịch bản mức dùng hoặc yêu cầu hỗ trợ cao.
- Kịch bản tăng trưởng làm vượt ngưỡng công suất.

Đối với onboarding, theo dõi riêng chi phí một lần theo cohort. Nếu muốn quy đổi về mức hàng tháng, công bố thời gian phục vụ giả định và kiểm tra độ nhạy khi khách hàng rời sớm. Đừng dùng thời hạn giả định dài để che một khoản triển khai khó thu hồi.

### Bước 6: Chuyển kết quả thành hành động có thể kiểm chứng

Ví dụ: “Thử hướng dẫn nhập dữ liệu mới với nhóm khách hàng vừa kích hoạt, đo phút hỗ trợ trên mỗi tài khoản và tỷ lệ hoàn tất nhập dữ liệu.”

Không chỉ đặt mục tiêu giảm số yêu cầu hỗ trợ. Nếu khách hàng không tìm thấy kênh liên hệ, số yêu cầu có thể giảm trong khi mức hài lòng và tỷ lệ giữ chân cùng xấu đi.

## 11. Đưa cấu trúc chi phí vào ưu tiên và lộ trình

Một cơ hội giảm chi phí nên được mô tả cùng giá trị người dùng và bằng chứng kinh tế.

| Cơ hội | Giá trị cho người dùng | Tác động chi phí cần kiểm chứng | Chỉ số bảo vệ chất lượng |
|---|---|---|---|
| Sửa lỗi đồng bộ thường gặp | Ít gián đoạn, ít nhập lại dữ liệu | Giảm tác vụ thử lại và phút xử lý sự cố | Tỷ lệ đồng bộ thành công, mất dữ liệu |
| Tự phục vụ cấu hình | Bắt đầu sử dụng nhanh hơn | Giảm giờ triển khai ở cohort mới | Tỷ lệ kích hoạt, thời gian đạt giá trị đầu tiên |
| Tối ưu truy vấn báo cáo | Nhận báo cáo nhanh hơn | Giảm tài nguyên trên mỗi báo cáo | Độ chính xác, độ trễ, tỷ lệ lỗi |
| Thiết kế lại gói dịch vụ | Chọn đúng mức hỗ trợ cần thiết | Giá phản ánh nghĩa vụ phục vụ tốt hơn | Chuyển đổi, giữ chân, khiếu nại về giá |

Khi ưu tiên, tách ba loại lợi ích:

1. **Giảm chi thực tế:** hóa đơn hoặc khoản trả tiền giảm được.
2. **Tránh tăng chi tương lai:** trì hoãn một bậc công suất với điều kiện tăng trưởng cụ thể.
3. **Giải phóng công suất:** thời gian hoặc tài nguyên được chuyển sang việc khác, nhưng tổng tiền chi chưa đổi.

Không cộng cả ba nếu chúng là các cách diễn đạt khác nhau của cùng một lợi ích. Chẳng hạn, không vừa tính toàn bộ thời gian giải phóng thành tiền lương tiết kiệm, vừa tính thêm toàn bộ chi phí tuyển người được trì hoãn cho cùng khoảng thời gian đó.

Một phiếu quyết định ngắn có thể dùng mẫu:

```text
Quyết định cần đưa ra:
Phân khúc và nhu cầu người dùng:
Phương án nền / phương án thay thế:
Khoản đầu tư ban đầu:
Tác nhân chi phí sẽ thay đổi:
Chi thực tế giảm được:
Chi tương lai tránh được và điều kiện:
Công suất giải phóng và cách sử dụng:
Tác động dự kiến lên doanh thu hoặc giữ chân:
Giả định chưa kiểm chứng:
Chỉ số giá trị người dùng và chất lượng cần bảo vệ:
Mốc đo lại và điều kiện tiếp tục / điều chỉnh / dừng:
```

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chia đều mọi khoản cho số khách hàng | Bỏ qua tác nhân và độ nặng sử dụng, làm nhóm dùng ít bù nhóm dùng nhiều mà không nhận ra | Sai: chia phí SMS theo số tài khoản. Đúng: gán theo số tin từng tài khoản; khoản dùng chung có quy tắc công khai và kiểm tra độ nhạy |
| Xem mọi chi phí phục vụ là biến đổi | Nhầm mục đích hoạt động với cơ chế trả tiền, dẫn đến dự báo chi phí tăng đều sai thực tế | Sai: mỗi phút giảm là giảm tiền lương. Đúng: phân loại lương hiện tại là cố định theo bậc; chỉ coi hỗ trợ biến đổi nếu hợp đồng trả theo phút cho phép giảm hóa đơn |
| Dùng chi phí phân bổ làm tiền có thể tiết kiệm | Hợp đồng nền tảng và nhân sự không đổi dù loại một nhóm khách hàng; mô hình phóng đại lợi ích cắt giảm | Sai: bỏ B sẽ tiết kiệm toàn bộ 36,6 triệu. Đúng: đánh dấu từng khoản nào thực sự mất đi, từ thời điểm nào, sau nghĩa vụ hợp đồng nào |
| Quên người dùng miễn phí và onboarding | Lấy riêng khách trả tiền làm mẫu số nhưng bỏ tải miễn phí; trộn chi triển khai một lần với chi phục vụ ổn định | Đúng: tạo nhóm miễn phí/nội bộ riêng và cohort khách mới; đối chiếu chúng vào tổng chi, không đẩy hết sang khách lâu năm |
| Dùng chi phí trung bình để bán gói không giới hạn | Phần đuôi sử dụng cao bị che khuất; mức dùng tăng có thể kích hoạt bậc nhân sự mà doanh thu đứng yên | Sai: bình quân thấp nên bỏ mọi hạn mức. Đúng: xem phân bố theo nhóm, dự báo phút hỗ trợ và thử kịch bản mức dùng cao trước khi chốt gói |
| Giảm hỗ trợ hoặc độ tin cậy chỉ để hạ chi phí | Số yêu cầu giảm vì khó liên hệ có thể bị hiểu nhầm là trải nghiệm tốt; rời bỏ và chi phí phục hồi tăng | Đúng: đo đồng thời chi phí, tỷ lệ hoàn tất công việc, thời gian chờ và giữ chân; dừng tối ưu nếu làm yếu giá trị cốt lõi |
| Gọi số dư đảm phí là lợi nhuận | Chưa trừ cố định hoặc khoản ngoài phạm vi nhưng người ra quyết định tưởng đã tính đủ | Sai: 166 triệu là lợi nhuận. Đúng: ghi số dư đảm phí 166 triệu, trừ 100 triệu cố định còn 66 triệu kết quả vận hành trong phạm vi, chưa gọi là lợi nhuận ròng |

## Bài thực hành

Các bài độc lập, không cộng dồn dữ kiện giữa các bài. Mọi số tiền là giả định học tập; giữ nguyên kỳ tháng và đơn vị được nêu trong từng đề.

### Bài 1. Phân loại hợp đồng và tính chi phí hỗn hợp

**Đầu vào:** Một sản phẩm trả 12 triệu đồng/tháng để duy trì nền tảng; SMS có phí nền 2 triệu đồng gồm 5.000 tin đầu và 400 đồng/tin vượt mức; đội hỗ trợ hiện tại nhận 24 triệu đồng/tháng và phục vụ tối đa 10.000 phút. Vượt mức này phải mua trọn một bậc hỗ trợ 12 triệu đồng cho thêm 5.000 phút. Trong tháng có 8.000 SMS và 9.000 phút hỗ trợ, không có khoản khác.

**Đầu ra:** Lập bảng phân loại ba khoản; tính tổng chi tháng và chi phí tăng thêm nếu gửi thêm một SMS nhưng các dữ kiện khác giữ nguyên. Nêu vì sao không chia đều tổng chi rồi gọi đó là chi phí tăng thêm.

### Bài 2. Mô hình vận hành và tự động hóa trong công suất hiện tại

Một sản phẩm phần mềm có 200 tài khoản trả phí trong tháng. Mọi tài khoản có cùng mức giá thuần 500.000 đồng/tháng. Chi phí theo mức dùng là 100.000 đồng/tài khoản/tháng; phí thanh toán bằng 2% doanh thu. Tổng chi phí cố định là 60 triệu đồng/tháng, đã bao gồm tiền lương hỗ trợ. Không có khoản chi nào khác trong phạm vi bài tập.

Nhóm hỗ trợ hiện xử lý 4.000 phút/tháng, có công suất thực tế khả dụng 8.000 phút/tháng. Một tính năng mới dự kiến giảm 1.000 phút hỗ trợ/tháng nhưng làm phát sinh phí dịch vụ 2 triệu đồng/tháng. Không giảm lương hoặc nhân sự, không thay đổi doanh thu, số tài khoản hay các khoản chi khác. Bỏ qua chi phí xây dựng tính năng để chỉ xét tác động vận hành lặp lại.

Đầu ra: trả lời đủ năm yêu cầu sau, kèm công thức và đơn vị:

1. Chi phí biến đổi trên mỗi tài khoản và số dư đảm phí trên mỗi tài khoản là bao nhiêu?
2. Kết quả vận hành tháng hiện tại là bao nhiêu?
3. Cần tối thiểu bao nhiêu tài khoản để hòa vốn nếu các giả định không đổi và chưa chạm ngưỡng công suất?
4. Tính năng mới làm kết quả vận hành thay đổi thế nào? Nó có thể có giá trị trong hoàn cảnh nào dù không giảm tiền lương ngay?
5. Cần kiểm chứng điều gì trước khi dùng kết quả này để quyết định phát hành?

### Bài 3. Xử lý biên tại ngưỡng công suất

**Đầu vào:** Sản phẩm có 300 tài khoản, giá thuần 400.000 đồng/tài khoản/tháng và tổng chi phí biến đổi 100.000 đồng/tài khoản/tháng. Chi phí cố định là 60 triệu đồng/tháng, đã gồm đội hỗ trợ 12.000 phút. Mỗi tài khoản cần 40 phút hỗ trợ. Muốn phục vụ vượt 12.000 phút phải mua trọn bậc 15 triệu đồng để có thêm 6.000 phút. Một khách mới trả đủ tháng, có cùng giá và nhu cầu; doanh nghiệp không chấp nhận giảm chất lượng hoặc vượt công suất. Không có chi phí nào khác.

**Đầu ra:** So sánh kết quả vận hành ở 300 và 301 tài khoản; tính chi phí tăng thêm của khách thứ 301; tìm số tài khoản tối thiểu tăng thêm so với 300 để khôi phục ít nhất kết quả vận hành nền sau khi mua bậc. Kiểm tra tổng số phút có nằm trong bậc mới không.

### Bài 4. Thiết kế phiếu cost-to-serve có dữ liệu thiếu

**Đầu vào:** Một sản phẩm có 80 tài khoản C và 20 tài khoản D. Chi phí hạ tầng được gán trực tiếp là 8 triệu cho C và 6 triệu cho D; nền tảng chung 10 triệu được quy ước chia theo số tài khoản; lương hỗ trợ 20 triệu cho công suất khả dụng 10.000 phút. Nhật ký ghi C dùng 2.000 phút, D dùng 4.000 phút, còn 1.000 phút đã làm nhưng thiếu mã tài khoản. Mọi khoản ở cùng tháng; không có khoản khác. Một đề xuất tự phục vụ tốn 2 triệu đồng/tháng, có thể giảm 1.000 phút của D nhưng lương không đổi.

**Đầu ra:** Hoàn thiện bảng chi phí phục vụ gồm C, D, chưa xác định và công suất chưa dùng; đối chiếu tổng chi 44 triệu đồng. Viết phiếu quyết định ngắn: khoản chi thực sự đổi, dữ liệu cần bổ sung, ít nhất hai chỉ số bảo vệ chất lượng và hai điều kiện nghiệm thu dạng Given–When–Then. Chưa quyết định thay giá khi dữ liệu thiếu chưa được giải trình.

### Đáp án gợi ý bài thực hành

<details>
<summary>Xem đáp án Bài 1–4</summary>

**Bài 1.** Nền tảng 12 triệu là cố định trong vùng đang xét; SMS là hỗn hợp có hạn mức; hỗ trợ là cố định theo bậc. SMS tháng này bằng 2 + (8.000 − 5.000) × 400 / 1.000.000 = 3,2 triệu; tổng chi = 12 + 3,2 + 24 = **39,2 triệu đồng**. Thêm một SMS đang ở vùng tính vượt mức nên tăng **400 đồng**, không kích hoạt bậc hỗ trợ. Chia tổng chi theo khách hay tin nhắn là bình quân gồm cả nguồn lực đã cam kết, không thể hiện chênh lệch giữa hai phương án.

**Bài 2.**

**Câu 1**

```text
Phí thanh toán mỗi tài khoản = 2% × 500.000 = 10.000 đồng
Chi phí biến đổi mỗi tài khoản = 100.000 + 10.000 = 110.000 đồng
Số dư đảm phí mỗi tài khoản = 500.000 - 110.000 = 390.000 đồng
```

**Câu 2**

```text
Doanh thu = 200 × 500.000 = 100 triệu đồng
Chi phí biến đổi = 200 × 110.000 = 22 triệu đồng
Kết quả vận hành = 100 - 22 - 60 = 18 triệu đồng/tháng
```

**Câu 3**

```text
60.000.000 / 390.000 ≈ 153,85
```

Làm tròn lên: 154 tài khoản. Kiểm tra lại: 154 × 390.000 = 60,06 triệu đồng, vừa đủ trang trải 60 triệu đồng cố định theo mô hình.

**Câu 4**

Chi phí cố định không giảm, trong khi có thêm 2 triệu đồng phí dịch vụ. Kết quả vận hành giảm từ 18 xuống 16 triệu đồng/tháng. Công suất hỗ trợ còn trống tăng từ 4.000 lên 5.000 phút/tháng.

Tính năng có thể đáng làm nếu giúp khách hàng đạt kết quả tốt hơn, giảm thời gian chờ, hoặc tạo công suất cần thiết để tránh tăng chi khi doanh nghiệp phát triển. Các lợi ích đó phải được chứng minh riêng, không tự suy ra từ số phút giảm.

**Câu 5**

Các điểm cần kiểm chứng gồm: số phút thực sự giảm, phạm vi công việc có bị chuyển sang khách hàng hay đội khác không, độ tin cậy của dịch vụ mới, mức dùng khiến hóa đơn tăng, tác động lên kích hoạt và giữ chân, cùng khoản đầu tư ban đầu chưa được tính trong bài tập. Nếu có ý định dùng công suất giải phóng để trì hoãn tuyển dụng, cần chỉ rõ ngưỡng nhu cầu và thời điểm dự kiến vượt ngưỡng.

**Bài 3.** 300 tài khoản tạo doanh thu 120 triệu, biến đổi 30 triệu, kết quả vận hành **30 triệu đồng** và dùng đúng 12.000 phút. Với 301 tài khoản, phải mua bậc mới: 120,4 − 30,1 − 75 = **15,3 triệu đồng**. Chi phí tăng thêm = 0,1 triệu biến đổi + 15 triệu bậc = **15,1 triệu đồng**; không phải chi phí bình quân. Mỗi tài khoản mới đóng góp 0,3 triệu, nên cần 15 / 0,3 = **50 tài khoản tăng thêm**, tức 350 tài khoản, để bù bậc 15 triệu và khôi phục kết quả 30 triệu. Khi đó dùng 350 × 40 = **14.000 phút**, nằm trong 18.000 phút của bậc mới. Đây là so sánh kinh tế trong kỳ, không phải khuyến nghị từ chối một khách nếu họ có giá trị dài hạn khác chưa được tính.

**Bài 4.** Đơn giá công suất = 20 triệu / 10.000 = **2.000 đồng/phút**. Bảng hoàn chỉnh, đơn vị triệu đồng/tháng:

| Khoản | C | D | Chưa xác định | Công suất chưa dùng | Tổng |
|---|---:|---:|---:|---:|---:|
| Hạ tầng trực tiếp | 8 | 6 | 0 | 0 | 14 |
| Nền tảng chung | 8 | 2 | 0 | 0 | 10 |
| Hỗ trợ theo công suất | 4 | 8 | 2 | 6 | 20 |
| Tổng | 20 | 16 | 2 | 6 | 44 |

C dùng 20 triệu/80 = 250.000 đồng/tài khoản; D dùng 16 triệu/20 = 800.000 đồng/tài khoản, **chưa gồm phần chưa xác định và công suất rỗi**. Không gán 1.000 phút mất mã theo suy đoán để kết luận D kém hiệu quả hơn; tỷ lệ nền tảng chung cũng chỉ là quy ước.

Phiếu quyết định gợi ý: tạm hoãn thay giá; thử sửa luồng nhật ký trước và đối chiếu 1.000 phút với vận hành. Tự phục vụ làm tổng chi tăng từ 44 lên **46 triệu đồng/tháng**, không giảm lương; 1.000 phút tiết kiệm giải phóng thêm 2 triệu đồng công suất phân bổ, không phải giảm hóa đơn. Nếu lượng phút khác không đổi thì công suất rỗi từ 3.000 lên 4.000 phút. PM cùng vận hành đo tỷ lệ hoàn tất tác vụ và thời gian chờ hỗ trợ để bảo vệ chất lượng; chỉ thử tính năng khi có dữ liệu nền và ngân sách rõ ràng.

- **Given** quỹ lương là 20 triệu, **When** cộng hỗ trợ đã gán, chưa xác định và công suất rỗi, **Then** tổng phải bằng 20 triệu, không cộng thêm lương lần nữa.
- **Given** lương và hợp đồng hỗ trợ không đổi, **When** tính năng giảm 1.000 phút nhưng thêm phí 2 triệu, **Then** phiếu ghi chi tiền tăng 2 triệu cùng công suất giải phóng, không ghi tiết kiệm ròng 0 đồng từ phép bù trừ sai.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một khoản trực tiếp cho riêng một khách hàng vẫn có thể là chi phí cố định?
2. Khi tổng chi phí cố định không đổi nhưng số tài khoản tăng, chi phí bình quân giảm nói lên điều gì và chưa chứng minh điều gì?
3. Vì sao một phút hỗ trợ giảm chưa chắc làm hóa đơn hoặc quỹ lương giảm?
4. Điều gì xảy ra với phép tính hòa vốn nếu số dư đảm phí trên mỗi đơn vị bằng hoặc nhỏ hơn 0?
5. Khi nào cần dùng tài khoản-tháng thay vì số tài khoản tại ngày cuối tháng?
6. Vì sao gán chi phí nền tảng theo doanh thu có thể hữu ích cho quản trị nhưng chưa chứng minh nhóm doanh thu cao tạo nhiều chi phí hơn?

<details>
<summary>Xem đáp án câu hỏi tự kiểm tra 1–6</summary>

1. **Trực tiếp** nói về khả năng gắn chi phí với đối tượng; **cố định** nói về hành vi theo mức hoạt động. Môi trường máy chủ dành riêng cho một khách có phí tháng không đổi vừa trực tiếp vừa cố định trong kỳ và vùng công suất cam kết.
2. Cùng quỹ chi được chia cho nhiều đơn vị hơn nên phần cố định bình quân giảm. Điều đó chưa chứng minh tổng tiền chi giảm hay quy trình đã hiệu quả hơn; còn phải xem công suất, chất lượng và các khoản biến đổi.
3. Đội nhân sự có thể được trả lương tháng hoặc hợp đồng có mức chi tối thiểu. Thời gian giảm trước hết tạo công suất rỗi; chỉ khi thay đổi được khoản thanh toán trong thời hạn quyết định mới ghi tiết kiệm tiền.
4. Nếu cố định dương, mẫu số bằng 0 khiến không có sản lượng hữu hạn để hòa vốn; mẫu số âm làm tăng sản lượng càng giảm kết quả. Không dùng phép chia rồi làm tròn thành một mục tiêu, mà phải xem lại giá, đơn giá sử dụng hoặc mô hình phục vụ.
5. Khi có nhiều tài khoản gia nhập hoặc rời đi giữa tháng, số cuối tháng có thể không phản ánh thời gian thật sự được phục vụ. Tài khoản-tháng quy đổi từ ngày hoạt động hoặc cohort giúp ghép chi phí và mẫu số cùng kỳ, nhưng quy tắc phải công khai.
6. Phân bổ theo doanh thu thể hiện một quy ước chia gánh nặng chi phí, có thể phục vụ một mục đích quản trị. Nó không đo trực tiếp tài nguyên sử dụng; muốn suy ra tác nhân cần thêm dữ liệu như lượt xử lý, dung lượng hoặc thời gian phục vụ và kiểm tra độ nhạy.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ kỳ đo, đơn vị tiền, đối tượng chịu chi phí và câu hỏi quyết định ngay trên mô hình.
- [ ] Phân loại từng khoản theo hợp đồng thực tế, phân biệt hỗn hợp có hạn mức với biến đổi thuần.
- [ ] Ghi tác nhân, đơn giá, vùng công suất và thời điểm cần mua bậc mới cho các khoản quan trọng.
- [ ] Tách chi phí thu hút, triển khai ban đầu và phát triển dùng chung khỏi cost-to-serve định kỳ hoặc giải thích phạm vi đưa vào.
- [ ] Tính riêng phân khúc có mức dùng khác nhau; không dùng giá nhóm này trừ chi phí nhóm khác.
- [ ] Đối chiếu chi phí đã gán, chưa xác định, công suất chưa dùng và chi chung về đúng tổng chi, không cộng lương hai lần.
- [ ] Đánh dấu khoản ước lượng, nhật ký thiếu và quy ước phân bổ; không trình bày chúng như dữ liệu đo chính xác.
- [ ] So sánh phương án mới với nền, ghi riêng tiền giảm được, chi tương lai tránh được và công suất giải phóng để không đếm trùng.
- [ ] Kiểm tra ít nhất một kịch bản vượt công suất; chỉ tính hòa vốn trong khoảng công suất và cơ cấu phù hợp.
- [ ] Chỉ dùng mã tài khoản, nhóm vấn đề và thời lượng cần thiết; giới hạn quyền truy cập thay vì sao chép nội dung hỗ trợ riêng tư.
- [ ] Chốt chỉ số kết quả người dùng và điều kiện dừng thử nghiệm trước khi tối ưu chi phí hoặc thay gói dịch vụ.
- [ ] Đặt tên chỉ số đúng phạm vi: số dư đảm phí, kết quả vận hành hoặc chi phí đã gán, không gọi nhầm thành lợi nhuận ròng.

## Kết luận

Một cấu trúc chi phí hữu ích phải giải thích được ba điều: tiền được chi cho hoạt động nào, hoạt động đó thay đổi theo tác nhân nào, và quyết định sản phẩm thực sự làm thay đổi khoản chi nào.

Hãy bắt đầu bằng phạm vi rõ ràng, tách cố định khỏi biến đổi và các bậc công suất, rồi phân tích chi phí phục vụ theo hành vi khách hàng. Khi chuyển kết quả thành lộ trình, ưu tiên những cải tiến vừa củng cố giá trị cho người dùng vừa có cơ chế kinh tế kiểm chứng được. Con số chi phí chỉ có ích khi nó giúp đưa ra quyết định tốt hơn mà không đánh đổi mù quáng chất lượng sản phẩm.

## Tài liệu tham khảo

1. [OpenStax — Principles of Accounting, Volume 2: Managerial Accounting](https://openstax.org/)
   - Tra cứu sách cùng tên, chương 2 về hành vi chi phí, chương 3 về chi phí–sản lượng–lợi nhuận và chương 6 về tính chi phí theo hoạt động để đối chiếu phân loại, số dư đảm phí và tác nhân phân bổ.
2. [ACCA — Cost-volume-profit analysis](https://www.accaglobal.com/)
   - Tra cứu bài kỹ thuật cùng tên trong tài nguyên Performance Management để kiểm tra giả định hòa vốn, cơ cấu nhiều sản phẩm và ảnh hưởng của thay đổi giá hoặc chi phí. Liên kết dẫn cổng chính thức để tìm tài liệu theo tên.
3. [FinOps Foundation — FinOps Framework: Allocation và Unit Economics](https://www.finops.org/)
   - Tra cứu hai năng lực Allocation và Unit Economics trong Framework để thiết kế gán chi phí công nghệ dùng chung và nối chi phí đơn vị với hoạt động kinh doanh; dùng bổ trợ quản trị, không thay chuẩn ghi nhận kế toán.
