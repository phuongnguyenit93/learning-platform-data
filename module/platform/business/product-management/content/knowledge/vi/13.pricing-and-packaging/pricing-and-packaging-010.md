# Truyền đạt giá minh bạch và tránh cơ chế gây hiểu lầm

> **Trọng tâm bài học:** Thiết kế lời chào giá để người mua phân biệt được đơn giá quy đổi, khoản thu hôm nay, cam kết và lần gia hạn tiếp theo. **Nguyên tắc cốt lõi:** Đánh giá sự minh bạch bằng điều khách hàng thực sự hiểu và quyền lựa chọn họ thực hiện được, không chỉ bằng việc điều kiện đã xuất hiện trong một chú thích.

## Mục tiêu học tập

- Phân biệt đơn vị tính giá, chu kỳ thu tiền, thời hạn cam kết và cơ chế gia hạn trong một đề nghị mua.
- Tính tổng phải trả và mức tiết kiệm trên cùng số lượng, thời gian sử dụng và các khoản bắt buộc.
- Thiết kế thẻ giá, tóm tắt thanh toán và tiêu chí nghiệm thu cho luồng thuê bao có trường hợp biên.
- Nhận diện cơ chế gây hiểu lầm trong nội dung, mặc định và hành vi thay đổi gói; đề xuất cách sửa kiểm chứng được.
- Lập câu hỏi kiểm tra hiểu biết và chọn chỉ số bảo vệ để đánh giá chất lượng quyết định sau ra mắt.

Một người có thể đọc đúng con số trên trang giá nhưng vẫn hiểu sai điều mình sắp mua. “99.000 đồng/tháng” có thể là giá cho một tài khoản, giá cho cả nhóm, giá quy đổi từ hợp đồng năm hoặc giá khuyến mại chỉ áp dụng cho kỳ đầu. Sự khác biệt này ảnh hưởng trực tiếp đến quyết định mua.

Trong quản lý sản phẩm, truyền đạt giá là một phần của thiết kế sản phẩm và kiểm chứng giả thuyết giá trị. Product Manager (PM) cần giúp khách hàng biết họ nhận được gì, phải trả bao nhiêu và cam kết trong bao lâu. Công việc này kết nối định vị, cấu trúc gói, luồng thanh toán, lộ trình phát triển và các số liệu sau ra mắt. Tối ưu lượt nhấn nút mua mà bỏ qua sự hiểu biết của khách hàng có thể làm tăng giao dịch ngắn hạn nhưng tạo ra hủy dịch vụ, hoàn tiền và mất niềm tin về sau.

Bài học sử dụng các tình huống giả định để minh họa thiết kế sản phẩm, không mô tả bảng giá hay chính sách của một doanh nghiệp có thật. Yêu cầu pháp lý về quảng cáo giá, thuế, gia hạn và quyền người tiêu dùng cần được bộ phận có chuyên môn xác minh theo thị trường trước khi áp dụng.

## 1. Minh bạch được đo bằng điều người mua hiểu

Giá minh bạch giúp người mua trả lời được các câu hỏi có ảnh hưởng đến lựa chọn của họ trước khi cam kết:

- Gói nào phù hợp với nhu cầu hiện tại? Tính năng hoặc giới hạn nào có thể khiến họ phải nâng gói?
- Đơn vị tính giá là người dùng, tài khoản, lượt sử dụng, giao dịch hay một đại lượng khác?
- Hôm nay phải trả bao nhiêu? Sau này có khoản định kỳ hoặc khoản biến đổi nào?
- Thanh toán theo tháng hay theo năm? Có thời hạn cam kết tối thiểu không?
- Khi nào giá ưu đãi kết thúc và mức giá sau đó là bao nhiêu?
- Dịch vụ có tự gia hạn không? Hủy, giảm gói hoặc giảm số lượng bằng cách nào và có hiệu lực khi nào?
- Nếu vượt mức sử dụng, sản phẩm dừng lại, tính thêm tiền hay tự chuyển gói?

Một kiểm tra thực tế hữu ích là yêu cầu người mua diễn đạt lại giao dịch bằng lời của họ. Nếu nhiều người cùng trả lời sai, PM cần xem lại nội dung, vị trí và cách nhấn mạnh thông tin, kể cả khi mọi điều kiện đều đã xuất hiện ở đâu đó trên website.

### Phân biệt ba dạng vấn đề

| Dạng vấn đề | Ví dụ | Hướng xử lý chính |
|---|---|---|
| Thông tin sai | Trang giá ghi 10 người được dùng, thanh toán chỉ cấp 5 người | Sửa dữ liệu và logic, xử lý những giao dịch bị ảnh hưởng |
| Thông tin đúng nhưng dễ gây hiểu sai | Giá quy đổi theo tháng rất lớn, khoản trả trước cả năm rất nhỏ ở cuối trang | Thiết kế lại thứ bậc và sự gần nhau của thông tin |
| Thông tin chưa thể xác định chính xác | Phí phụ thuộc số lượt sử dụng trong tương lai | Công bố công thức, ví dụ, giả định và công cụ kiểm soát chi phí |

Không thể khắc phục mọi vấn đề bằng một câu chú thích dài hơn. Có trường hợp phải đổi cơ chế tính tiền hoặc bỏ một lựa chọn mặc định đang gây hiểu lầm.

## 2. Tách riêng các thành phần thường bị trộn lẫn

Khi xây dựng một gói, PM nên ghi rõ ít nhất bốn lớp thông tin:

1. **Giá và đơn vị tính:** chẳng hạn 99.000 đồng/người/tháng.
2. **Chu kỳ thu tiền:** thu từng tháng hay thu trước cho cả năm.
3. **Thời hạn cam kết:** khách hàng mua quyền sử dụng trong một tháng hay mười hai tháng; giảm số lượng có hiệu lực lúc nào.
4. **Gia hạn:** có tự tiếp tục không, khi nào thu tiếp và điều kiện thay đổi giá được thông báo như thế nào.

Giá có đơn vị “tháng” không có nghĩa khách hàng được thanh toán từng tháng. Nút “Hủy bất cứ lúc nào” cũng không tự nói rõ khách hàng có được hoàn phần tiền chưa dùng hay chỉ dừng lần gia hạn tiếp theo.

### Hồ sơ giá dùng chung

Một hồ sơ giá ngắn, được các nhóm cùng xác nhận, có thể gồm:

| Thành phần | Câu hỏi cần có câu trả lời thống nhất |
|---|---|
| Đối tượng | Cá nhân, nhóm nhỏ hay doanh nghiệp nào đủ điều kiện mua? |
| Đơn vị tính phí | Ai được tính là một người dùng trả phí? Khách mời có bị tính không? |
| Mức tối thiểu | Có số ghế, mức chi tiêu hoặc thời hạn tối thiểu không? |
| Quyền lợi | Có gì trong gói, giới hạn bao nhiêu, tính năng nào phải mua thêm? |
| Tổng phải trả | Khoản nào bắt buộc, khoản nào tùy chọn, thuế được hiển thị thế nào? |
| Chu kỳ | Thu tiền lúc nào, trả trước cho giai đoạn nào? |
| Biến động | Thêm người, vượt hạn mức, đổi gói và thay đổi tỷ giá tác động ra sao? |
| Kết thúc | Cách hủy, thời điểm hết quyền sử dụng, điều kiện hoàn tiền nếu có |
| Phiên bản | Giá và điều kiện nào áp dụng cho khách mới, khách hiện tại? |

