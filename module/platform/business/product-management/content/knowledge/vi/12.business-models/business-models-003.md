# So sánh mô hình thuê bao, giao dịch, quảng cáo, cấp phép và freemium

> **Trọng tâm bài học:** So sánh năm cách kiếm tiền theo bên trả tiền, nhịp giá trị, sự kiện thu tiền và chi phí phục vụ, thay vì chỉ nhìn doanh thu dự kiến. **Nguyên tắc cốt lõi:** Chọn mô hình bằng bằng chứng hành vi trên cùng phạm vi đo lường; freemium là cách chia quyền lợi nên có thể kết hợp với thuê bao, giao dịch hoặc cấp phép mà không tạo thêm một khoản doanh thu độc lập.

## Mục tiêu học tập

- Phân biệt cơ chế thu tiền, đơn vị tính giá, cấu trúc gói và quyền sử dụng trong năm cách tiếp cận.
- Tính doanh thu, GMV, MRR và đóng góp sau chi phí biến đổi với mẫu số, kỳ đo và giả định nhất quán.
- So sánh mức độ phù hợp của từng mô hình với nhịp giá trị, bên giữ ngân sách và năng lực vận hành.
- Thiết kế hồ sơ quyết định gồm ranh giới gói, phép thử, chỉ số kinh doanh và chỉ số bảo vệ trải nghiệm.
- Xử lý hoàn tiền, thanh toán thất bại và thay đổi phạm vi cấp phép mà không đếm trùng doanh thu hoặc khóa dữ liệu tùy tiện.

Một sản phẩm được sử dụng nhiều chưa chắc đã tạo ra một hoạt động kinh doanh bền vững. Người dùng có thể thích một tiện ích nhưng chỉ cần nó mỗi năm một lần; doanh nghiệp có thể sẵn sàng trả tiền trong khi người dùng cuối không có quyền mua; một ứng dụng miễn phí có thể tăng trưởng nhanh nhưng chi phí phục vụ tăng nhanh hơn doanh thu.

Trong quản lý sản phẩm, chọn mô hình kinh doanh là thiết kế mối liên hệ giữa **giá trị người dùng nhận được, người trả tiền, sự kiện tạo doanh thu và chi phí cung cấp giá trị**. Quyết định này ảnh hưởng trực tiếp đến định vị, ưu tiên tính năng, lộ trình, cách ra mắt và hệ thống đo lường. Không nên đợi đến khi sản phẩm hoàn thành mới quyết định thu tiền bằng cách nào.

Bài học này so sánh năm cách tiếp cận thường gặp: thuê bao, giao dịch, quảng cáo, cấp phép và freemium. Các tình huống, tên sản phẩm và số liệu dưới đây đều là ví dụ giả định phục vụ học tập, không phải dữ liệu thị trường hay mức giá khuyến nghị.

## 1. Trước khi so sánh: phân biệt mô hình, giá và gói sản phẩm

Một quyết định kiếm tiền có ít nhất năm lớp khác nhau:

| Lớp quyết định | Câu hỏi cần trả lời | Ví dụ giả định |
|---|---|---|
| Khách hàng và bên trả tiền | Ai sử dụng, ai quyết định mua, ai thanh toán? | Giáo viên sử dụng, nhà trường mua |
| Cơ chế thu tiền | Tiền phát sinh theo quan hệ nào? | Thuê bao hàng tháng hoặc phí theo giao dịch |
| Đơn vị tính giá | Khách hàng trả theo đại lượng nào? | Số tài khoản, số lớp học hoặc số lượt xử lý |
| Cấu trúc gói | Quyền lợi được chia thành những gói nào? | Miễn phí, cá nhân, tổ chức |
| Mức giá và điều kiện | Bao nhiêu tiền, trong bao lâu, bao gồm những gì? | Giá theo tháng, hạn mức sử dụng, điều kiện gia hạn |

Đổi giá từ 80.000 đồng sang 100.000 đồng không tự động là đổi mô hình kinh doanh. Ngược lại, chuyển từ bán từng lượt sang thuê bao không giới hạn là thay đổi quan hệ giữa giá trị, doanh thu và rủi ro chi phí, dù số tiền một khách hàng thường trả có vẻ tương đương.

**Freemium không nằm cùng một trục phân loại hoàn toàn với bốn mô hình còn lại.** Đây chủ yếu là cách chia quyền lợi miễn phí và trả phí để thu hút, phục vụ rồi chuyển đổi một phần người dùng. Phần trả phí có thể là thuê bao, mua một lần, phí giao dịch hoặc cấp phép. Một sản phẩm vừa freemium vừa thu thuê bao không phải là hai nguồn doanh thu độc lập nếu cùng một khoản tiền đang được mô tả theo hai góc nhìn.

Tương tự, cấp phép là cấp quyền sử dụng theo phạm vi thỏa thuận, còn thuê bao nhấn mạnh quan hệ trả tiền định kỳ. Một giấy phép sử dụng phần mềm có thời hạn và gia hạn hàng năm có thể mang cả hai đặc điểm. Khi phân tích, phải nói rõ đang so sánh **quyền sử dụng**, **chu kỳ thanh toán** hay **động cơ mua**, tránh tạo ra các nhóm loại trừ nhau một cách giả tạo.

## 2. Bản đồ so sánh nhanh

| Tiêu chí | Thuê bao | Giao dịch | Quảng cáo | Cấp phép | Freemium |
|---|---|---|---|---|---|
| Sự kiện tạo tiền | Duy trì quyền truy cập hoặc dịch vụ theo kỳ | Một giao dịch đủ điều kiện thu phí | Phân phối quảng cáo theo thỏa thuận | Cấp quyền sử dụng theo phạm vi đã bán | Người dùng nâng cấp hoặc thực hiện hành vi trả phí |
| Bên trả tiền điển hình | Cá nhân hoặc tổ chức sử dụng | Người mua, người bán hoặc cả hai | Nhà quảng cáo | Cá nhân, doanh nghiệp hoặc đơn vị triển khai | Một phần người dùng hoặc tổ chức mua thay họ |
| Nhịp giá trị phù hợp | Có nhu cầu lặp lại | Giá trị gắn với từng lần hoàn thành | Có sự chú ý phù hợp với nhu cầu quảng cáo | Có nhu cầu sở hữu quyền sử dụng xác định | Có giá trị miễn phí bền vững và lý do nâng cấp rõ |
| Đòn bẩy chính | Khách trả tiền, giữ chân, mở rộng tài khoản | Số giao dịch, giá trị giao dịch, tỷ lệ phí | Lượng quảng cáo hợp lệ, mức giá, nhu cầu mua | Số hợp đồng, giá trị quyền, gia hạn và mở rộng | Kích hoạt, giữ chân miễn phí, chuyển đổi, giữ chân trả phí |
| Chi phí dễ bị bỏ sót | Phục vụ người dùng nặng, hỗ trợ, thanh toán thất bại | Thanh toán, gian lận, hoàn tiền, tranh chấp | Hạ tầng quảng cáo, kiểm soát nội dung, tác động lên trải nghiệm | Bán hàng, triển khai, hỗ trợ, tùy biến | Phục vụ nhóm miễn phí và chống lạm dụng hạn mức |
| Lệch động cơ thường gặp | Làm khó việc hủy để giữ doanh thu | Tăng số giao dịch kể cả khi không tạo thêm giá trị | Tăng thời gian xem thay vì kết quả của người dùng | Ưu tiên yêu cầu riêng của hợp đồng lớn | Cắt quá nhiều giá trị miễn phí hoặc làm nâng cấp gây nhầm lẫn |

Bảng này là điểm khởi đầu cho đặt giả thuyết, không phải công thức chọn mô hình. Một nhu cầu lặp lại vẫn có thể được phục vụ bằng phí giao dịch; một sản phẩm ít người dùng vẫn có thể có hợp đồng quảng cáo giá trị nếu tiếp cận đúng nhóm chuyên biệt. Cần kiểm chứng bằng hành vi mua và cấu trúc chi phí thực tế.

### Sơ đồ từ giá trị đến quyết định có điều kiện

```mermaid
flowchart TD
    A["Xác định vấn đề và nhịp giá trị"] --> B["Tách người dùng, người mua và người trả tiền"]
    B --> C["Chọn ứng viên và ranh giới gói"]
    C --> D["Tính doanh thu và toàn bộ chi phí cùng kỳ"]
    D --> E{"Có giả thuyết kinh tế khả thi?"}
    E -->|Không| C
    E -->|Có| F["Thử nhỏ với điều kiện mua minh bạch"]
    F --> G{"Hành vi mua và chỉ số bảo vệ đạt?"}
    G -->|Chưa đủ bằng chứng| H["Giữ phạm vi nhỏ và tìm nguyên nhân"]
    H --> C
    G -->|Đạt trong phạm vi đã đo| I["Mở rộng có giám sát và kiểm tra lại"]
    I --> D
```

Ranh giới freemium được thiết kế ở bước chọn gói, không phải một nhánh doanh thu cộng thêm. Vòng phản hồi buộc nhóm quay lại giả thuyết khi điều kiện kinh tế hoặc trải nghiệm không đạt, thay vì chỉ tối ưu nút mua.

## 3. Thuê bao: bán giá trị được duy trì theo thời gian

### Cơ chế và sự phù hợp

Khách hàng trả tiền theo kỳ để tiếp tục nhận quyền truy cập, năng lực xử lý, nội dung hoặc dịch vụ. Kỳ thanh toán và nhịp sử dụng không nhất thiết giống nhau: thanh toán hàng năm không có nghĩa người dùng chỉ nhận giá trị mỗi năm một lần.

Thuê bao phù hợp khi sản phẩm giải quyết nhu cầu đủ thường xuyên hoặc duy trì một giá trị có ý nghĩa liên tục. Ví dụ, công cụ quản lý công việc giúp nhóm phối hợp hàng tuần; dịch vụ sao lưu duy trì khả năng khôi phục ngay cả vào những ngày khách hàng không mở ứng dụng. Không thể kết luận một thuê bao vô giá trị chỉ từ tần suất đăng nhập thấp.

Câu hỏi cốt lõi của PM là: **đến kỳ gia hạn, vì sao khách hàng vẫn thấy trả tiền là hợp lý?** Câu trả lời nên gắn với kết quả, không chỉ là số tính năng đã phát hành.

### Đơn vị tính giá và tác động sản phẩm

- **Theo tài khoản sử dụng:** dễ dự báo ngân sách nhưng có thể khiến khách hàng hạn chế mời đồng đội.
- **Theo tổ chức hoặc gói năng lực:** giảm ma sát cộng tác nhưng cần giới hạn rõ để tránh một khách hàng tiêu thụ chi phí vượt xa mức thu.
- **Theo mức sử dụng trong kỳ:** gần với giá trị hoặc chi phí hơn trong một số sản phẩm, nhưng khó dự báo hóa đơn nếu thiếu hạn mức và cảnh báo.

Một gói thuê bao có thể kèm hạn mức sử dụng; không phải thuê bao nào cũng là không giới hạn. Nếu bán theo tài khoản, PM cần đo xem quy tắc tính tiền có đang làm giảm hành vi cộng tác vốn tạo ra giá trị cốt lõi hay không.

### Chỉ số và rủi ro

Theo dõi doanh thu định kỳ hàng tháng được chuẩn hóa (MRR), khách trả tiền đang hoạt động, chuyển đổi sang trả phí, giữ chân theo nhóm thời điểm bắt đầu và tỷ lệ hủy. Tách **mất khách hàng** khỏi **mất doanh thu**: mất một khách hàng tổ chức lớn có thể ảnh hưởng khác hẳn mất một tài khoản nhỏ.

Với một kỳ đo thống nhất:

```text
MRR cuối kỳ = MRR đầu kỳ
            + MRR từ khách mới
            + MRR mở rộng
            - MRR thu hẹp
            - MRR mất do hủy
```

Phải nêu rõ có đưa khách quay lại vào dòng khách mới hay thành dòng riêng. Tiền thu trước của hợp đồng năm không đồng nghĩa toàn bộ số tiền đó là MRR của tháng thu tiền. Cách chuẩn hóa phục vụ quản trị sản phẩm cũng không thay thế chính sách ghi nhận doanh thu kế toán.

Doanh thu có tính lặp lại không có nghĩa chắc chắn lặp lại. Gia hạn có thể thất bại vì giá trị suy giảm, ngân sách thay đổi, thanh toán lỗi hoặc khách hàng không hiểu điều kiện. PM nên ưu tiên thời gian đạt giá trị đầu tiên, chất lượng sử dụng lâu dài, minh bạch gia hạn và khả năng tự quản lý gói, thay vì chỉ tối ưu trang thanh toán.

## 4. Giao dịch: thu tiền khi một đơn vị giá trị được thực hiện

### Cơ chế và sự phù hợp

Sản phẩm thu phí theo đơn hàng, lượt đặt, lần xử lý, khoản chuyển hoặc một sự kiện kinh tế được định nghĩa rõ. Phí có thể là khoản cố định, phần trăm giá trị giao dịch hoặc kết hợp cả hai.

Mô hình này thường dễ giải thích khi nhu cầu có tính thời điểm và khách hàng nhìn thấy giá trị của từng lần hoàn thành. Ví dụ, một nền tảng kết nối giáo viên với người bán tài liệu có thể thu phí khi tài liệu được mua thành công. Người dùng ít mua không phải cam kết một khoản cố định hàng tháng.

Trước khi triển khai, phải xác định chính xác **giao dịch nào được tính phí**: lúc đặt, lúc thanh toán, lúc hoàn thành hay sau thời hạn có thể hủy? Cùng với đó là chính sách đối với giao dịch lỗi, hoàn một phần, hủy và tranh chấp. Định nghĩa lỏng sẽ làm sai cả trải nghiệm lẫn số liệu.

### Doanh thu không phải tổng tiền đi qua nền tảng

```text
GMV = Tổng giá trị giao dịch thuộc phạm vi được đo
Doanh thu phí đơn giản = GMV đủ điều kiện × Tỷ lệ phí
```

GMV là tổng giá trị giao dịch, không tự động là doanh thu nền tảng. Trong mô hình nền tảng thu hoa hồng, phần tiền chuyển cho người bán không phải doanh thu phí của nền tảng. Nếu doanh nghiệp trực tiếp là bên bán, cách xác định doanh thu có thể khác; PM phải thống nhất với bộ phận tài chính thay vì áp một công thức cho mọi trường hợp.

Ví dụ giả định: 2.000 giao dịch đủ điều kiện, mỗi giao dịch 100.000 đồng, tỷ lệ phí 8%. GMV là 200 triệu đồng và doanh thu phí là 16 triệu đồng, chưa trừ chi phí. Nếu nền tảng chịu phí thanh toán 2% trên toàn bộ GMV thì riêng phí này đã là 4 triệu đồng, không phải 2% của 16 triệu đồng.

### Chỉ số và tác động sản phẩm

Cần theo dõi số giao dịch hoàn thành, tỷ lệ hoàn thành từ ý định ban đầu, GMV, tỷ lệ phí thực thu, mua lại và phần đóng góp trên mỗi giao dịch. Các chỉ số bảo vệ gồm tỷ lệ lỗi, hủy, hoàn tiền, gian lận và tranh chấp.

Tăng tỷ lệ phí có thể làm tăng doanh thu ngắn hạn nhưng giảm nguồn cung hoặc khuyến khích các bên giao dịch ngoài nền tảng. Vì vậy, lợi thế phải đến từ giá trị khó thay thế: tìm kiếm phù hợp, tin cậy, thanh toán thuận tiện, bảo vệ các bên hoặc xử lý hậu mãi. Không nên cố giữ giao dịch bằng việc che giấu chi phí hay làm dữ liệu khó di chuyển.

Trong lộ trình, chất lượng tìm kiếm, độ tin cậy của nguồn cung, thanh toán và xử lý sự cố có thể quan trọng hơn phát triển thêm tính năng truy cập trả phí.

## 5. Quảng cáo: có một bên mua quyền tiếp cận sự chú ý

### Cơ chế và sự phù hợp

Người dùng thường không trả trực tiếp cho quyền sử dụng cơ bản. Nhà quảng cáo trả tiền để tiếp cận một nhóm người phù hợp thông qua lượt hiển thị, lượt nhấp hoặc hành động được thống nhất. Mỗi cách tính tiền tạo ra yêu cầu đo lường khác nhau; không nên dùng một công thức lượt hiển thị để suy ra mọi hợp đồng quảng cáo.

Mô hình này có ít nhất ba nhóm lợi ích: người dùng muốn hoàn thành việc của họ, nhà quảng cáo muốn kết quả tiếp thị, còn nền tảng cần doanh thu và sự tin cậy lâu dài. PM phải làm rõ ba nhóm có đang hỗ trợ hay cản trở nhau.

Quảng cáo có thể phù hợp khi sản phẩm tạo ra lượng tiếp cận đủ giá trị, nhóm tiếp cận phù hợp với bên mua và định dạng quảng cáo không phá hỏng nhiệm vụ chính. Lượng truy cập lớn tự nó chưa chứng minh được điều đó. Ngược lại, một nhóm chuyên môn nhỏ có thể hấp dẫn một số nhà tài trợ, nhưng nhu cầu đó phải được kiểm chứng.

### Tính doanh thu đúng mẫu số