Hồ sơ này hỗ trợ triển khai thống nhất, nhưng không thay thế nội dung khách hàng cần đọc trong luồng mua.

## 3. Sản phẩm mẫu: đề nghị mua hoàn chỉnh của NhómViệc

Giả sử **NhómViệc**, một sản phẩm quản lý công việc hư cấu, có gói Nhóm như sau:

- Thanh toán tháng: 129.000 đồng/người/tháng.
- Thanh toán năm: tương đương 99.000 đồng/người/tháng, thu trước 12 tháng.
- Tối thiểu 5 người trả phí ở cả hai lựa chọn.
- Tình huống đang xét có 10 người, không có tiện ích mua thêm hay phí sử dụng vượt mức.
- Trong ví dụ, các số tiền hiển thị là tổng khách hàng phải trả, đã bao gồm mọi khoản bắt buộc áp dụng cho giao dịch giả định này.
- Giá và số người giữ nguyên trong thời gian được so sánh.

### Tính đúng trước khi viết câu quảng cáo

| Lựa chọn | Phép tính cho 10 người | Khoản thu theo kỳ | Tổng cho 12 tháng sử dụng |
|---|---|---:|---:|
| Thanh toán tháng | 129.000 × 10 | 1.290.000 đồng/tháng | 15.480.000 đồng |
| Thanh toán năm | 99.000 × 10 × 12 | 11.880.000 đồng/năm, trả trước | 11.880.000 đồng |

Chênh lệch là 3.600.000 đồng trong 12 tháng. Nếu so với việc trả từng tháng liên tục suốt 12 tháng, mức tiết kiệm là:

```text
(15.480.000 - 11.880.000) / 15.480.000 × 100% ≈ 23,3%
```

Không nên chỉ ghi “Tiết kiệm 3.600.000 đồng” cạnh giá một người, vì con số tiết kiệm này áp dụng cho nhóm 10 người. Cũng không nên ngầm giả định người mua chắc chắn sẽ dùng đủ một năm. Một nhóm chỉ cần dùng trong thời gian ngắn có thể chi ít tiền hơn bằng cách mua từng tháng rồi dừng.

### Cách trình bày dễ gây hiểu sai

> **99.000 đồng/tháng**  
> Phù hợp cho mọi nhóm. Hủy bất cứ lúc nào.  
> Bắt đầu ngay

Các câu hỏi bị bỏ ngỏ: giá cho ai, có tối thiểu bao nhiêu người, có phải trả trước không và hủy có đồng nghĩa với hoàn tiền không?

### Cách trình bày rõ hơn cho lựa chọn năm

> **99.000 đồng/người/tháng, quy đổi khi thanh toán năm**  
> Tối thiểu 5 người. Với 10 người: trả trước **11.880.000 đồng cho 12 tháng**.  
> Tự gia hạn hằng năm nếu bạn không tắt gia hạn. Tắt gia hạn để dừng khoản thu năm sau; quyền sử dụng vẫn còn đến cuối kỳ đã mua. Theo chính sách giả định của gói này, không hoàn tiền theo tỷ lệ cho phần kỳ chưa dùng khi tự hủy.  
> Xem lựa chọn thanh toán tháng

Không nhất thiết đặt toàn bộ chính sách vào một thẻ giá nhỏ. Tuy nhiên, khoản trả trước, đơn vị tính, mức tối thiểu và thông tin gia hạn phải được nhận biết ngay trong ngữ cảnh chọn gói; phần giải thích chi tiết cần dễ mở và được xác nhận lại trước khi mua.

### Đầu ra bàn giao từ chọn gói đến quản lý thuê bao

Trưởng nhóm chọn 10 người, thanh toán năm. Bộ quy tắc sau là đầu ra sản phẩm đi cùng thẻ giá ở trên, dùng cho thiết kế, kỹ thuật, nội dung và kiểm thử. Ngày bắt đầu, ngày kết thúc và ngày gia hạn phải lấy từ hợp đồng giao dịch đã xác định; ví dụ không tự đặt ngày khi người mua chưa hoàn tất.

| Mã | Given: điều kiện | When: hành động | Then: kết quả bắt buộc |
|---|---|---|---|
| NV-01 | Khách chọn 10 người, kỳ năm, không mua thêm | Xem đề nghị mua | Hiện 99.000 đồng/người/tháng quy đổi; tổng trả trước 11.880.000 đồng/12 tháng; tối thiểu 5 người; thông tin tự gia hạn và hủy ở cùng ngữ cảnh |
| NV-02 | Cấu hình và giá chưa đổi | Mở tóm tắt thanh toán | Hiện 10 người, tổng hôm nay 11.880.000 đồng đã gồm khoản bắt buộc theo giả định; kỳ tiếp theo cùng số tiền nếu giá và số người không đổi; ngày gia hạn khi đã xác định |
| NV-03 | Khách đã xem đúng tổng và điều kiện | Chọn nút “Thanh toán 11.880.000 đồng” | Chỉ tạo giao dịch theo cấu hình vừa xác nhận; biên nhận khớp gói, số người, số tiền, thời hạn quyền sử dụng và nơi tắt gia hạn |
| NV-04 | Giao dịch năm đã thành công | Khách tắt gia hạn | Hiện trạng thái đã tắt và ngày hết quyền sử dụng; không hứa hoàn tiền theo tỷ lệ; không tạo khoản thu năm sau từ thuê bao đã tắt gia hạn |
| NV-05 | Giá hoặc số người đổi sau màn tóm tắt | Khách chuẩn bị xác nhận | Dừng xác nhận cũ, tính lại tổng và yêu cầu khách xem lại; không thu số tiền mới dựa trên chấp nhận cũ |

**Ba quyết định thiết kế và lý do:**

1. Đặt tổng trả trước cạnh đơn giá quy đổi để khách không nhầm đơn vị “tháng” với quyền trả từng tháng; tỷ lệ tiết kiệm luôn có cơ sở so sánh 12 tháng và cùng số người.
2. Dùng một cấu hình giá đã xác nhận cho tóm tắt, giao dịch và biên nhận để có thể đối chiếu sai lệch, thay vì để từng màn tự diễn giải điều kiện.
3. Tách tắt gia hạn khỏi hoàn tiền vì hai hành động có hệ quả khác nhau; khách cần biết cả khoản không bị thu tiếp lẫn thời điểm quyền sử dụng chấm dứt.

**Nhánh biên:** Nếu khách nhập 3 người ở kỳ năm, chưa cho tiếp tục với nhãn 3 người và tổng tính cho 5. Giải thích mức tối thiểu 5 ghế, hiển thị 5.940.000 đồng/12 tháng và cho khách chủ động chấp nhận mua 5 ghế, sửa cấu hình hoặc rời luồng. Nếu không chấp nhận, không tạo đơn trả phí. Nếu giao dịch không thành công, không hiển thị “Đã thanh toán” hoặc cấp một biên nhận thành công; cho khách kiểm tra trạng thái trước khi thử lại để tránh trả trùng.