Với mô hình trả theo nghìn lượt hiển thị được tính tiền:

```text
Doanh thu quảng cáo = Lượt hiển thị được tính tiền / 1.000 × CPM thực nhận
```

CPM trong công thức phải là mức nền tảng thực nhận trên cùng cơ sở đo, không phải một báo giá trước các khoản khấu trừ nhưng lại đem so với doanh thu ròng. Nếu dùng eCPM, cần nói rõ đây là doanh thu quy đổi trên mỗi nghìn lượt hiển thị nào.

Ví dụ giả định: 100.000 phiên tạo ra tối đa 200.000 cơ hội quảng cáo. Chỉ 60% trở thành lượt hiển thị được tính tiền theo giả định của bài, nên có 120.000 lượt. Với CPM thực nhận 40.000 đồng, doanh thu là 4,8 triệu đồng. Không được lấy thẳng 200.000 cơ hội nhân CPM. Trong thực tế còn phải thống nhất điều kiện hợp lệ, cách khử gian lận và thời điểm số liệu được chốt.

### Đánh đổi và chỉ số bảo vệ

Tăng số vị trí quảng cáo có thể tăng doanh thu mỗi phiên nhưng làm chậm trang, phân tán chú ý hoặc giảm quay lại. Vì vậy, không đánh giá chỉ bằng tổng doanh thu quảng cáo. Theo dõi thêm tỷ lệ hoàn thành nhiệm vụ, giữ chân, tốc độ phản hồi, phản hồi về nội dung quảng cáo và doanh thu trên mỗi người dùng theo thời gian.

Cần phân biệt rõ nội dung được tài trợ với nội dung sản phẩm hoặc đề xuất độc lập. Không mặc định rằng có thể thu thập hay chia sẻ mọi dữ liệu người dùng để tăng giá quảng cáo. Thiết kế phải tôn trọng sự lựa chọn về dữ liệu, yêu cầu phù hợp với đối tượng và các giới hạn có liên quan; khi triển khai thực tế cần phối hợp với chuyên môn pháp lý và quyền riêng tư.

Đối với công cụ xử lý tài liệu riêng tư hoặc nhiệm vụ cần tập trung cao, sự xung đột với quảng cáo là một giả thuyết rủi ro cần kiểm chứng sớm, không phải điều có thể giải quyết chỉ bằng cách làm quảng cáo nhỏ hơn.

## 6. Cấp phép: bán quyền sử dụng trong một phạm vi xác định

### Cơ chế và các biến thể

Giấy phép thương mại xác định quyền sử dụng một phần mềm, nội dung, công nghệ hoặc tài sản trí tuệ theo phạm vi thỏa thuận. Khách hàng không nhất thiết mua quyền sở hữu tài sản đó. Phạm vi có thể gắn với người dùng, tổ chức, thiết bị, môi trường triển khai, thời gian hoặc mục đích sử dụng.

Một số cách tổ chức thường được cân nhắc:

- **Quyền sử dụng lâu dài cho một phiên bản/phạm vi:** thanh toán ban đầu; cập nhật, bảo trì và hỗ trợ có thể được bán riêng. Quyền sử dụng lâu dài không mặc nhiên bao gồm mọi phiên bản tương lai hay vận hành vô thời hạn do nhà cung cấp chi trả.
- **Giấy phép có thời hạn:** quyền sử dụng kết thúc hoặc cần gia hạn theo điều kiện; mô hình này có thể mang tính thuê bao.
- **Giấy phép theo tổ chức hoặc triển khai:** phù hợp khi bên mua cần quản trị tập trung, tích hợp và phạm vi sử dụng xác định.
- **Giấy phép để tích hợp hoặc phân phối lại:** cần làm rõ quyền mà bên mua được đưa vào sản phẩm của họ; không giống quyền sử dụng nội bộ thông thường.

Đây là các khái niệm để phân tích sản phẩm, không phải mẫu điều khoản pháp lý. Nội dung hợp đồng cụ thể cần được rà soát bởi người có chuyên môn.

### Giá trị và chi phí ngoài tính năng

Khách hàng tổ chức có thể trả tiền cho khả năng quản trị, tích hợp, triển khai tại môi trường của họ, khả năng kiểm soát truy cập hoặc hỗ trợ có cam kết. Người dùng cuối yêu thích sản phẩm chưa đủ để chứng minh người giữ ngân sách sẽ mua. PM cần hiểu quy trình phê duyệt, tiêu chí nghiệm thu và người chịu trách nhiệm vận hành.

Hợp đồng có giá trị lớn không đồng nghĩa có lợi nhuận tốt. Các khoản dễ bị bỏ sót gồm hỗ trợ bán hàng, dùng thử có hướng dẫn, cấu hình, di chuyển dữ liệu, đào tạo, tùy biến và duy trì nhiều phiên bản. Nếu mỗi hợp đồng kéo sản phẩm theo một hướng riêng, doanh nghiệp có thể đang vận hành một dịch vụ dự án hơn là một sản phẩm có khả năng nhân rộng.

Theo dõi thời gian bán hàng, tỷ lệ thắng ở từng bước, giá trị hợp đồng, thời gian triển khai, mức độ sử dụng sau nghiệm thu, chi phí phục vụ và gia hạn khi có. Với giấy phép lâu dài, không dùng tỷ lệ gia hạn giấy phép như chỉ số mặc định; có thể cần đo duy trì hợp đồng bảo trì, mua thêm quyền hoặc nâng cấp phiên bản.

PM nên quy định ranh giới: yêu cầu nào được đưa vào sản phẩm chung, yêu cầu nào là dịch vụ riêng, ai thanh toán và ai duy trì lâu dài. Ranh giới này ảnh hưởng trực tiếp đến ưu tiên và năng lực thực hiện lộ trình.

## 7. Freemium: dùng tầng miễn phí để hình thành giá trị và tạo đường nâng cấp

### Không phải dùng thử có thời hạn

Freemium cho phép một nhóm người dùng tiếp tục dùng miễn phí với phạm vi có ý nghĩa; dùng thử có thời hạn cho phép trải nghiệm rồi yêu cầu quyết định khi hết hạn. Hai cách có thể cùng xuất hiện nhưng giải quyết các trở ngại khác nhau.

Một gói miễn phí tốt cần trả lời được hai câu hỏi:

1. Người không nâng cấp vẫn nhận được kết quả hữu ích nào?
2. Khi nhu cầu phát triển, vì sao nâng cấp là một bước hợp lý chứ không phải bị ép trả tiền để lấy lại công việc của mình?

Ranh giới có thể nằm ở năng lực sử dụng, khả năng cộng tác, mức tự động hóa, quản trị hoặc yêu cầu dịch vụ. Giới hạn phải đủ rõ để người dùng dự đoán được trước khi đầu tư nhiều dữ liệu và công sức.

### Giá trị của nhóm miễn phí và bài toán chi phí

Nhóm miễn phí có thể tạo ra giới thiệu, cộng tác, nguồn cung hoặc sự quen thuộc với sản phẩm. Nhưng không phải người dùng miễn phí nào cũng tạo ra lợi ích kinh tế gián tiếp. Nếu không xác định được cơ chế đóng góp và chi phí phục vụ, tăng trưởng miễn phí có thể chỉ là tăng nghĩa vụ vận hành.

Một mô hình đóng góp đơn giản:

```text
Đóng góp của tập người dùng trong kỳ
  = Doanh thu của nhóm trả phí
  - Chi phí biến đổi phục vụ nhóm trả phí
  - Chi phí biến đổi phục vụ nhóm miễn phí
  - Chi phí biến đổi khác thuộc phạm vi phân tích
```

Phải tính cả chi phí lưu trữ, xử lý, gửi thông báo, hỗ trợ và các tính năng có chi phí theo lượt. Chỉ lấy doanh thu chia cho số khách trả tiền sẽ không cho thấy toàn bộ gánh nặng của tầng miễn phí.

Đừng xem một tỷ lệ chuyển đổi đơn lẻ là kết luận. Cần biết mẫu số là toàn bộ đăng ký, người đã kích hoạt hay người dùng hoạt động; đo sau bao lâu; những nhóm người dùng nào thực sự có nhu cầu trả phí. Tăng tỷ lệ chuyển đổi bằng cách thu hẹp cực mạnh gói miễn phí có thể làm giảm số người trải nghiệm được giá trị và giảm tổng số khách trả tiền về sau.

### Các chỉ số nên đi cùng nhau

- Kích hoạt: bao nhiêu người mới đạt kết quả đầu tiên có ý nghĩa?
- Giữ chân miễn phí: sản phẩm có tạo giá trị trước khi yêu cầu nâng cấp không?
- Gặp giới hạn: ai chạm giới hạn, sau khi đã nhận giá trị gì?
- Chuyển đổi theo nhóm thời điểm bắt đầu: bao nhiêu người nâng cấp sau một khoảng quan sát thống nhất?
- Giữ chân và mở rộng trả phí: nâng cấp có giải quyết nhu cầu thực không?
- Chi phí phục vụ và đóng góp của toàn bộ tập người dùng: mô hình có tự nuôi được không?

Nút nâng cấp không thể bù cho việc người dùng chưa đạt giá trị cốt lõi. Ngược lại, tính năng miễn phí quá rộng cũng không tự tạo ra lý do trả phí. PM phải kiểm chứng cả hai phía của ranh giới.

## 8. So sánh kinh tế trên cùng một cơ sở

### Thống nhất phạm vi trước khi tính

Muốn so sánh hai phương án, phải thống nhất khoảng thời gian, nhóm khách hàng, điều kiện hoàn tiền, thuế, chi phí và định nghĩa doanh thu. Không so doanh thu tháng của một sản phẩm tự phục vụ với tiền thu của một hợp đồng ba năm mà không điều chỉnh.

Cũng cần tách ba thứ:

- **Doanh thu:** giá trị bán hàng thuộc kỳ và phạm vi được xác định.
- **Dòng tiền:** tiền thực thu, thực chi vào thời điểm nào.
- **Đóng góp sau chi phí biến đổi:** phần còn lại theo định nghĩa chi phí đã thống nhất, chưa tự động là lợi nhuận cuối cùng.

Một hợp đồng trả trước giúp dòng tiền nhưng có thể tạo nghĩa vụ phục vụ kéo dài. Một giao dịch có doanh thu dương vẫn có thể đóng góp âm sau khuyến mại và xử lý sự cố. Không dùng một chỉ số thay cho hai chỉ số còn lại.

### Ví dụ: bộ công cụ dành cho giáo viên

Giả sử sản phẩm **Lớp Gọn** đang phục vụ 1.000 giáo viên hoạt động trong một tháng. Nhóm cân nhắc hai phương án thay thế nhau cho cùng nhóm và cùng kỳ. Toàn bộ số liệu là giả định, không có thuế hay hoàn tiền trong bài tính; chưa tính chi phí cố định, phát triển sản phẩm và thu hút khách hàng.

**Phương án A: freemium kết hợp thuê bao.** 10% giáo viên trả 100.000 đồng/tháng. Những người còn lại dùng gói miễn phí.

**Phương án B: miễn phí công cụ cơ bản, thu hoa hồng giao dịch tài liệu.** 30% giáo viên mua, mỗi người mua hai lần/tháng; mỗi lần 20.000 đồng. Nền tảng giữ 20% GMV. Phí thanh toán do nền tảng chịu là 3% toàn bộ GMV.

Chi phí hạ tầng biến đổi cho toàn bộ 1.000 người là 3 triệu đồng/tháng ở cả hai phương án. A có thêm 1 triệu đồng chi phí hỗ trợ biến đổi; B có thêm 400.000 đồng chi phí hỗ trợ và xử lý giao dịch biến đổi. Phí thanh toán của A là 3% doanh thu thuê bao.

| Khoản tính trong tháng | A: thuê bao có tầng miễn phí | B: phí giao dịch |
|---|---:|---:|
| Số người trả tiền/mua hàng | 1.000 × 10% = 100 | 1.000 × 30% = 300 |
| Số giao dịch mua tài liệu | Không áp dụng | 300 × 2 = 600 |
| GMV tài liệu | Không áp dụng | 600 × 20.000 = 12.000.000 đồng |
| Doanh thu nền tảng | 100 × 100.000 = 10.000.000 đồng | 12.000.000 × 20% = 2.400.000 đồng |
| Phí thanh toán | 300.000 đồng | 360.000 đồng |
| Hạ tầng biến đổi | 3.000.000 đồng | 3.000.000 đồng |
| Hỗ trợ và xử lý biến đổi | 1.000.000 đồng | 400.000 đồng |
| Đóng góp sau các chi phí đã nêu | 5.700.000 đồng | -1.360.000 đồng |

A có đóng góp cao hơn **trong các giả định đã cho**. Chưa thể kết luận phải chọn A: mức chuyển đổi 10% có thể chưa được kiểm chứng, thuê bao có thể làm giảm kích hoạt hoặc khách có thể hủy nhanh. B có thể cần mật độ giao dịch cao hơn, cấu trúc chi phí khác hoặc một đề xuất giá trị khác. Không cộng doanh thu A và B nếu chúng là hai phương án thay thế nhau trong đề bài.

Có thể dùng phép tính hòa vốn để xác định giả thuyết khó nhất. Ở B, đóng góp trên một giao dịch trước hạ tầng và hỗ trợ là:

```text
20.000 × 20% - 20.000 × 3% = 3.400 đồng/giao dịch
Số giao dịch hòa vốn ≈ (3.000.000 + 400.000) / 3.400
                       = 1.000 giao dịch/tháng
```

Kết quả chỉ đúng nếu chi phí và giá trị giao dịch giữ nguyên trong khoảng xét. Với 300 người mua, cần trung bình khoảng 3,33 giao dịch mỗi người mỗi tháng thay vì hai. Đây là điều kiện cần kiểm chứng về hành vi, không phải mục tiêu được phép ép người dùng thực hiện. Ở mức hòa vốn đóng góp này, sản phẩm vẫn chưa trang trải chi phí cố định và thu hút khách hàng.

### Kiểm tra độ nhạy thay vì tin một con số

Lập các kịch bản thấp, cơ sở và cao cho những biến chưa chắc chắn nhất: chuyển đổi, hủy, tần suất mua, tỷ lệ phí, giá quảng cáo, số hợp đồng và chi phí phục vụ. Hỏi biến nào chỉ cần giảm nhẹ là phương án không còn đứng vững.

Không áp máy móc công thức giá trị vòng đời bằng doanh thu trung bình chia tỷ lệ hủy khi chưa có nhóm khách ổn định, biên đóng góp rõ và đủ dữ liệu giữ chân. Với sản phẩm mới, đóng góp quan sát được theo từng nhóm khách và thời gian hoàn vốn thực tế thường giúp đặt câu hỏi tốt hơn một ước lượng vòng đời quá tự tin.

## 9. Chọn mô hình theo vấn đề và hành vi, không theo sở thích nội bộ

Một chuỗi quyết định thực dụng gồm sáu bước.

### Bước 1: mô tả công việc người dùng cần hoàn thành

Nêu ai đang gặp vấn đề, khi nào xảy ra, hậu quả của việc không giải quyết và cách thay thế hiện tại. Xác định giá trị là lặp lại, theo sự kiện, theo quyền sử dụng hay theo khả năng tiếp cận một nhóm người.

Không bắt đầu bằng câu “chúng ta cần MRR”, vì đó là mong muốn của doanh nghiệp chứ chưa phải lý do mua của khách hàng.

### Bước 2: phân biệt người dùng, người mua và người trả tiền

Trong B2C, ba vai trò có thể là một người. Trong B2B, nhân viên sử dụng, quản lý phê duyệt và bộ phận mua sắm thanh toán có thể là ba nhóm khác nhau. Với quảng cáo, bên trả tiền còn khác với nhóm nhận phần lớn trải nghiệm sản phẩm.

Phải tìm hiểu động cơ và giới hạn của từng vai trò. Một luồng mua bằng thẻ cá nhân có thể thất bại dù người dùng rất thích, nếu ngân sách chỉ được chi qua hợp đồng tổ chức.

### Bước 3: xác định đơn vị giá trị và đơn vị chi phí

Khách hàng nhận thêm giá trị khi tăng người dùng, số tác vụ, doanh số hay phạm vi triển khai? Chi phí của nhà cung cấp tăng theo đại lượng nào? Đơn vị tính giá không nhất thiết phải trùng hoàn toàn với chi phí, nhưng không nên khiến sử dụng càng hữu ích thì khách càng muốn né sản phẩm hoặc nhà cung cấp càng lỗ.

### Bước 4: loại các phương án có mâu thuẫn lớn

Ví dụ: quảng cáo xen ngang có thể mâu thuẫn với nhiệm vụ tập trung; thuê bao bắt buộc có thể không hợp với nhu cầu chỉ phát sinh hiếm; cấp phép tổ chức có thể đòi năng lực triển khai chưa có. Đây là lý do ưu tiên kiểm chứng hoặc trì hoãn, không phải những cấm đoán tuyệt đối.

### Bước 5: so sánh hai hoặc ba ứng viên mạnh nhất