## 4. Thiết kế thông tin theo hành trình quyết định

Giá thường xuất hiện ở nhiều nơi: quảng cáo, trang giới thiệu, bảng so sánh, báo giá của sales, cửa sổ nâng cấp, thanh toán, hóa đơn và trang quản lý thuê bao. Người dùng không nên phải ghép những nơi này như một câu đố để hiểu giao dịch.

```mermaid
flowchart TD
    A["Xem gói, đơn vị và kỳ thu"] --> B["Chọn số người và tiện ích"]
    B --> C{"Cấu hình đáp ứng điều kiện?"}
    C -->|Không| D["Giải thích mức tối thiểu và cho sửa"]
    D --> B
    C -->|Có| E["Xem tổng hôm nay và điều kiện gia hạn"]
    E --> F{"Giá hoặc cấu hình có thay đổi?"}
    F -->|Có| B
    F -->|Không| G["Chủ động xác nhận đúng tổng"]
    G --> H["Đối chiếu kết quả và biên nhận"]
    H --> I["Xem quyền sử dụng và quản lý gia hạn"]
```

Hai điểm quay lại bảo vệ quyết định mua: cấu hình chưa hợp lệ phải được sửa rõ ràng; cấu hình đã đổi phải được xác nhận lại. Đi tới bước đối chiếu kết quả không có nghĩa giao dịch đã thành công, nên chỉ hiển thị biên nhận thành công khi trạng thái thanh toán đã được xác minh.

### Khi khám phá và so sánh

Trang giá nên cho phép so các gói theo cùng cơ sở:

- Hiển thị rõ đơn vị, chu kỳ thanh toán đang được chọn và khoản tối thiểu.
- Nếu dùng công tắc tháng/năm, ghi nhãn thể hiện cả kỳ thu tiền; không chỉ đổi con số rồi để người dùng tự đoán.
- So sánh các tính năng quyết định khả năng sử dụng: giới hạn dữ liệu, số dự án, quyền quản trị, tích hợp, hỗ trợ và khả năng xuất dữ liệu nếu chúng khác nhau giữa các gói.
- Dùng cùng định nghĩa cho một quyền lợi trên mọi gói. “Không giới hạn” không phù hợp nếu thực tế tồn tại giới hạn ảnh hưởng đáng kể tới cách khách hàng dùng sản phẩm.
- Nếu ghi “từ…”, nêu điều kiện để thực sự mua được ở mức đó. Với nhóm tối thiểu 5 người, chỉ nêu giá một người mà không cho biết khoản tối thiểu sẽ khiến nhiều nhóm nhỏ ước tính sai.

Chi tiết kỹ thuật ít liên quan có thể nằm trong phần mở rộng. Thông tin làm thay đổi số tiền, kỳ thu hoặc quyền sử dụng cần hiện rõ ở nơi người dùng đưa ra lựa chọn.

### Khi cấu hình và trước thanh toán

Tóm tắt đơn hàng phải cập nhật khi người dùng đổi số lượng, thời hạn hoặc tiện ích:

```text
Gói: Nhóm, thanh toán năm
Số người trả phí: 10
Đơn giá quy đổi: 99.000 đồng/người/tháng
Thời gian đã mua: 12 tháng
Tổng phải trả hôm nay: 11.880.000 đồng
Gia hạn: tự động sau 12 tháng nếu chưa tắt gia hạn
Kỳ tiếp theo: 11.880.000 đồng/năm nếu giá và số người không đổi
Tiện ích mua thêm: không có

[Nút xác nhận: Thanh toán 11.880.000 đồng]
```

Trong giao diện thật, hiển thị ngày gia hạn cụ thể khi đã xác định được, thay vì chỉ dùng “sau 12 tháng”. Nếu thuế hoặc phí phụ thuộc địa chỉ, nói rõ phần chưa được tính từ sớm và cập nhật tổng sau khi có thông tin cần thiết, trước thao tác chấp nhận trả tiền.

Nút xác nhận cần phản ánh đúng hệ quả. “Tiếp tục” không đủ rõ nếu nhấn nút sẽ thu tiền ngay. Không đưa một tiện ích trả phí vào đơn chỉ vì người dùng không bỏ một ô đã được tích sẵn.

### Sau khi mua và khi quản lý gói

Biên nhận, trang quản lý gói và thông báo cần dùng cùng dữ kiện với thanh toán:

- Gói, số lượng, khoản đã thu và thời gian quyền sử dụng.
- Ngày, số tiền hoặc cách tính cho lần thu tiếp theo.
- Những thay đổi đang chờ có hiệu lực.
- Đường dẫn quản lý gói và tắt gia hạn dễ tìm.
- Hệ quả của hủy: ngày mất quyền truy cập, xử lý dữ liệu, điều kiện hoàn tiền thực sự áp dụng.

Một thông báo đã gửi không chứng minh khách hàng đã hiểu hoặc đã đọc. Thông tin thiết yếu vẫn cần xuất hiện trong sản phẩm khi họ xem và thay đổi thuê bao.

## Lỗi thường gặp và cách sửa

Cơ chế gây hiểu lầm có thể đến từ nội dung, bố cục, mặc định hoặc logic hệ thống. PM cần đánh giá tác động thực tế thay vì chỉ hỏi đội ngũ có cố ý hay không.

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Phí bắt buộc chỉ xuất hiện ở bước cuối | Người mua so sánh dựa trên một tổng thấp hơn thực tế | Đưa phí bắt buộc vào tổng sớm nhất có thể; giải thích rõ phần chưa xác định |
| Giá quy đổi lấn át khoản phải trả trước | Khách tưởng được trả từng tháng | Đặt nhãn “thanh toán năm” và tổng trả trước cạnh con số quy đổi |
| Tiện ích trả phí được chọn sẵn | Khách mua thêm dù không chủ động chọn | Để khách tự thêm; nêu giá và cập nhật tổng ngay |
| Dùng thử tự chuyển sang trả phí nhưng không báo rõ | Khách không dự tính lần thu đầu tiên | Nêu ngày kết thúc, khoản thu tiếp theo và cách dừng trước khi đăng ký |
| Nút mua nổi bật, đường hủy bị giấu hoặc gây vòng lặp | Khách khó thực hiện lựa chọn dừng | Cho phép tự quản lý, xác nhận rõ và không ép đi qua nhiều màn thuyết phục |
| Giá gạch ngang không có cơ sở so sánh thực | Khách đánh giá quá cao ưu đãi | Dùng giá tham chiếu có căn cứ và giải thích điều kiện áp dụng |
| Đồng hồ ưu đãi tự chạy lại hoặc khan hiếm không có thật | Tạo áp lực bằng thông tin sai | Chỉ nêu thời hạn, số lượng thực và thực thi nhất quán |
| Nút từ chối mang ý chê bai | Gây áp lực cảm xúc thay cho cung cấp thông tin | Dùng lựa chọn trung tính như “Giữ gói hiện tại” |
| Tự động nâng gói khi vượt hạn mức mà khách không biết | Phát sinh cam kết hoặc khoản thu ngoài dự tính | Báo trước, cho quyền kiểm soát và xác nhận phù hợp trước thay đổi |