Dùng các tiêu chí: mức độ khớp với giá trị, khả năng trả tiền, đóng góp, khả năng phân phối, độ tin cậy, năng lực vận hành và rủi ro trải nghiệm. Ghi bằng chứng bên cạnh mỗi đánh giá. Nếu dùng điểm số, coi đó là cách làm rõ lập luận, không phải một phép tính tạo ra sự chắc chắn từ những giả định yếu.

### Bước 6: quyết định điều gì sẽ khiến nhóm đổi ý

Mỗi quyết định cần đi kèm một giả thuyết có thể bị bác bỏ, chỉ số kiểm chứng và ngưỡng hành động được thống nhất trước. Ví dụ: “Nếu nhóm giáo viên đã đạt giá trị đầu tiên vẫn không duy trì thuê bao sau kỳ sử dụng tiếp theo, phải xem lại giá trị lặp lại, không chỉ thay thiết kế nút mua”.

## 10. Kiểm chứng mô hình trước khi mở rộng

| Mô hình | Bất định quan trọng | Cách kiểm chứng nhỏ | Bằng chứng cần xem |
|---|---|---|---|
| Thuê bao | Giá trị có đủ lặp lại để tiếp tục trả? | Gói trả phí phạm vi hẹp, điều kiện rõ, quan sát qua chu kỳ sử dụng và gia hạn | Sử dụng có giá trị, trả tiền thực, giữ chân và lý do hủy |
| Giao dịch | Các bên có hoàn thành và lặp lại trên nền tảng? | Thử nghiệm một nhóm giao dịch có hỗ trợ vận hành | Hoàn thành, lặp lại, tỷ lệ phí chấp nhận được, chi phí xử lý |
| Quảng cáo | Có bên mua và trải nghiệm chịu được mức quảng cáo nào? | Thử định dạng được ghi nhãn rõ với đối tác phù hợp | Doanh thu thực nhận, kết quả quảng cáo, tác động đến nhiệm vụ và giữ chân |
| Cấp phép | Bên giữ ngân sách có mua và triển khai được không? | Thử nghiệm trả phí hoặc hợp đồng nhỏ có phạm vi nghiệm thu | Cam kết mua, thời gian phê duyệt, chi phí triển khai, sử dụng sau bàn giao |
| Freemium | Miễn phí tạo giá trị gì, nâng cấp xảy ra vì nhu cầu nào? | Thử ranh giới gói trên một nhóm phù hợp, có đường lui | Kích hoạt, gặp giới hạn sau giá trị, nâng cấp, chi phí toàn tập người dùng |

Phỏng vấn và khảo sát giúp hiểu lý do nhưng ý định “sẽ trả tiền” không tương đương thanh toán thực. Một trang giới thiệu hoặc đăng ký chờ có thể kiểm tra sự quan tâm, không đủ chứng minh tỷ lệ chuyển đổi và giữ chân dài hạn.

Thử nghiệm phải phản ánh đúng điều kiện mà người dùng sẽ nhận. Không giả vờ đã bán một dịch vụ chưa có, âm thầm đổi giá sau khi người dùng cam kết hoặc làm nút hủy khó tìm. Nếu dùng đặt trước hay thu tiền cho thử nghiệm, cần trình bày rõ phạm vi, thời điểm cung cấp và cách xử lý khi không cung cấp được.

Những mô hình có tương tác giữa người dùng cần thận trọng với cách chia nhóm. Ví dụ, thay đổi phí cho người bán có thể tác động trải nghiệm của người mua ngoài nhóm thử nghiệm. Một kết quả A/B ngắn hạn cũng không tự cho biết tác động đến gia hạn hàng năm hoặc chất lượng nguồn cung lâu dài.

## 11. Từ mô hình đến lộ trình và ra mắt

Chọn mô hình xong chưa có nghĩa sản phẩm đã sẵn sàng kiếm tiền. Nhóm cần năng lực hoàn thành toàn bộ lời hứa thương mại.

| Mô hình ưu tiên | Năng lực thường cần trước khi mở rộng | Chỉ số bảo vệ khi ra mắt |
|---|---|---|
| Thuê bao | Quyền truy cập đúng gói, hóa đơn, gia hạn, đổi gói, hủy, xử lý thanh toán thất bại | Khiếu nại thu tiền, lỗi quyền truy cập, giữ chân |
| Giao dịch | Trạng thái đơn nhất quán, thu phí đúng, đối soát, hoàn tiền, hỗ trợ tranh chấp | Giao dịch lỗi, tổn thất, thời gian xử lý |
| Quảng cáo | Ghi nhãn, kiểm soát vị trí và nội dung, đo lượt hợp lệ, lựa chọn dữ liệu | Hoàn thành nhiệm vụ, tốc độ, phản ánh về quảng cáo |
| Cấp phép | Phạm vi quyền rõ, quản trị, triển khai, nghiệm thu, tài liệu và hỗ trợ | Thời gian đạt giá trị, yêu cầu tùy biến, chi phí phục vụ |
| Freemium | Hạn mức dễ hiểu, thông báo trước khi chạm giới hạn, nâng cấp và hạ gói an toàn | Kích hoạt, mất dữ liệu, rời bỏ khi gặp giới hạn, chi phí nhóm miễn phí |

Trong ưu tiên tính năng, nên mô tả cơ chế tác động: tính năng giúp tăng giá trị lặp lại, giảm lỗi giao dịch, tăng khả năng triển khai hay giảm chi phí phục vụ? Đừng gắn mọi hạng mục với “tăng doanh thu” mà không chỉ ra đường đi từ hành vi đến kết quả.

Khi thay đổi mô hình cho người dùng hiện tại, cần kế hoạch thông báo, chuyển gói, quyền đã mua, dữ liệu và hỗ trợ. Không mặc định xóa quyền cũ hoặc khóa dữ liệu là cách chuyển đổi chấp nhận được. Một thí nghiệm giá có thể hoàn tác trên hệ thống nhưng vẫn để lại tổn hại niềm tin khó đảo ngược.

## 12. Mô hình kết hợp: có thể hợp lý, nhưng phải chứng minh phần cộng thêm

Các tổ hợp có thể phù hợp gồm freemium với thuê bao, thuê bao với phí vượt hạn mức, giao dịch với gói công cụ cho người bán, hoặc cấp phép tổ chức với dịch vụ triển khai riêng. Mỗi thành phần cần có vai trò rõ.

Trước khi thêm một cách thu tiền, hãy hỏi:

1. Nó giải quyết một nhu cầu hoặc phân khúc khác, hay chỉ thu thêm cho cùng một giá trị?
2. Người dùng có hiểu khi nào phải trả hai loại phí không?
3. Doanh thu tăng thêm còn bao nhiêu sau chi phí vận hành và hỗ trợ?
4. Nó có làm khách đang trả nhiều chuyển sang gói rẻ hơn hoặc làm nguồn cung rời đi không?
5. Nó có tạo xung đột trong định vị và ưu tiên sản phẩm không?

Ví dụ, bán gói “không quảng cáo” không miễn trách nhiệm kiểm soát quảng cáo ở tầng miễn phí. Thêm thuê bao cho người bán trên một sàn giao dịch cũng không bảo đảm doanh thu cộng thêm nếu họ giảm hoạt động hoặc đòi giảm hoa hồng tương ứng.

Đo theo phân khúc và toàn hệ thống. Một nguồn thu mới tăng nhanh trong khi doanh thu hoặc đóng góp tổng giảm có thể là chuyển dịch nội bộ, không phải tăng trưởng thực.

## 13. Sản phẩm mẫu: hồ sơ quyết định mô hình cho Lớp Gọn

### Đầu vào và sản phẩm bàn giao

Dùng đúng tình huống giả định ở mục 8: 1.000 giáo viên hoạt động/tháng; A thu 100.000 đồng/tháng từ 10% người dùng, B thu 20% trên 600 giao dịch trị giá 20.000 đồng/giao dịch. Sau các chi phí đã nêu, A đóng góp 5.700.000 đồng, B đóng góp -1.360.000 đồng. Đây là hai phương án thay thế, không phải hai doanh thu được cộng vào cùng dự báo.

Nhu cầu cần kiểm chứng thêm: giáo viên tạo kế hoạch dạy học hằng tuần và tái sử dụng kế hoạch cũ. Sản phẩm bàn giao của PM là **hồ sơ quyết định thử nghiệm A**, đủ cho thiết kế, vận hành và phân tích cùng thực hiện, chưa phải quyết định triển khai đại trà.