## 5. Thuyết phục có căn cứ và quyền lựa chọn


Một sản phẩm có thể giới thiệu lợi ích, giải thích vì sao gói năm rẻ hơn hoặc đề xuất gói theo nhu cầu được người dùng cung cấp. Điểm cần xem xét là tính đúng đắn và quyền lựa chọn:

- “Phù hợp cho nhóm cần phân quyền quản trị” có cơ sở nếu gói thực sự có tính năng đó.
- “Phổ biến nhất” cần dữ liệu hỗ trợ và phạm vi diễn đạt phù hợp, không nên chỉ là nhãn trang trí cho gói có biên lợi nhuận cao nhất.
- Gợi ý nâng gói phải cho biết chi phí và quyền lợi thay đổi; giữ gói hiện tại vẫn là một lựa chọn rõ ràng.
- Không được gọi một trải nghiệm là miễn phí nếu khách buộc phải trả một khoản không thể tránh để nhận điều đã được quảng cáo là miễn phí.

## 6. Các tình huống dễ sai dù đã có bảng giá

### Dùng thử và ưu đãi kỳ đầu

Một lời mời dùng thử cần làm rõ:

1. Dùng thử bắt đầu, kết thúc khi nào và có giới hạn gì.
2. Có cần phương thức thanh toán không.
3. Hết thử thì tài khoản dừng, chuyển gói miễn phí hay tự thu tiền.
4. Khoản thu đầu tiên, chu kỳ tiếp theo và điều kiện ưu đãi.
5. Cách dừng trước khi bị thu tiền.

Ví dụ giả định: “Dùng thử 14 ngày, không cần thẻ. Hết 14 ngày, tài khoản chuyển sang gói Miễn phí. Chỉ thu tiền nếu bạn chủ động mua gói trả phí.” Cách diễn đạt này chỉ được dùng nếu sản phẩm thực hiện đúng cơ chế đó.

Nếu dùng thử yêu cầu thẻ và tự gia hạn, không được sao chép câu trên rồi để hệ thống vẫn thu tiền. Nội dung và logic phải được thiết kế cùng nhau. Các thông báo nhắc trước một lần thu cũng cần nhất quán với thời hạn dùng thử và múi giờ hiển thị.

Với ưu đãi kỳ đầu, hiển thị mức giá sau ưu đãi gần mức giá đang quảng cáo. Chẳng hạn, một tình huống khác có giá 79.000 đồng cho tháng đầu và 129.000 đồng/tháng từ tháng thứ hai thì không nên chỉ gọi là “gói 79.000 đồng/tháng”. Đây là ca độc lập, không phải một mức giá bổ sung của NhómViệc trong ví dụ xuyên suốt.

### Giá theo mức sử dụng

Với phí biến đổi, không thể hứa trước một tổng cố định nếu chưa biết mức dùng. Cần làm rõ:

- Đơn vị đo: một yêu cầu được tính khi gửi, khi xử lý thành công hay theo tiêu chí nào khác.
- Mức được bao gồm, đơn giá vượt mức, quy tắc làm tròn và thời điểm đặt lại hạn mức.
- Phạm vi cộng dồn: theo tài khoản, nhóm hay từng dự án.
- Độ trễ cập nhật dữ liệu chi phí.
- Cảnh báo, quyền thay đổi ngân sách và hành vi khi chạm giới hạn.

Ví dụ giả định độc lập:

```text
Phí nền mỗi tháng: 200.000 đồng
Đã gồm: 10.000 lượt xử lý thành công
Phần vượt mức: 20 đồng/lượt xử lý thành công
Mức dùng giả định: 12.500 lượt trong tháng
Tổng minh họa: 200.000 + (12.500 - 10.000) × 20 = 250.000 đồng
```

Ví dụ cần ghi rõ các giả định về thuế, phí và đơn vị nếu được dùng trong giao diện thật. Một máy tính ước lượng phải được gọi là ước lượng; không đặt kết quả bên cạnh nhãn “tổng cuối cùng” khi số lượt thực tế còn có thể thay đổi.

Phân biệt **ngưỡng cảnh báo** và **giới hạn chi tiêu cứng**. Cảnh báo không ngăn phát sinh phí. Nếu cho phép giới hạn cứng, cần giải thích dịch vụ nào bị tạm dừng khi đạt giới hạn và xử lý thế nào với lượt đã bắt đầu nhưng chưa được ghi nhận. Không hứa chắc “không bao giờ vượt ngân sách” khi hệ thống đo lường hoặc chặn chưa bảo đảm điều đó.

### Đổi số lượng, đổi gói và mua qua nhiều kênh

Khi người dùng thêm thành viên giữa kỳ, màn xác nhận nên tách:

- Khoản tính thêm ngay cho thời gian còn lại, nếu có.
- Giá mới ở kỳ tiếp theo.
- Số lượng thành viên bị tính phí sau thay đổi.
- Thời điểm có hiệu lực và việc có gia hạn thời hạn cam kết hay không.

Nếu có giảm gói chỉ hiệu lực cuối kỳ, cần nói rõ trước khi xác nhận. “Đã giảm gói” có thể khiến khách tưởng hóa đơn hiện tại giảm ngay; “Đã lên lịch chuyển sang gói Cơ bản vào ngày…” chính xác hơn.

Nếu mua qua website, cửa hàng ứng dụng hoặc hợp đồng sales có khác biệt về phí, quyền lợi hay nơi quản lý thuê bao, hướng dẫn đúng theo kênh giao dịch. Không đưa khách vào một hướng dẫn hủy không thể áp dụng cho hợp đồng họ đã mua.

## 7. Biến nguyên tắc thành yêu cầu sản phẩm có thể kiểm thử

Một yêu cầu như “trang giá phải rõ ràng” quá rộng để đội thiết kế và kỹ thuật xác nhận đã làm xong. PM nên mô tả tình huống, thông tin phải xuất hiện và kết quả hệ thống.

### Ví dụ tiêu chí nghiệm thu cho NhómViệc

| Tình huống | Điều cần quan sát được |
|---|---|
| Chọn thanh toán năm với 10 người | Có đơn giá 99.000 đồng/người/tháng quy đổi và tổng trả trước 11.880.000 đồng |
| Nhập 3 người | Hiển thị tối thiểu 5 người, tổng tiền tương ứng và yêu cầu khách chấp nhận số lượng; không âm thầm thu 5 người |
| Chuyển từ năm sang tháng | Cập nhật thành 1.290.000 đồng/tháng cho 10 người; bỏ tuyên bố tiết kiệm của lựa chọn năm |
| Thêm tiện ích có phí | Khách chủ động chọn, thấy giá tiện ích và tổng mới trước khi xác nhận |
| Chuẩn bị thu tiền | Hiển thị tổng hôm nay, chu kỳ, tự gia hạn và hệ quả của nút xác nhận |
| Tắt gia hạn gói năm | Xác nhận đã tắt, nêu ngày quyền sử dụng kết thúc; không ám chỉ có hoàn tiền tự động |
| Giá thay đổi trong lúc khách đang mua | Không thu tổng mới một cách bất ngờ; cho khách xem lại trước khi chấp nhận |