| Thành phần hồ sơ | Quy tắc được chốt cho phép thử |
|---|---|
| Bên dùng và trả tiền | Giáo viên cá nhân dùng và tự trả; mua sắm trường học nằm ngoài phép thử này |
| Lời hứa giá trị | Tạo được kế hoạch tuần và tái sử dụng nội dung, không chỉ lưu một tài liệu rỗng |
| Ranh giới freemium | Miễn phí duy trì tối đa 3 kế hoạch đang hoạt động và sao chép nội dung thủ công; gói trả phí cho tối đa 30 kế hoạch và tái sử dụng theo mẫu; vẫn cho xuất dữ liệu của chính mình ở cả hai gói |
| Cách thu tiền | 100.000 đồng/tháng, hiển thị chu kỳ, quyền lợi, điều kiện gia hạn và cách hủy trước khi xác nhận; không thu phí giao dịch tài liệu trong phép thử A |
| Phạm vi phép thử | 200 giáo viên nhận phương án A và 200 giáo viên đối chứng tiếp tục gói miễn phí hiện tại, phân bổ trước khi nhìn kết quả; theo dõi hai chu kỳ trả phí và ít nhất một cơ hội gia hạn |
| Giá trị đầu tiên | Trong 7 ngày từ khi bắt đầu quan sát, giáo viên tạo một kế hoạch tuần có nội dung và tái sử dụng nội dung đó trong một kế hoạch khác; đo trên toàn bộ người được phân vào từng nhóm |
| Bằng chứng mua | Báo cáo riêng số được phân nhóm, số đạt giá trị, số xem đề nghị, số thanh toán thành công; không dùng số nhấp nút mua thay thanh toán |
| Điều kiện tiếp tục | Ít nhất 20 người thanh toán kỳ đầu trong nhóm A và ít nhất 80% số người trả kỳ đầu đã đến hạn quan sát gia hạn thanh toán kỳ tiếp theo; ghi số người ở mẫu số và ngày chốt |
| Chỉ số bảo vệ | Tỷ lệ đạt giá trị đầu tiên của A không thấp hơn đối chứng quá 5 điểm phần trăm; không có sự cố mất dữ liệu hoặc thu trùng chưa được xử lý |
| Điều kiện dừng mở rộng | Không đạt điều kiện tiếp tục hoặc vi phạm chỉ số bảo vệ thì giữ quy mô nhỏ, sửa nguyên nhân; nếu dữ liệu lỗi hoặc chưa đủ người đến hạn gia hạn, ghi “chưa đủ bằng chứng” |
| Chủ sở hữu và bàn giao | PM chịu trách nhiệm quyết định; phân tích kiểm tra mẫu số và cửa sổ quan sát; kỹ thuật xác nhận trạng thái quyền; hỗ trợ xác nhận hủy, xuất dữ liệu và hoàn tiền theo chính sách đã thông báo |

Các con số 200, 20, 80% và 5 điểm phần trăm là **ngưỡng quyết định giả định của tình huống**, không phải chuẩn thị trường hay bằng chứng đủ sức mạnh thống kê. Nhóm phải kiểm tra tính khả thi, cỡ mẫu và sai lệch phân nhóm trước khi thực hiện thật. Không lấy tỷ lệ chuyển đổi của nhóm đã kích hoạt để thay cho giả định 10% trên toàn bộ người hoạt động ở mục 8.

### Bảng nghiệm thu Given–When–Then

| Given: điều kiện đầu | When: sự kiện | Then: kết quả chấp nhận được |
|---|---|---|
| Giáo viên miễn phí đang có 2 kế hoạch | Tạo kế hoạch thứ 3 | Tạo thành công, hiển thị hạn mức còn lại và không tự mở giao dịch thanh toán |
| Giáo viên miễn phí có đủ 3 kế hoạch | Muốn tạo kế hoạch thứ 4 | Giải thích giới hạn, cho chọn lưu trữ kế hoạch cũ để giải phóng chỗ hoặc xem gói; không xóa nội dung cũ và không thu tiền chỉ vì mở đề nghị |
| Giáo viên đã xác nhận điều kiện gói và thanh toán thành công | Hệ thống nhận cùng thông báo thanh toán hai lần | Cấp quyền cho một kỳ đã mua, ghi nhận một khoản thu; đối soát bằng mã thanh toán duy nhất |
| Giáo viên thử nâng cấp nhưng thanh toán thất bại | Quay lại màn hình kế hoạch | Giữ quyền miễn phí và dữ liệu hiện có, báo thất bại rõ, cho thử lại; không cộng vào số người chuyển đổi trả phí |
| Giáo viên đang trong kỳ trả phí đã chọn hủy gia hạn | Đến cuối kỳ đã thanh toán | Dừng gia hạn; nếu có hơn 3 kế hoạch, giữ đọc và xuất dữ liệu, cho lựa chọn 3 kế hoạch hoạt động; không xóa phần vượt hạn mức |
| Nhóm A đã qua hai chu kỳ nhưng dữ liệu gia hạn thiếu | PM xem báo cáo cuối phép thử | Không công bố đạt 80%; phân tích sửa dữ liệu và chốt lại khi cửa sổ quan sát đầy đủ |

### Vì sao chọn thiết kế này?

1. **Thử A trước, không tuyên bố A thắng vĩnh viễn.** A có đóng góp tốt hơn trong bảng hiện tại, nhưng chuyển đổi và gia hạn là giả định yếu. Phép thử quan sát cả thanh toán lẫn kỳ tiếp theo để kiểm tra giá trị lặp lại.
2. **Đặt giới hạn vào năng lực đang hoạt động, không giữ dữ liệu làm con tin.** Ba kế hoạch cho phép hoàn thành một công việc nhỏ; quyền đọc và xuất khi hạ gói bảo vệ công sức đã đầu tư. Cần đo lại xem hạn mức ba có thực sự đủ để đạt giá trị đầu tiên.
3. **Giữ mẫu số nhất quán và có đối chứng trải nghiệm.** Tăng tỷ lệ mua chỉ trong số người đã thấy đề nghị có thể che giấu việc ít người đạt giá trị hơn. Chỉ số bảo vệ trên toàn nhóm phơi bày đánh đổi này.
4. **Tách phép thử hành vi khỏi mô hình kinh tế toàn bộ sản phẩm.** Hai trăm người thử không tự có cùng chi phí đơn vị với 1.000 người. Chỉ cân nhắc mở rộng sau khi cập nhật bảng đóng góp với chi phí phục vụ cả miễn phí, trả phí và hỗ trợ quan sát được.

Nhánh biên quan trọng là **thanh toán thất bại và hạ gói khi vượt hạn mức** trong bảng nghiệm thu. Nhóm không được coi lỗi thanh toán là hủy chủ động hoặc dùng việc khóa tệp để cưỡng ép gia hạn. Nếu một trường muốn mua cho cả tổ chức, chuyển sang nghiên cứu bên giữ ngân sách và phạm vi cấp phép riêng, không tự nhân giá cá nhân rồi áp cho hợp đồng trường học.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Cộng “doanh thu freemium” và “doanh thu thuê bao” của cùng một lần nâng cấp | Nhầm cấu trúc gói với cơ chế thu tiền, làm dự báo phình gấp đôi | Gắn mỗi khoản thu với một sự kiện thanh toán duy nhất; Sai: 100.000 + 100.000, đúng: 100.000 đồng thuê bao từ người nâng cấp |
| Báo toàn bộ GMV là doanh thu hoa hồng | Bỏ qua tiền phải trả người bán, làm sai quy mô kinh doanh và biên đóng góp | Lập cột riêng GMV, hoa hồng, tiền chuyển người bán và chi phí; GMV 200 triệu × phí 8% chỉ tạo 16 triệu doanh thu phí trong ví dụ |
| Chỉ trừ chi phí của khách trả tiền khi đánh giá freemium | Quên chi phí nhóm miễn phí, tưởng tăng đăng ký luôn có lợi | Tính hạ tầng và hỗ trợ của toàn tập; ghi rõ mỗi khoản tăng theo người hoạt động, lượt dùng hay giao dịch |
| Gọi tiền thu hợp đồng năm là MRR của tháng thu | Trộn dòng tiền, doanh thu và chuẩn hóa định kỳ, khiến biểu đồ tháng sau tụt giả | Báo tiền thu riêng; hợp đồng thuê bao đều 12 triệu đồng/12 tháng tương ứng MRR 1 triệu đồng nếu không có thành phần khác |
| Chọn thêm quảng cáo chỉ vì tăng số vị trí hiển thị | Nhầm cơ hội quảng cáo với lượt được tính tiền và bỏ qua thiệt hại trải nghiệm | Tính từ lượt hợp lệ được tính tiền và CPM thực nhận; đặt ngưỡng hoàn thành nhiệm vụ trước khi thử tăng vị trí |
| Bán quyền tổ chức không giới hạn rồi mới hỏi chi phí triển khai | Phạm vi mở tạo nghĩa vụ hỗ trợ và tùy biến vượt nguồn lực | Ghi người dùng, thời hạn, môi trường, hỗ trợ, phần loại trừ và quy trình đổi phạm vi ngay trong hồ sơ; nhu cầu ngoài phạm vi phải được định giá và đồng ý riêng |

## Bài thực hành

### Bài 1. So sánh hai mô hình cho câu lạc bộ đọc sách

Một ứng dụng hỗ trợ câu lạc bộ đọc sách có các dữ kiện giả định sau:

- Có 2.000 thành viên hoạt động trong tháng; nhu cầu chính là cùng tổ chức và theo dõi buổi thảo luận.
- Chi phí hạ tầng biến đổi là 2.000 đồng cho mỗi thành viên hoạt động mỗi tháng ở cả hai phương án.
- Phương án A: freemium với gói thuê bao 80.000 đồng/tháng; giả định 5% thành viên trả tiền. Phí thanh toán là 3% doanh thu; hỗ trợ biến đổi thêm 1 triệu đồng/tháng.
- Phương án B: thu 10% trên vé sự kiện; giả định 400 vé/tháng, giá vé 100.000 đồng. Nền tảng chịu phí thanh toán 2% GMV; hỗ trợ giao dịch thêm 500.000 đồng/tháng.
- Không có thuế, hoàn tiền, doanh thu khác hay chi phí biến đổi khác trong bài tính. Chưa xét chi phí cố định và thu hút người dùng. Hai phương án là thay thế nhau, không cộng dồn.

Yêu cầu:

1. Tính doanh thu, phí thanh toán và đóng góp của từng phương án trong tháng.
2. Chỉ ra vì sao A được gọi vừa là freemium vừa là thuê bao, còn B không được ghi nhận toàn bộ tiền vé thành doanh thu phí.
3. Nêu hai giả thuyết hành vi cần kiểm chứng trước khi chọn phương án.
4. Nếu một liên hiệp thư viện muốn mua quyền sử dụng cho toàn tổ chức, cần tìm hiểu điều gì trước khi thêm gói cấp phép?
5. Đề xuất một chỉ số kinh doanh và một chỉ số bảo vệ trải nghiệm cho phương án bạn muốn thử trước.

### Bài 2. Hoàn tiền và mẫu số phí giao dịch

**Đầu vào độc lập:** Trong tháng, nền tảng thu hộ 100 giao dịch đã thanh toán, mỗi giao dịch 200.000 đồng. Có 10 giao dịch hoàn toàn bộ và 5 giao dịch khác hoàn một nửa; hai nhóm không trùng nhau. Nền tảng chỉ giữ hoa hồng 10% trên giá trị còn lại sau hoàn. Phí thanh toán 3% tính trên tổng tiền thu ban đầu và không được nhà xử lý trả lại. Hỗ trợ biến đổi là 500.000 đồng; không xét thuế, chi phí hay doanh thu nào khác.

**Đầu ra:** Lập bảng tổng tiền ban đầu, tổng hoàn, GMV sau hoàn, doanh thu hoa hồng, phí thanh toán và đóng góp. Nêu cách đối chiếu để thông báo hoàn tiền lặp lại không bị trừ hai lần.

### Bài 3. Quảng cáo tăng doanh thu nhưng vi phạm chỉ số bảo vệ

**Đầu vào độc lập:** So sánh hai bố cục thay thế nhau, cùng 80.000 phiên/tháng. A có 2 cơ hội quảng cáo/phiên, 50% được tính tiền; B có 3 cơ hội/phiên, 45% được tính tiền. CPM thực nhận đều 30.000 đồng. Hạ tầng và kiểm duyệt của A lần lượt là 1.200.000 và 300.000 đồng/tháng; của B là 1.400.000 và 500.000 đồng/tháng. Tỷ lệ hoàn thành nhiệm vụ tương ứng 82% và 73%; ngưỡng bảo vệ đã thống nhất trước là ít nhất 78%. Không có nguồn thu hay chi phí khác trong bài.

**Đầu ra:** Tính doanh thu và đóng góp từng bố cục; viết quyết định ra mắt tối đa 100 từ, kèm một phép thử tiếp theo. Không cộng hai bố cục thành dự báo chung.

### Bài 4. Thiết kế quyết định cấp phép tổ chức có giới hạn

**Đầu vào độc lập:** Một hệ thống trường muốn quyền sử dụng công cụ cho 300 giáo viên trong 12 tháng, có quản trị tập trung và xuất dữ liệu khi kết thúc. Hiệu trưởng bảo trợ, bộ phận tài chính duyệt ngân sách tối đa 36 triệu đồng cho năm đầu. Nhà cung cấp dự kiến hạ tầng 3.000 đồng/giáo viên/tháng, triển khai một lần 12 triệu đồng và hỗ trợ trong năm 8 triệu đồng. Chưa có thuế, phí thanh toán, chi phí cố định và chi phí bán hàng trong bài tính. Nếu tăng số giáo viên, hạ tầng tăng tuyến tính; triển khai và hỗ trợ giữ nguyên trong khoảng 300–450 giáo viên. Chưa có chứng cứ họ chấp nhận mức giá trần.

**Đầu ra:** Soạn hồ sơ quyết định khoảng 300–400 từ: cơ chế cấp quyền và kỳ thanh toán, người phê duyệt, phép tính đóng góp tại giá 36 triệu đồng, điều kiện xác nhận mua, một chỉ số sử dụng, phạm vi loại trừ và một tiêu chí Given–When–Then. Xử lý thêm yêu cầu tăng lên 450 giáo viên nhưng giữ nguyên giá. Không gọi đóng góp là lợi nhuận và không coi bảo trợ là hợp đồng đã ký.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1

- A có 100 thành viên trả tiền, doanh thu 8 triệu đồng, phí thanh toán 240.000 đồng. Hạ tầng là 4 triệu đồng và hỗ trợ 1 triệu đồng. Đóng góp sau các khoản đã nêu là **2.760.000 đồng**.
- B có GMV 40 triệu đồng, doanh thu phí 4 triệu đồng, phí thanh toán 800.000 đồng. Sau hạ tầng 4 triệu đồng và hỗ trợ 500.000 đồng, đóng góp là **-1.300.000 đồng**.
- Freemium mô tả ranh giới miễn phí/trả phí của A; thuê bao mô tả cách nhóm trả phí thanh toán định kỳ. Đây không phải hai khoản doanh thu riêng. Ở B, phần tiền vé thuộc đơn vị tổ chức không phải doanh thu hoa hồng của nền tảng trong giả định đã nêu.
- Các giả thuyết cần kiểm chứng có thể là: người dùng nhận đủ giá trị định kỳ để gia hạn A; người tổ chức có khả năng tạo nguồn sự kiện và chấp nhận phí ở B. Cần quan sát hành vi thực, không chỉ hỏi có thích ý tưởng không.
- Với cấp phép tổ chức, cần biết người giữ ngân sách, phạm vi quyền, số người dùng, quản trị, quy trình phê duyệt, yêu cầu triển khai và hỗ trợ. Không suy ra giá trị hợp đồng chỉ bằng số thành viên nhân giá gói cá nhân.
- Nếu thử A trước, có thể đo đóng góp theo nhóm khách và giữ chân trả phí; dùng tỷ lệ hoàn thành việc tổ chức buổi thảo luận làm chỉ số bảo vệ. A tốt hơn về phép tính hiện tại nhưng vẫn cần kiểm chứng giả định 5% trả tiền và khả năng gia hạn.

### Bài 2

Tổng tiền thu ban đầu = 100 × 200.000 = **20.000.000 đồng**. Hoàn tiền = 10 × 200.000 + 5 × 100.000 = **2.500.000 đồng**; GMV sau hoàn = **17.500.000 đồng**. Hoa hồng = 10% × 17.500.000 = **1.750.000 đồng**; phí thanh toán = 3% × 20.000.000 = **600.000 đồng**. Đóng góp = 1.750.000 - 600.000 - 500.000 = **650.000 đồng**.

Phí thanh toán vẫn dùng số thu ban đầu vì đề quy định không hoàn phí; dùng GMV sau hoàn cho phí này sẽ làm đóng góp cao giả. Lưu mã giao dịch gốc, mã lần hoàn và giá trị hoàn tích lũy; một mã lần hoàn chỉ được ghi một lần, tổng hoàn không vượt tiền thu gốc. Đối chiếu với nhà xử lý trước khi chốt báo cáo.

### Bài 3

| Khoản tính | A | B |
|---|---:|---:|
| Cơ hội quảng cáo | 160.000 | 240.000 |
| Lượt được tính tiền | 80.000 | 108.000 |
| Doanh thu | 2.400.000 đồng | 3.240.000 đồng |
| Hạ tầng + kiểm duyệt | 1.500.000 đồng | 1.900.000 đồng |
| Đóng góp | 900.000 đồng | 1.340.000 đồng |