Với nhóm 3 người, khoản tối thiểu của lựa chọn năm là 99.000 × 5 × 12 = 5.940.000 đồng. Giao diện có thể giải thích tối thiểu 5 ghế và cho phép sửa lựa chọn; không được giữ nhãn “3 người” nhưng tính tiền 5 người mà không thể hiện rõ.

### Khả năng tiếp cận cũng ảnh hưởng sự minh bạch

- Chữ về tổng thanh toán và điều kiện quan trọng phải đọc được, không dùng độ tương phản thấp để làm chúng chìm đi.
- Không chỉ dùng màu sắc để phân biệt tháng/năm hoặc khoản miễn phí/có phí.
- Điều khiển chu kỳ và số lượng phải sử dụng được bằng bàn phím và công nghệ hỗ trợ.
- Thông tin quan trọng không chỉ hiện khi rê chuột, vì người dùng màn hình cảm ứng có thể không mở được.
- Bản di động không được cắt mất nhãn “người/tháng” hoặc giấu tổng năm ra khỏi ngữ cảnh chọn gói.
- Định dạng tiền tệ, dấu phân cách và ngôn ngữ phải giúp người mua nhận biết đúng đồng tiền, tránh nhầm dấu thập phân với dấu phân cách hàng nghìn.

Đội ngũ cũng cần kiểm tra việc giữ nguyên lựa chọn khi khách quay lại bước trước hoặc khôi phục phiên. Một mặc định bị đặt lại từ tháng sang năm có thể làm thay đổi giao dịch mà khách không nhận ra.

## 8. Kiểm chứng khách hàng có hiểu đúng hay không

### Bắt đầu từ một giả thuyết có thể bác bỏ

Ví dụ: “Đặt tổng trả trước cạnh đơn giá quy đổi sẽ giúp người mua nhận biết khoản bị thu hôm nay tốt hơn mà không làm giảm khả năng tìm gói phù hợp.”

Cần kiểm tra sự hiểu biết bằng câu hỏi không gợi ý đáp án:

- “Bạn chọn gói cho nhóm 10 người. Nếu mua lựa chọn này, hôm nay sẽ bị thu bao nhiêu?”
- “Khoản 99.000 đồng áp dụng cho ai và cho thời gian nào?”
- “Nếu dùng hai tháng rồi tắt gia hạn, điều gì xảy ra với tiền đã trả và quyền sử dụng?”
- “Bạn sẽ làm gì nếu muốn giảm số người cho kỳ sau?”

Tránh hỏi “Bạn có thấy rõ rằng phải trả trước cả năm không?” vì chính câu hỏi đã cung cấp thông tin cần kiểm tra.

Cho người tham gia dùng giao diện trong bối cảnh thực tế, ghi nhận câu trả lời trước khi giải thích. Kết hợp suy nghĩ thành lời với thao tác quan sát được. Tách người đang mua lần đầu khỏi người đã quen bảng giá; hai nhóm có mức hiểu biết ban đầu khác nhau.

### Nghiên cứu nhỏ và thử nghiệm định lượng có vai trò khác nhau

Một vòng thử nhỏ giúp phát hiện cách hiểu sai và nguyên nhân. Ví dụ, nhóm có thể đặt ngưỡng nội bộ trước thử nghiệm là ít nhất 8 trong 10 người trả lời đúng khoản thu hôm nay, đồng thời không còn một kiểu hiểu sai nghiêm trọng lặp lại về gia hạn. Đây chỉ là cổng kiểm tra định tính giả định cho tình huống học tập, không phải tiêu chuẩn chung hay bằng chứng thống kê rằng toàn bộ khách hàng đều hiểu.

Nếu triển khai A/B, cả hai phương án đều phải đáp ứng mức minh bạch tối thiểu đã chấp nhận. Không dùng một phương án giấu phí làm đối chứng chỉ để đo mức tăng doanh thu. Xác định trước thước đo, thời gian quan sát, phân khúc và quy tắc dừng; thiết kế thử nghiệm cần đủ dữ liệu cho quyết định mà nhóm muốn đưa ra.

## 9. Đọc số liệu theo chất lượng quyết định, không chỉ giao dịch

Một bản thiết kế rõ hơn có thể làm giảm số khách chọn gói năm vì những người chỉ cần dùng ngắn hạn nhận ra tháng phù hợp hơn. Đó chưa đủ để kết luận bản thiết kế kém hiệu quả. PM cần xem đồng thời giá trị kinh doanh và mức độ lựa chọn phù hợp của khách hàng.

| Nhóm đo lường | Ví dụ chỉ số | Lưu ý khi diễn giải |
|---|---|---|
| Hiểu biết | Tỷ lệ trả lời đúng tổng hôm nay, kỳ thu tiếp, điều kiện hủy trong nghiên cứu | Khảo sát tự nguyện có thể không đại diện cho mọi người mua |
| Hành trình | Tỷ lệ hoàn tất, quay lại đổi chu kỳ, bỏ ở bước xem tổng | Bỏ mua có thể do nhìn thấy chi phí thật, không phải lỗi giao diện |
| Bất ngờ về giá | Liên hệ hỗ trợ về khoản thu ngoài dự tính trên 1.000 khách mua mới | Cần quy tắc phân loại nhất quán và xem nội dung phản hồi |
| Chất lượng bán hàng | Yêu cầu hoàn tiền, tranh chấp thanh toán, hủy sớm theo nhóm khách mua | Các tín hiệu có độ trễ; phải dùng cùng khoảng thời gian quan sát |
| Giá trị sản phẩm | Kích hoạt, sử dụng tính năng cốt lõi, duy trì theo gói | Phân biệt người phù hợp hơn với ảnh hưởng riêng của giá |
| Kinh tế | Doanh thu sau hoàn tiền, chi phí hỗ trợ, khả năng duy trì | Không dùng riêng tiền thu trước để đánh giá chất lượng dài hạn |

### Một ví dụ đọc dữ liệu

Giả sử hai phiên bản đều có 1.000 lượt truy cập đủ điều kiện và được theo dõi trong cùng một khoảng thời gian:

| Kết quả giả định | Phiên bản A | Phiên bản B |
|---|---:|---:|
| Khách hoàn tất mua | 100 | 95 |
| Liên hệ hỗ trợ vì không ngờ bị thu cả năm | 12 | 3 |
| Tỷ lệ liên hệ loại này trên khách mua | 12% | Khoảng 3,2% |

B có tỷ lệ mua 9,5%, thấp hơn 10% của A, nhưng ít phản ánh bất ngờ về thu tiền hơn. Không thể tuyên bố B chắc chắn tốt hơn chỉ với bảng này. Cần xem phân bổ ngẫu nhiên, độ bất định, doanh thu sau hoàn tiền, chất lượng sử dụng và phản hồi của người mua. Mẫu số cũng phải đúng: 3/95 là tỷ lệ trên khách mua, khác với 3/1.000 là tỷ lệ trên người truy cập.

Đặt các chỉ số bảo vệ trước khi ra mắt, chẳng hạn lỗi tính tiền, khoản thu không khớp xác nhận và hiểu sai lặp lại về tổng trả trước. Những lỗi này cần được xử lý ngay, không chờ đủ thời gian của thử nghiệm tăng trưởng.

## 10. Trách nhiệm phối hợp và xử lý khi có sai lệch

Minh bạch giá không thể giao hoàn toàn cho người viết nội dung. Một phân công có thể áp dụng:

- **PM:** xác định đối tượng, nguyên tắc gói, hành vi mong đợi, ưu tiên và tiêu chí ra mắt.
- **Thiết kế và nội dung:** tổ chức thông tin, ngôn ngữ, điều khiển lựa chọn và khả năng tiếp cận.
- **Kỹ thuật và thanh toán:** tính tổng, đơn vị sử dụng, phiên bản giá, thay đổi giữa kỳ và dữ kiện hiển thị.
- **Tài chính:** kiểm tra cách thể hiện và tính các khoản bắt buộc thuộc trách nhiệm của mình.
- **Pháp chế hoặc chuyên gia phù hợp:** xác minh yêu cầu tại thị trường phục vụ, không chỉ duyệt một câu chú thích mẫu.
- **Sales và hỗ trợ:** dùng cùng bảng giá, phát hiện lời hứa sai lệch và phản hồi những trường hợp khách hiểu nhầm.
- **Dữ liệu:** thống nhất sự kiện, mẫu số, nhóm khách và thời gian đo.

Trước một đợt đổi giá, lập danh sách bề mặt cần cập nhật và nhóm khách chịu ảnh hưởng. Khách đang ở hợp đồng cũ, đang dùng thử hoặc đã có báo giá còn hiệu lực có thể cần các luồng khác nhau. Không tự suy ra chính sách áp dụng giá mới cho mọi khách hiện tại.

Nếu phát hiện tổng xác nhận và số tiền thu thực tế không khớp:

1. Xác định và ngăn tiếp tục phát sinh giao dịch sai trong phạm vi bị ảnh hưởng.
2. Bảo toàn dữ liệu cần thiết để đối chiếu, không sửa lịch sử giao dịch để làm chúng trông khớp nhau.
3. Xác định khách hàng, phiên bản giá và khoảng thời gian liên quan.
4. Phối hợp nhóm phụ trách để đưa ra cách sửa, hoàn khoản thu sai nếu phù hợp và thông báo rõ cho khách bị ảnh hưởng.
5. Sửa cả nguyên nhân trong tính tiền lẫn thông tin hiển thị; bổ sung kiểm tra tránh tái diễn.

Lời xin lỗi hoặc câu hỏi thường gặp không thay thế việc sửa khoản thu sai. Ngược lại, ngay cả khi hệ thống thu đúng theo điều kiện đã công bố, một kiểu hiểu nhầm phổ biến vẫn là bằng chứng cần cải thiện thiết kế.

## Bài thực hành

Các bài 1–3 là các ca độc lập, không bổ sung mức giá hay chính sách cho NhómViệc. Thứ tự đi từ chuẩn hóa thông tin đến xử lý biến động và thiết kế đầu-cuối.

### Bài 1. Từ đơn giá sang tổng thanh toán

Một công cụ thu 150.000 đồng/tài khoản/tháng, thu trước từng quý 3 tháng, tối thiểu 2 tài khoản. Nhóm đang mua 3 tài khoản; không có phí thêm, các giá đã gồm khoản bắt buộc. Bản nháp ghi “150.000 đồng/tháng, bắt đầu ngay”. Chưa có dữ kiện về tự gia hạn hoặc hoàn tiền.

**Đầu ra:** Tính tổng hôm nay, viết lại một thẻ giá tối đa 4 dòng và liệt kê 2 thông tin chính sách cần xác nhận trước khi cho thanh toán. Không tự điền chính sách còn thiếu.

### Bài 2. Ước lượng không phải giới hạn cứng

Một dịch vụ có phí nền 200.000 đồng/tháng, gồm 10.000 lượt xử lý thành công; vượt mức tính 20 đồng/lượt thành công. Mọi khoản bắt buộc đã nằm trong các giá này. Tháng chưa kết thúc, bộ đếm đã ghi nhận 12.500 lượt và cập nhật trễ tối đa 1 giờ. Người dùng đặt cảnh báo ở 250.000 đồng; hệ thống chỉ gửi cảnh báo, không dừng xử lý.

**Đầu ra:** Tính chi phí từ dữ liệu đã ghi nhận; viết nhãn chi phí và một cảnh báo tối đa 3 câu; giải thích vì sao không thể ghi “Hóa đơn cuối cùng 250.000 đồng, không bao giờ vượt ngân sách”.

### Bài 3. Mức tối thiểu và thay đổi giá trước xác nhận

Một gói năm có đơn giá quy đổi 99.000 đồng/người/tháng, thu trước 12 tháng, tối thiểu 5 ghế. Khách nhập nhu cầu 3 người; sau giải thích họ chủ động chọn mua 5 ghế. Trước khi xác nhận, báo giá hết hiệu lực và hệ thống trả đơn giá mới 105.000 đồng/người/tháng. Các số tiền đã gồm khoản bắt buộc; chưa có giao dịch thu tiền.

**Đầu ra:** Tính hai tổng trước và sau đổi giá; viết 3 tiêu chí Given–When–Then bao phủ nhập dưới tối thiểu, thay đổi giá và khách không chấp nhận giá mới. Không giả định được giữ giá cũ hoặc tự động chấp nhận giá mới.

### Bài 4. Thiết kế đề nghị mua đầu-cuối

Dữ kiện NhómViệc: gói tháng 129.000 đồng/người/tháng; gói năm tương đương 99.000 đồng/người/tháng và trả trước 12 tháng; cả hai tối thiểu 5 người. Trưởng nhóm mua 10 người, không có tiện ích hay phí vượt mức; số tiền đã gồm khoản bắt buộc. Gói năm tự gia hạn nếu chưa tắt; tắt gia hạn chỉ dừng khoản thu kỳ sau, giữ quyền sử dụng đến hết kỳ đã mua, không hoàn theo tỷ lệ khi tự hủy. Giá và số người giữ nguyên trong phép so sánh.

Một màn chọn gói hiện ghi:

> Gói Nhóm: **99.000 đồng/tháng**. Tiết kiệm 23%! Hủy bất cứ lúc nào.  
> [Bắt đầu]

Bạn đang thiết kế cho trưởng nhóm cần mua 10 tài khoản. Hãy:

1. Liệt kê ít nhất bốn khả năng hiểu sai có thể ảnh hưởng đến quyết định mua.
2. Viết lại thẻ giá, giữ thông điệp chính ngắn nhưng đủ điều kiện quan trọng.
3. Viết phần tóm tắt trước thanh toán, gồm khoản thu hôm nay và điều gì xảy ra ở kỳ tiếp theo.
4. Đề xuất ba câu hỏi kiểm tra hiểu biết và hai chỉ số bảo vệ sau ra mắt.
5. Giải thích liệu người chỉ cần sử dụng hai tháng có nên được mặc định hướng vào gói năm không.