Quyết định mẫu: “Giữ A, chưa ra mắt B vì hoàn thành nhiệm vụ 73% thấp hơn ngưỡng 78%, dù đóng góp tăng 440.000 đồng. Thử một vị trí ít gián đoạn hơn trong phạm vi nhỏ, giữ nguyên ngưỡng bảo vệ và đo lại doanh thu thực nhận lẫn hoàn thành nhiệm vụ.” Cơ hội quảng cáo không phải lượt được tính tiền; tỷ lệ 45% của B phải áp vào đúng 240.000 cơ hội.

### Bài 4

Hồ sơ mẫu: “Đề nghị cấp quyền có thời hạn 12 tháng cho tối đa 300 giáo viên của hệ thống trường, thu theo hợp đồng năm; không chuyển quyền sở hữu phần mềm. Chỉ báo đã mua khi tài chính phê duyệt và người có thẩm quyền xác nhận hợp đồng, phạm vi và lịch thanh toán. Giá 36 triệu đồng là ứng viên cần xác nhận, không phải doanh thu chắc chắn.

Hạ tầng = 300 × 3.000 × 12 = 10,8 triệu đồng; tổng chi phí đã nêu = 10,8 + 12 + 8 = 30,8 triệu đồng; đóng góp năm đầu = 5,2 triệu đồng, chưa phải lợi nhuận. Đo tỷ lệ giáo viên thực hiện một kế hoạch có nội dung trong 30 ngày sau triển khai; đề xuất ngưỡng nghiệm thu hành vi phải được hai bên thống nhất, không suy từ số tài khoản đã tạo.

Phạm vi chưa bao gồm phân phối lại, tùy biến riêng hoặc quyền cho trường ngoài hệ thống. Given đã có 300 quyền hoạt động, When yêu cầu thêm 150 quyền, Then chưa tự kích hoạt vượt phạm vi; gửi phương án thay đổi số lượng, chi phí và quyền, chờ đồng ý.

Ở 450 giáo viên, hạ tầng là 16,2 triệu đồng; chi phí đã nêu thành 36,2 triệu đồng, đóng góp tại giá cũ là -0,2 triệu đồng. Không nhận mở rộng tự động; thương lượng lại phạm vi hoặc ngân sách với bên phê duyệt.” Cấp phép có thời hạn có thể đồng thời mang tính thuê bao; không chia toàn bộ tiền hợp đồng cho 12 để gọi MRR khi chưa tách khoản triển khai một lần.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao số lần mở ứng dụng thấp chưa đủ kết luận một thuê bao sao lưu không có giá trị?
2. Freemium và dùng thử có thời hạn khác nhau ở quyền lợi nào khi thời gian trôi qua?
3. Vì sao một giấy phép phần mềm trả hàng năm có thể vừa là cấp phép vừa là thuê bao?
4. Điều gì có thể làm doanh thu quảng cáo không tăng dù số cơ hội hiển thị tăng gấp đôi?
5. Vì sao tỷ lệ chuyển đổi tăng sau khi cắt gói miễn phí chưa chứng minh tổng số khách trả tiền tăng?
6. Đóng góp sau chi phí biến đổi dương có chứng minh sản phẩm đã có lợi nhuận không? Cần xem thêm gì?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Sao lưu có thể duy trì khả năng khôi phục và bảo vệ liên tục mà không cần đăng nhập thường xuyên. Cần đo sao lưu thành công, phục hồi được và lý do gia hạn, không đồng nhất hoạt động giao diện với giá trị.
2. Freemium cho phép tiếp tục dùng phạm vi miễn phí có ý nghĩa; dùng thử có thời hạn kết thúc quyền thử sau mốc đã thông báo. Một sản phẩm có thể đồng thời dùng hai cơ chế nhưng phải nói rõ quyền nào còn lại.
3. Cấp phép mô tả quyền và phạm vi sử dụng; thuê bao mô tả duy trì quan hệ trả tiền theo kỳ. Hai trục không loại trừ nhau nên cần phân loại từng thành phần hợp đồng.
4. Tỷ lệ lượt hợp lệ hoặc nhu cầu mua có thể giảm, CPM thực nhận có thể thấp hơn, hoặc người dùng rời đi sớm. Doanh thu phải tính từ lượt được trả tiền và mức giá thực nhận cùng kỳ, không từ cơ hội tối đa.
5. Mẫu số có thể co lại vì ít người đạt giá trị hoặc ở lại hơn. Ví dụ 5% của 1.000 là 50 người, nhưng 8% của 500 chỉ là 40; cần quan sát số tuyệt đối và nhóm thời điểm bắt đầu.
6. Không. Phần đóng góp còn phải trang trải phát triển, vận hành cố định và thu hút khách hàng; thời gian thu tiền cũng có thể không khớp nghĩa vụ phục vụ. Cần báo riêng phạm vi chi phí, dòng tiền và các khoản chưa đưa vào.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ người dùng, người mua, người giữ ngân sách và người thực sự thanh toán cho mỗi ứng viên.
- [ ] Mô tả được kết quả người dùng và nhịp giá trị làm cơ sở cho cơ chế thu tiền.
- [ ] Tách mô hình thu tiền, đơn vị tính giá, mức giá, cấu trúc gói và phạm vi quyền; mỗi khoản thu chỉ xuất hiện một lần.
- [ ] So sánh các ứng viên trên cùng kỳ, cùng nhóm khách và điều kiện thuế, hoàn tiền, chi phí được công bố.
- [ ] Tách GMV, doanh thu phí, tiền thu và đóng góp; MRR không chứa khoản triển khai một lần.
- [ ] Đưa chi phí biến đổi của cả nhóm miễn phí và trả phí vào bảng, ghi rõ phí thanh toán tính trên đại lượng nào.
- [ ] Xác định trước cách xử lý hoàn toàn bộ, hoàn một phần, thông báo lặp và thanh toán thất bại.
- [ ] Kiểm tra hủy, hạ gói, quyền đã mua và xuất dữ liệu không gây mất nội dung hoặc thu ngoài ý muốn.
- [ ] Gắn mỗi giả thuyết với mẫu số, cửa sổ quan sát, nguồn đo, ngưỡng tiếp tục và điều kiện dừng; chưa đủ dữ liệu không bị ghi thành đạt.
- [ ] Đối chiếu chỉ số kinh doanh với ít nhất một chỉ số bảo vệ trải nghiệm, đồng thời rà phạm vi cấp phép hoặc kiểm soát quảng cáo nếu áp dụng.

## Kết luận

Không có mô hình tốt nhất cho mọi sản phẩm. Thuê bao cần lý do tiếp tục trả tiền; giao dịch cần những lần trao đổi tạo giá trị đủ tốt; quảng cáo cần cân bằng ba nhóm lợi ích; cấp phép cần phạm vi quyền và năng lực phục vụ bên mua; freemium cần một tầng miễn phí có ý nghĩa và đường nâng cấp bền vững.

Cách lựa chọn đáng tin cậy là nối **vấn đề người dùng → giá trị tạo ra → bên trả tiền → sự kiện thu tiền → chi phí → bằng chứng kiểm chứng**. Từ đó, PM mới có cơ sở định vị, ưu tiên tính năng, lập lộ trình và điều chỉnh hướng phát triển bằng số liệu mà không đánh đổi niềm tin của người dùng để lấy doanh thu ngắn hạn.

## Tài liệu tham khảo

- [Stripe Documentation](https://docs.stripe.com/) — Tra cứu các mục Billing/Subscriptions và Connect về vòng đời thuê bao, thanh toán, phí nền tảng và hoàn tiền; dùng để phân biệt doanh thu định kỳ với luồng tiền giao dịch.
- [Google Ad Manager Help](https://support.google.com/admanager/) — Tra cứu chỉ số CPM, eCPM và báo cáo phân phối quảng cáo để kiểm tra mẫu số lượt hiển thị được tính tiền, không đồng nhất với cơ hội quảng cáo.
- [WIPO: World Intellectual Property Organization](https://www.wipo.int/) — Tra cứu hướng dẫn thương mại hóa tài sản trí tuệ và cấp phép để phân biệt quyền sử dụng, phạm vi và chuyển quyền sở hữu; không dùng như mẫu hợp đồng áp dụng tự động.
- [Strategyzer](https://www.strategyzer.com/) — Tra cứu Business Model Canvas và sách Business Model Generation của nhóm tác giả để nối phân khúc khách hàng, giá trị, dòng doanh thu, cấu trúc chi phí và mô hình freemium.

Các liên kết trên dẫn tới cổng chính thức; dùng tên mục để tìm đúng tài liệu cần tra cứu. Điều khoản hợp đồng, ghi nhận doanh thu và yêu cầu dữ liệu khi áp dụng thực tế cần được bộ phận chuyên môn rà soát theo bối cảnh triển khai.