Không tự thêm chính sách hoàn tiền, giảm giá hay đặc quyền chưa có trong dữ kiện. Nếu cần một thông tin để hoàn thiện giao diện mà tình huống chưa cung cấp, đánh dấu đó là thông tin cần xác nhận thay vì tự đưa ra cam kết.

## Đáp án gợi ý

<details>
<summary>Đáp án 4 bài thực hành</summary>

### Bài 1

Tổng hôm nay là 150.000 × 3 × 3 = **1.350.000 đồng cho 3 tài khoản trong 3 tháng**. Một thẻ giá có thể là:

> **150.000 đồng/tài khoản/tháng, thu trước theo quý 3 tháng.**  
> Tối thiểu 2 tài khoản. Với 3 tài khoản: **1.350.000 đồng hôm nay cho 3 tháng**.  
> [Xem chi tiết trước thanh toán]

Cần xác nhận **cơ chế gia hạn và lần thu tiếp theo**, cùng **điều kiện hủy/hoàn tiền**. Chưa cho xác nhận thanh toán khi hai nhóm điều kiện thiết yếu này chưa được làm rõ. Không thêm “hủy bất cứ lúc nào” hay “không tự gia hạn”, vì đầu vào không cho phép kết luận đó. Tổng quý phải xuất hiện cạnh đơn giá để tránh nhầm với trả từng tháng.

### Bài 2

Chi phí theo lượt đã ghi nhận là 200.000 + (12.500 − 10.000) × 20 = **250.000 đồng**. Nhãn phù hợp: “Chi phí theo dữ liệu đã ghi nhận: 250.000 đồng; dữ liệu có thể trễ đến 1 giờ, tháng chưa kết thúc.” Cảnh báo: “Bạn đã chạm ngưỡng cảnh báo 250.000 đồng theo dữ liệu hiện có. Dịch vụ vẫn tiếp tục xử lý và tính phí vượt mức; đây không phải giới hạn chi tiêu cứng.”

Không gọi đây là hóa đơn cuối vì lượt chưa ghi nhận và lượt dùng tiếp có thể làm tổng tăng. Cảnh báo chỉ cung cấp thông tin, không bảo đảm ngăn phí, nên lời hứa “không bao giờ vượt” sai với hành vi hệ thống đã cho.

### Bài 3

Tổng cũ là 99.000 × 5 × 12 = **5.940.000 đồng**; tổng mới là 105.000 × 5 × 12 = **6.300.000 đồng**, tăng **360.000 đồng**. Ba tiêu chí:

1. **Given** nhu cầu nhập là 3 người, **When** chọn gói năm, **Then** nêu tối thiểu 5 ghế và tổng 5.940.000 đồng theo giá còn hiệu lực, yêu cầu chủ động chọn mua 5 ghế trước khi tiếp tục; không giấu sự khác biệt giữa nhu cầu và số ghế mua.
2. **Given** đã chọn 5 ghế nhưng báo giá hết hiệu lực, **When** hệ thống trả đơn giá 105.000 đồng, **Then** hiển thị tổng mới 6.300.000 đồng và lý do thay đổi, vô hiệu chấp nhận cũ và yêu cầu xem lại trước khi thanh toán.
3. **Given** khách đang xem tổng mới, **When** từ chối hoặc rời luồng, **Then** không tạo giao dịch trả phí hay thuê bao mới; cho sửa cấu hình hoặc quay lại lựa chọn mà không gán sự im lặng thành đồng ý.

Mua 5 ghế và chấp nhận đơn giá mới là hai quyết định khác nhau, nên không được dùng chấp nhận thứ nhất thay cho chấp nhận thứ hai.

### Bài 4

Các khả năng hiểu sai gồm: 99.000 đồng cho cả nhóm; được thu từng tháng; không có mức tối thiểu; hủy đồng nghĩa nhận lại tiền chưa dùng; mức tiết kiệm áp dụng cho mọi thời gian sử dụng; nút “Bắt đầu” không cho biết bước tiếp theo có thu tiền hay chưa.

Một thẻ giá có thể ghi:

> **99.000 đồng/người/tháng, thanh toán năm**  
> Tối thiểu 5 người. Nhóm 10 người trả trước **11.880.000 đồng/12 tháng**.  
> Tiết kiệm khoảng 23,3% so với trả từng tháng liên tục trong 12 tháng với cùng số người. Tự gia hạn hằng năm; có thể tắt gia hạn cho kỳ sau.  
> [Xem tóm tắt thanh toán]  
> Xem điều kiện hủy và lựa chọn thanh toán tháng

Thẻ này vẫn cần phần giải thích dễ tiếp cận về chính sách không hoàn theo tỷ lệ trong tình huống giả định. Một tóm tắt trước thanh toán có thể là:

```text
Gói Nhóm, 10 người, thanh toán năm cho 12 tháng
Đơn giá quy đổi: 99.000 đồng/người/tháng
Hôm nay trả trước: 11.880.000 đồng, đã gồm khoản bắt buộc
Tự gia hạn năm; kỳ sau 11.880.000 đồng nếu giá và số người không đổi
Tắt gia hạn để dừng thu kỳ sau; dùng đến cuối kỳ đã mua
Không hoàn theo tỷ lệ khi tự hủy theo chính sách giả định
[Thanh toán 11.880.000 đồng]
```

Ngày gia hạn cụ thể lấy từ dữ kiện giao dịch khi đã xác định và phải hiện trước khi chấp nhận trả tiền; không bịa ngày trong bài giải. Không biến nút “Xem tóm tắt” thành nút thu tiền vì khách chưa chấp nhận bước thanh toán đó.

Ba câu hỏi kiểm tra không gợi ý: “Nếu chọn đề nghị này, hôm nay bạn phải trả bao nhiêu?”, “Khoản 99.000 đồng áp dụng cho ai và cho thời gian nào?”, “Nếu dùng hai tháng rồi tắt gia hạn, điều gì xảy ra với tiền đã trả và quyền sử dụng?”. Hai chỉ số bảo vệ có thể là số trường hợp thu khác tổng đã xác nhận và tỷ lệ liên hệ hỗ trợ về việc không dự tính khoản trả trước, theo dõi trên cùng nhóm khách mua. Câu hỏi đo sự hiểu trước cam kết; chỉ số bảo vệ phát hiện sai lệch khi có giao dịch thực.

Với nhu cầu dùng đúng hai tháng và 10 người, thanh toán tháng theo dữ kiện có tổng 1.290.000 × 2 = 2.580.000 đồng, thấp hơn khoản trả trước 11.880.000 đồng của gói năm. Việc nhấn mạnh mức tiết kiệm năm mà không xét thời gian dùng sẽ hướng họ tới lựa chọn không phù hợp. Giao diện nên để họ thấy lựa chọn tháng rõ ràng và hiểu đầy đủ cam kết trước khi chọn năm.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao đơn giá “đồng/người/tháng” chưa đủ để xác định khoản bị thu hôm nay?
2. Điểm khác nhau giữa thông tin sai và thông tin đúng nhưng dễ gây hiểu sai là gì? Cách sửa có nhất thiết giống nhau không?
3. Khi nào một tuyên bố “tiết kiệm 23,3%” có thể làm người mua lựa chọn sai dù phép tính đúng?
4. “Tắt gia hạn” có đồng nghĩa với “hoàn tiền và mất quyền sử dụng ngay” không? Cần nêu những hệ quả nào?
5. Vì sao không nên chỉ dùng tỷ lệ hoàn tất mua để quyết định một bản thiết kế giá tốt hơn?
6. Nếu mọi điều kiện đã nằm trong một đường dẫn chính sách nhưng nhiều người vẫn nhầm khoản trả trước, PM nên làm gì và kiểm chứng lại thế nào?

<details>
<summary>Đáp án 6 câu hỏi tự kiểm tra</summary>

1. Đơn giá chưa cho biết số người bị tính phí, kỳ thu trước, mức tối thiểu và khoản bắt buộc. Cần đủ các biến đó mới tính được tổng hôm nay; đơn vị “tháng” không xác nhận cách thanh toán từng tháng.
2. Thông tin sai không khớp sản phẩm hoặc giao dịch thực, cần sửa dữ liệu/logic và xử lý ảnh hưởng. Thông tin đúng nhưng dễ nhầm cần sửa thứ bậc, vị trí, nhãn hoặc cơ chế lựa chọn; thêm chữ vào cuối trang có thể không giải quyết được cách hiểu sai.
3. Khi giấu cơ sở so sánh cùng số người trong 12 tháng hoặc người mua chỉ cần dùng ngắn hạn. Phép tính tiết kiệm năm không chứng minh gói năm có tổng chi thấp nhất cho mọi nhu cầu, nên cần cho lựa chọn tháng rõ ràng.
4. Không thể suy ra như vậy. Phải nêu lần thu nào dừng, ngày quyền sử dụng hết hạn, cách dữ liệu được xử lý và điều kiện hoàn tiền áp dụng; NhómViệc giả định giữ quyền đến hết kỳ và không hoàn theo tỷ lệ khi tự hủy.
5. Tỷ lệ mua có thể tăng khi người dùng hiểu sai, rồi tạo hoàn tiền, hỗ trợ và hủy sớm. Cần xem cả hiểu biết, khoản thu khớp xác nhận, doanh thu sau hoàn tiền và chất lượng sử dụng trên cùng nhóm khách, cùng thời gian theo dõi.
6. Xem việc hiểu nhầm lặp lại là bằng chứng thiết kế chưa đạt, đưa tổng trả trước và kỳ thu tới gần lựa chọn, rồi kiểm tra bằng câu hỏi không gợi đáp án. Yêu cầu người tham gia tự nói khoản thu hôm nay trước khi giải thích giúp phân biệt hiểu thật với việc chỉ nhìn thấy chú thích.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi giá có đồng tiền, đơn vị tính, chu kỳ thu tiền và mức tối thiểu dễ nhận biết ở cả màn rộng lẫn di động.
- [ ] Tổng trả hôm nay khớp công thức theo số lượng và kỳ mua; khoản bắt buộc đã được tính hoặc phần chưa xác định được nêu rõ trước xác nhận cuối.
- [ ] Giá quy đổi theo tháng luôn đi cùng khoản trả trước năm/quý trong ngữ cảnh chọn gói, không tạo ấn tượng được trả từng tháng.
- [ ] Mọi tuyên bố tiết kiệm có cùng số lượng, thời gian và cơ sở so sánh; không ngầm áp dụng kết quả cả năm cho người dùng ngắn hạn.
- [ ] Tiện ích trả phí không được chọn sẵn; đổi gói, số lượng hoặc giá làm cập nhật tổng và yêu cầu xem lại khi cần.
- [ ] Ca nhập dưới mức tối thiểu hiển thị đúng số ghế phải mua và chỉ tiếp tục sau lựa chọn chủ động của khách.
- [ ] Ngày/điều kiện gia hạn, mức giá sau ưu đãi và hệ quả hủy được xác nhận trước khi thu tiền; không suy diễn quyền hoàn tiền.
- [ ] Phí sử dụng nêu đơn vị đo, công thức, độ trễ; cảnh báo ngân sách được phân biệt rõ với giới hạn chi tiêu cứng.
- [ ] Nút xác nhận nêu đúng hành động thu tiền; biên nhận, trạng thái thất bại và trang quản lý gói khớp kết quả giao dịch thực.
- [ ] Luồng tắt gia hạn dễ tìm, dùng được bằng bàn phím, xác nhận ngày hết quyền sử dụng và đúng kênh đã mua.
- [ ] Kiểm tra hiểu biết dùng câu hỏi không gợi ý; chỉ số bảo vệ, mẫu số, thời gian theo dõi và trách nhiệm xử lý sai lệch đã được thống nhất.
- [ ] Nội dung, logic thanh toán và điều kiện theo từng thị trường đã được các nhóm phụ trách rà soát; không coi bài học là kết luận pháp lý áp dụng cho mọi nơi.

## Kết luận

Một đề nghị giá tốt cho phép khách hàng biết họ mua gì, phải trả gì và có thể thay đổi quyết định như thế nào. PM cần làm cho các câu trả lời này nhất quán từ trang so sánh đến thanh toán và quản lý thuê bao; kiểm chứng bằng sự hiểu biết và hành vi thực tế; theo dõi cả doanh thu lẫn những dấu hiệu bất ngờ sau mua. Khi thông tin rõ ràng làm khách chọn một gói phù hợp hơn, đó là dữ liệu có giá trị cho định vị, đóng gói và lộ trình sản phẩm.

## Tài liệu tham khảo

- [Federal Trade Commission (FTC)](https://www.ftc.gov/): Tra cứu báo cáo **Bringing Dark Patterns to Light** để đối chiếu các dạng che giấu chi phí, dẫn dắt lựa chọn và gây khó khi hủy; không suy rộng tài liệu Hoa Kỳ thành quy định chung cho mọi thị trường.
- [Organisation for Economic Co-operation and Development (OECD)](https://www.oecd.org/): Tra cứu báo cáo **Dark commercial patterns** để nghiên cứu cách thiết kế giao diện ảnh hưởng quyết định người tiêu dùng và hệ quả đối với niềm tin.
- [W3C Web Accessibility Initiative: WCAG](https://www.w3.org/WAI/standards-guidelines/wcag/): Tra cứu hướng dẫn về độ tương phản, thao tác bàn phím, nhãn điều khiển và ngăn lỗi tài chính khi rà soát trang giá, thanh toán và quản lý thuê bao.

FTC và OECD được dẫn bằng trang gốc chính thức cùng tên báo cáo để tránh suy đoán đường dẫn tài liệu. Khi dùng cho một đợt ra mắt, nhóm phụ trách cần kiểm tra phiên bản tài liệu và yêu cầu đang áp dụng tại thị trường phục vụ.
