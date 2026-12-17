# Tần suất đóng phí và quy tắc chuyển đổi kỳ phí

> **Trọng tâm bài học:** Phân tích tần suất đóng phí bằng đúng bảng hệ số, ngày hiệu lực và lịch nghĩa vụ của sản phẩm, thay vì lấy phí năm chia đều cho số kỳ. **Nguyên tắc cốt lõi:** Chỉ thay thế lịch cũ khi thay đổi được chấp thuận và đủ điều kiện áp dụng; tiền đã nhận, lệnh thu đang xử lý và quyền lợi tại ngày sự kiện phải được kiểm chứng riêng để không thu trùng hoặc chi sai.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt định kỳ đóng phí với phương thức thanh toán, thời hạn đóng phí và thời hạn bảo hiểm.
- Đọc bảng hệ số kỳ phí, tính số tiền mỗi kỳ và so sánh tổng phí trên cùng khoảng thời gian.
- Đặc tả chuyển đổi kỳ phí theo phiên bản sản phẩm, ngày hiệu lực và trạng thái nghĩa vụ phí đang tồn tại.
- Xử lý kỳ chuyển tiếp mà không thu trùng, tự hoàn phí hoặc tự chia phí theo ngày khi chưa có quy tắc.
- Kiểm tra ảnh hưởng của thay đổi kỳ phí đến báo giá, minh họa, lịch thu và đối soát thanh toán.
- Giữ tách biệt lịch đóng phí với phiên bản quyền lợi, hồ sơ yêu cầu chi trả và hạn mức dùng chung.

Đổi từ đóng quý sang đóng tháng không mặc nhiên có nghĩa là lấy phí quý chia ba. Một thay đổi hợp lệ phải xác định được hệ số, thời điểm áp dụng, lịch thu thay thế và cách xử lý tiền đã nhận.

Bài học tập trung vào phân tích nghiệp vụ bảo hiểm trong bước báo giá, lập minh họa và phục vụ hợp đồng. Các sản phẩm, nhân vật, hệ số, ngày và số tiền trong tình huống đều **giả lập để học**, không phải biểu phí của doanh nghiệp cụ thể hay khuyến nghị lựa chọn sản phẩm cho cá nhân.

## 1. Kỳ phí đang mô tả điều gì?

### 1.1. Sáu khái niệm không được gộp làm một

| Khái niệm | Câu hỏi được trả lời | Ví dụ giả lập |
|---|---|---|
| Định kỳ đóng phí, hay tần suất đóng phí | Nghĩa vụ phí định kỳ đến hạn bao lâu một lần? | Năm, nửa năm, quý, tháng |
| Ngày đến hạn | Kỳ phí cụ thể phải được thanh toán vào ngày nào? | Ngày 01/07/2027 |
| Phương thức thanh toán | Tiền được chuyển tới doanh nghiệp bằng cách nào? | Chuyển khoản, trích nợ tự động |
| Thời hạn đóng phí | Nghĩa vụ đóng phí theo thiết kế kéo dài bao lâu? | 15 năm |
| Thời hạn bảo hiểm | Phạm vi bảo vệ được thiết lập cho khoảng thời gian nào, với điều kiện gì? | Đến tuổi hợp đồng quy định |
| Chu kỳ khấu trừ chi phí | Một loại chi phí được trừ khỏi tài khoản hợp đồng theo nhịp nào? | Khấu trừ chi phí hàng tháng theo điều khoản |

Một hợp đồng có thể được thiết kế đóng phí năm nhưng có chi phí khấu trừ hàng tháng. Không được vì vậy hiển thị định kỳ đóng phí là tháng. Ngược lại, 12 kỳ phí tháng trong một năm không có nghĩa là mỗi tháng người được bảo hiểm mua một hợp đồng độc lập, hoặc hạn mức năm được cấp lại 12 lần.

Với sản phẩm cho phép đóng phí linh hoạt, cần phân biệt khoản phí dự kiến trong minh họa, nghĩa vụ tối thiểu nếu có, khoản đóng thêm và cơ chế duy trì hiệu lực. Không áp mô hình phí cố định của bài này cho mọi sản phẩm liên kết đầu tư hay mọi hợp đồng phi nhân thọ.

### 1.2. Phổ biến không đồng nghĩa với bắt buộc cho mọi sản phẩm

Hướng dẫn dành cho người tiêu dùng của cơ quan quản lý New York nêu các lựa chọn năm, nửa năm, quý và tháng, đồng thời lưu ý tổng chi phí có thể khác nhau theo tần suất. Đây là căn cứ tham khảo về khái niệm, không phải quy tắc áp dụng trực tiếp tại Việt Nam. Khi phân tích một sản phẩm, phải lấy danh sách định kỳ và biểu phí từ tài liệu sản phẩm đã được phê duyệt. [Nguồn: New York DFS, mục về premium mode](https://www.dfs.ny.gov/faqs/consumer_faqs/life_insurance?page=1).

Tần suất và phương thức là hai thuộc tính khác nhau nhưng có thể ràng buộc lẫn nhau. Chẳng hạn, phiếu yêu cầu điều chỉnh nội dung hợp đồng mẫu POS02_2026.11 của AIA Việt Nam liệt kê bốn định kỳ và gắn lựa chọn tháng với phương thức Auto-Deduct. Đây là điều kiện của **biểu mẫu được dẫn**, không đủ để kết luận mọi hợp đồng bảo hiểm đều bắt buộc trích nợ khi đóng tháng. [Nguồn: Phiếu yêu cầu điều chỉnh của AIA Việt Nam, trang 1](https://www.aia.com.vn/content/dam/vn-wise/dich-vu/thay-doi-thong-tin-hop-dong-bao-hiem/2026/POS02-PYC-dieu-chinh-noi-dung-HDBH-2026-11.pdf).

Các câu hỏi cần làm rõ cho từng sản phẩm:

1. Được đóng theo những định kỳ nào, ở giai đoạn phát hành và giai đoạn phục vụ hợp đồng?
2. Có mức phí tối thiểu cho mỗi kỳ hoặc điều kiện về phương thức thu không?
3. Sản phẩm bổ sung có bắt buộc đồng bộ định kỳ với sản phẩm chính không?
4. Định kỳ mới có được áp dụng trong năm hợp đồng hay chỉ tại ngày kỷ niệm?
5. Có khoản phí, ưu đãi hoặc điều kiện nào thay đổi theo kênh thu không?
6. Bảng hệ số nào được áp dụng cho hợp đồng đang xét và từ ngày nào?

Không đủ dữ liệu thì kết quả là “chưa xác định được kỳ phí hợp lệ”, không phải tự chọn giá trị mặc định dễ bán nhất.

## 2. Từ phí tham chiếu đến số tiền từng kỳ

### 2.1. Công thức phải kèm phạm vi và phiên bản

Xét một sản phẩm giả lập có phí năm tham chiếu `A`, hệ số cho định kỳ `m` là `f(m)` và số kỳ trong một năm đủ là `n(m)`:

```text
Phí một kỳ trước điều chỉnh khác = A × f(m)
Tổng phí cho một năm đủ theo định kỳ m = Phí một kỳ × n(m)
```

Công thức trên chỉ đúng khi bảng phí của sản phẩm được định nghĩa theo cách đó, các kỳ dùng cùng mức phí và không có thay đổi giữa năm. “Phí năm tham chiếu” là đầu vào tính toán; “tổng phí năm khi đóng tháng” là một kết quả khác. Hai trường này không nên cùng mang nhãn “phí năm”.

**Bảng hệ số hoàn toàn giả lập:** phí năm tham chiếu 24.000.000 đồng; không có thuế, khoản thu thêm, chiết khấu hoặc thay đổi quyền lợi trong phép so sánh này.

| Định kỳ | Số kỳ trong năm đủ | Hệ số mỗi kỳ | Phí mỗi kỳ | Tổng phí một năm đủ |
|---|---:|---:|---:|---:|
| Năm | 1 | 1,00 | 24.000.000 | 24.000.000 |
| Nửa năm | 2 | 0,51 | 12.240.000 | 24.480.000 |
| Quý | 4 | 0,26 | 6.240.000 | 24.960.000 |
| Tháng | 12 | 0,09 | 2.160.000 | 25.920.000 |

Từ bảng này:

- Phí tháng không phải `24.000.000 / 12 = 2.000.000` đồng.
- Ba kỳ tháng có tổng 6.480.000 đồng, không bằng một kỳ quý 6.240.000 đồng.
- Khoản cần chuẩn bị mỗi lần đóng tháng nhỏ hơn mỗi lần đóng quý, nhưng tổng cho một năm đủ cao hơn 960.000 đồng trong chính bộ giả định này.
- Chênh lệch tổng phí tháng so với đóng năm là 1.920.000 đồng, tương đương 8% của 24.000.000 đồng. Đây **không phải** lãi suất vay, tỷ suất sinh lời hay một quy tắc chung của thị trường.

Tài liệu của Virginia SCC giải thích rằng tần suất thu và chi phí quản trị có thể liên quan đến tổng phí; cơ chế thanh toán tự động cũng có thể ảnh hưởng chi phí. Khi làm yêu cầu, không lấy lời giải thích đó để tự suy ra hệ số. Hệ số và điều kiện giảm phí vẫn phải có nguồn phê duyệt riêng. [Nguồn: Virginia Life Insurance Guide, phần chi phí bảo hiểm](https://www.scc.virginia.gov/consumers/insurance/health-insurance-consumer/tips,-guides-publications/virginia-life-insurance-guide/).

### 2.2. Tách các cấu phần trước khi cộng

Một báo giá có thể gồm sản phẩm chính, nhiều sản phẩm bổ sung và khoản thu khác. Không mặc định cùng một hệ số áp dụng cho toàn bộ tổng phí. Bản tính cần chỉ ra:

| Cấu phần | Đầu vào cần xác nhận | Rủi ro nếu chỉ lưu tổng cuối |
|---|---|---|
| Sản phẩm chính | Phí tham chiếu, hệ số, phụ phí thẩm định nếu có | Không giải thích được phần chênh lệch |
| Sản phẩm bổ sung | Định kỳ được phép, mức phí theo tuổi hoặc biểu riêng | Chuyển được sản phẩm chính nhưng không chuyển được toàn hợp đồng |
| Khoản thu hoặc giảm trừ | Căn cứ tính, điều kiện, thứ tự áp dụng | Giảm hai lần hoặc tính thêm khoản không áp dụng |
| Làm tròn | Đơn vị, phương pháp và cấp làm tròn | Sổ thu lệch với báo giá dù cùng biểu phí |

Ví dụ làm tròn giả lập: phí tham chiếu của hai cấu phần lần lượt là 10.000.001 và 700.005 đồng; cả hai dùng hệ số tháng 0,09; làm tròn đến đồng gần nhất với phần lẻ từ 0,5 trở lên làm tròn lên.

```text
Làm tròn từng cấu phần:
10.000.001 × 0,09 = 900.000,09 → 900.000
   700.005 × 0,09 =  63.000,45 →  63.000
Tổng = 963.000 đồng

Cộng trước rồi làm tròn một lần:
(10.000.001 + 700.005) × 0,09 = 963.000,54
Tổng = 963.001 đồng
```

Chênh lệch một đồng không phải lý do cho phép hệ thống tự “cân đối” tùy chỗ. Chọn đúng thứ tự mà tài liệu sản phẩm quy định, lưu dấu vết phép tính và dùng nhất quán giữa báo giá, chứng từ thu, đối soát. Nếu biểu phí trả trực tiếp số tiền mỗi kỳ thay vì hệ số, phải dùng đúng đầu ra của biểu đó.

### 2.3. Ba tổng tiền cần hiển thị riêng

1. **Tổng quy đổi cho một năm đủ:** dùng để so sánh các phương án khi các yếu tố khác giữ nguyên.
2. **Tổng nghĩa vụ thực tế trong năm chuyển đổi:** cộng các kỳ cũ còn hiệu lực với các kỳ mới hợp lệ trong khoảng năm đang xét.
3. **Số tiền còn phải thu trong phạm vi báo cáo:** tổng nghĩa vụ hợp lệ của khoảng thời gian đã chọn trừ các phân bổ thanh toán hợp lệ, có xét điều chỉnh được duyệt. Phải tách phần đã đến hạn hoặc quá hạn với phần chưa đến hạn; tổng chưa thanh toán đến cuối năm không đồng nghĩa nợ phí hiện tại.

Không thể lấy tổng quy đổi năm trừ tất cả tiền từng nhận để suy ra nợ phí: tiền có thể đang chờ phân bổ, thuộc năm khác hoặc đã được hoàn. Cũng không được gọi phí tháng nhân 12 là số tiền chắc chắn sẽ thu trong năm nếu hợp đồng chỉ chuyển sang tháng từ tháng 7.

## 3. Quy tắc chuyển đổi kỳ phí phải trả lời những gì?

### 3.1. Chuyển định kỳ không phải tạo hợp đồng thay thế

Trong phạm vi bài này, chuyển đổi kỳ phí là thay đổi lịch và số tiền nghĩa vụ phí của cùng hợp đồng theo điều kiện sản phẩm. Đây không phải việc chuyển bảo hiểm có kỳ hạn thành bảo hiểm trọn đời, thay doanh nghiệp bảo hiểm, tăng quyền lợi hay khôi phục hiệu lực.

Một hồ sơ đồng thời xin đổi kỳ phí và thêm quyền lợi phải được tách thành các thay đổi có điều kiện, ngày hiệu lực và phê duyệt riêng. Phê duyệt một phần không có nghĩa là tất cả thay đổi cùng thành công.

### 3.2. Phân biệt vai trò của các bên

- **Bên mua bảo hiểm:** chủ thể giao kết, có nghĩa vụ và quyền theo hợp đồng; quyền yêu cầu đổi định kỳ phải được xác minh theo quy định áp dụng.
- **Người được bảo hiểm:** người có tính mạng, sức khỏe hoặc đối tượng rủi ro được bảo hiểm theo sản phẩm; không tự động là người có quyền đổi kỳ phí nếu không đồng thời có thẩm quyền.
- **Người thụ hưởng:** người được chỉ định nhận quyền lợi thuộc phạm vi chỉ định; không mặc nhiên là người được nhận mọi khoản hoàn phí hoặc có quyền thay đổi lịch thu.
- **Người thanh toán thực tế:** người chuyển tiền; việc có tên trên tài khoản chuyển tiền không tự biến họ thành bên mua hay người thụ hưởng.

Ví dụ giả lập: Minh là bên mua, Lan là người được bảo hiểm, Thu là người thụ hưởng quyền lợi tử vong, một đơn vị trả hộ phí. Khi Thu yêu cầu đổi kỳ phí, cần kiểm tra tư cách đại diện và ủy quyền; không thể chấp thuận chỉ vì Thu có tên trong hồ sơ hợp đồng. Khi xử lý tiền thừa, cũng không tự chuyển tiền cho Thu dựa trên vai trò người thụ hưởng tử vong.

### 3.3. Tối thiểu bốn mốc ngày

| Mốc | Ý nghĩa | Không được suy diễn |
|---|---|---|
| Ngày nhận yêu cầu | Hồ sơ thay đổi được tiếp nhận | Không tự làm kỳ cũ ngừng có hiệu lực |
| Ngày hồ sơ đầy đủ | Điều kiện xử lý hồ sơ đã đạt | Không thay thế ngày chấp thuận |
| Ngày chấp thuận | Doanh nghiệp đưa ra quyết định | Không luôn bằng ngày áp dụng định kỳ mới |
| Ngày hiệu lực thay đổi | Kỳ phí mới bắt đầu chi phối theo quyết định | Không được tự hồi tố vì khách đã trả theo số tiền mong muốn |

Ngày lập thông báo phí và ngày nhận tiền cũng phải lưu riêng. Một thông báo tạo sớm không làm phát sinh quyền thu trùng sau khi lịch đã bị thay thế hợp lệ. Ngược lại, yêu cầu đang chờ xử lý không phải căn cứ để xóa nghĩa vụ phí cũ.

### 3.4. Bảng quyết định theo phiên bản sản phẩm

| Tình trạng tại lúc xem xét | Câu hỏi nghiệp vụ | Hướng xử lý cần được quy định |
|---|---|---|
| Hợp đồng đang có hiệu lực, các kỳ trước đã thanh toán | Được chuyển tại ranh giới kỳ nào? | Tạo lịch mới từ ngày được duyệt |
| Có nợ phí | Nợ phải thanh toán trước hay được chuyển kèm? | Không tự xóa, gộp hoặc dời nợ |
| Đã trả trước kỳ bao trùm ngày dự kiến chuyển | Có được chuyển giữa khoảng đã trả không? | Đối soát, xác định phần được giữ, chuyển hoặc hoàn theo quy tắc |
| Phương thức mới chưa đủ điều kiện | Được chấp thuận treo hay phải hoàn tất đăng ký trước? | Không tạo lệnh trích nợ khi chưa có căn cứ và sự chấp thuận cần thiết |
| Sản phẩm bổ sung không hỗ trợ kỳ mới | Phải từ chối, chọn kỳ chung hay tách lịch được phép? | Không tự bỏ sản phẩm bổ sung |
| Hợp đồng mất hiệu lực hoặc chấm dứt | Đổi kỳ phí có còn là giao dịch hợp lệ không? | Chuyển đúng quy trình, không dùng đổi kỳ phí để khôi phục ngầm |
| Có thay đổi quyền lợi đang chờ | Thứ tự áp dụng và bảng phí nào được dùng? | Khóa hoặc phối hợp các thay đổi theo quy tắc được duyệt |

Thời gian gia hạn đóng phí, điều kiện duy trì hiệu lực, quyền hoàn phí và thẩm quyền phê duyệt đều là dữ liệu hợp đồng hoặc quy định áp dụng. Không gán một số ngày hay một tỷ lệ chung cho toàn bộ sản phẩm.

## 4. Thiết kế kỳ chuyển tiếp

### 4.1. Nguyên tắc không hở, không trùng

Trên cùng một cấu phần phí, cùng khoảng chịu phí và cùng loại nghĩa vụ, không được đồng thời để lịch cũ và lịch mới cùng yêu cầu thanh toán cho một nghĩa vụ đã được thay thế. Tuy nhiên, cần phân biệt trùng nghĩa vụ với hai cấu phần hợp lệ đến hạn cùng ngày.

Các kiểm tra quan trọng:

- Xác định khoảng thời gian mà từng nghĩa vụ cũ đang đại diện theo thiết kế sản phẩm.
- Giữ nguyên lịch sử các kỳ đã phát sinh và thanh toán hợp lệ trước chuyển đổi.
- Đánh dấu nghĩa vụ tương lai bị thay thế bằng trạng thái có liên kết điều chỉnh, thay vì xóa dấu vết.
- Sinh lịch mới từ đúng ngày hiệu lực; không bỏ sót tháng cuối của năm hợp đồng.
- Chặn thu tự động từ lịch cũ sau khi thay đổi đã có hiệu lực, có xét các lệnh đã gửi ngân hàng và chưa có kết quả.
- Đối chiếu thông báo, lệnh thu, số tiền thực nhận và bút toán phân bổ sau thay đổi.

```mermaid
flowchart TD
    A[Nhận yêu cầu đổi kỳ phí] --> B[Xác minh bên yêu cầu và thẩm quyền]
    B --> C[Đọc quy tắc đúng phiên bản sản phẩm]
    C --> D[Kiểm tra hiệu lực hợp đồng và sổ phí]
    D --> E{Đủ điều kiện?}
    E -- Không --> F[Thông báo lý do hoặc yêu cầu bổ sung]
    E -- Có --> G[Lập phương án và ngày hiệu lực]
    G --> H[Chấp thuận theo thẩm quyền]
    H --> I[Đối soát lịch cũ và tiền đã nhận]
    I --> J[Kích hoạt lịch mới và cập nhật thông báo]
    J --> K[Kiểm tra thu trùng và lưu dấu vết]
```

Sơ đồ thể hiện các điểm kiểm soát, không khẳng định mọi doanh nghiệp dùng cùng thứ tự kỹ thuật. Nếu ngân hàng đã nhận một lệnh thu cũ, hủy lịch trên màn hình chưa đủ chứng minh lệnh đó đã được hủy thành công.

### 4.2. Không tự chia phí theo số ngày còn lại

Giả sử một kỳ quý đã được thanh toán và khách muốn đổi sang tháng ngay giữa quý. Có ít nhất ba loại thiết kế có thể gặp: chỉ cho đổi ở kỳ tiếp theo; cho đổi kèm điều chỉnh theo công thức được quy định; hoặc chỉ cho đổi tại ngày kỷ niệm hợp đồng. Người phân tích phải xác nhận phương án sản phẩm cho phép.

Không tự đặt công thức `phí quý × số ngày chưa sử dụng / số ngày quý` chỉ vì nhìn giống “phần phí thừa”. Phí, quyền lợi và điều kiện hoàn có thể không tuyến tính theo ngày. Nếu thiếu quy tắc, hồ sơ phải chờ làm rõ, không đưa kết quả tạm tính vào lịch thu chính thức.

### 4.3. Ngày lịch không phải khoảng 30 ngày

Lịch tháng nên dựa trên quy tắc ngày đến hạn của hợp đồng, không phải cộng 30 ngày liên tục. Với hợp đồng có ngày gốc 29, 30 hoặc 31, cần quy định khi tháng ngắn hơn sẽ dùng ngày cuối tháng hay ngày khác và cách quay lại ngày gốc ở tháng kế tiếp. Tương tự, làm rõ ngày nghỉ, thời điểm ghi nhận tiền, múi giờ và giao dịch nhận muộn.

Ví dụ: nếu sản phẩm giả lập quy định neo ngày 31 và dùng ngày cuối tháng khi không có ngày 31, lịch phải sinh riêng từng tháng theo quy tắc đó. Không lấy ngày 28 của tháng 2 làm ngày neo mới cho toàn bộ các tháng tiếp theo trừ khi tài liệu sản phẩm quy định như vậy.

## 5. Ví dụ hoàn chỉnh: chuyển từ quý sang tháng

### 5.1. Dữ kiện đã chốt cho tình huống giả lập

Hợp đồng **HD-KP27** có các dữ kiện sau:

- Minh là bên mua; Lan là người được bảo hiểm; Thu được chỉ định nhận quyền lợi tử vong. Việc chi trả quyền lợi sức khỏe tuân theo điều khoản riêng, không mặc định trả cho Thu.
- Năm hợp đồng đang xét từ 01/01/2027 đến 31/12/2027.
- Phí năm tham chiếu của gói quyền lợi cố định trong ví dụ là 24.000.000 đồng, không có cấu phần tính thêm hoặc thay đổi phí khác trong năm này.
- Hệ số quý là 0,26; hệ số tháng là 0,09. Làm tròn không tạo số lẻ trong trường hợp này.
- Kỳ quý đến hạn 01/01, 01/04, 01/07, 01/10. Hai kỳ đầu đã được thanh toán và phân bổ đầy đủ, mỗi kỳ 6.240.000 đồng.
- Quy tắc sản phẩm giả lập cho phép đổi sang tháng tại ngày bắt đầu kỳ quý tiếp theo, không hồi tố; các điều kiện về phương thức thanh toán đã hoàn tất.
- Yêu cầu hợp lệ nhận ngày 20/05/2027; được chấp thuận ngày 10/06/2027; thay đổi có hiệu lực 01/07/2027.
- Chưa có thanh toán hay lệnh trích nợ chưa rõ kết quả cho hai kỳ quý cuối. Điều kiện này giúp xác lập một trường hợp chuyển tiếp sạch, không có tiền trả trước cần phân bổ lại.

### 5.2. Dựng lịch trước và sau thay đổi

| Ngày đến hạn | Lịch ban đầu | Kết quả sau thay đổi | Nghĩa vụ được giữ trong năm |
|---|---:|---|---:|
| 01/01/2027 | Quý: 6.240.000 | Giữ lịch sử, đã thanh toán | 6.240.000 |
| 01/04/2027 | Quý: 6.240.000 | Giữ lịch sử, đã thanh toán | 6.240.000 |
| 01/07/2027 | Quý: 6.240.000 | Nghĩa vụ quý bị thay thế; sinh kỳ tháng | 2.160.000 |
| 01/08/2027 | Không có kỳ riêng | Sinh kỳ tháng | 2.160.000 |
| 01/09/2027 | Không có kỳ riêng | Sinh kỳ tháng | 2.160.000 |
| 01/10/2027 | Quý: 6.240.000 | Nghĩa vụ quý bị thay thế; sinh kỳ tháng | 2.160.000 |
| 01/11/2027 | Không có kỳ riêng | Sinh kỳ tháng | 2.160.000 |
| 01/12/2027 | Không có kỳ riêng | Sinh kỳ tháng | 2.160.000 |

Mỗi nghĩa vụ tháng có mã riêng; kỳ quý bị thay thế vẫn có mã và lý do điều chỉnh để đối soát. Không được cộng cột lịch ban đầu với lịch mới để lập tổng phải thu.

```text
Phí mỗi kỳ quý = 24.000.000 × 0,26 = 6.240.000
Phí mỗi kỳ tháng = 24.000.000 × 0,09 = 2.160.000

Phần nghĩa vụ trước chuyển đổi = 2 × 6.240.000 = 12.480.000
Phần nghĩa vụ sau chuyển đổi = 6 × 2.160.000 = 12.960.000
Tổng nghĩa vụ năm chuyển đổi = 25.440.000 đồng
```

Ba chỉ tiêu so sánh, trên cùng giả định quyền lợi và mức phí:

| Chỉ tiêu | Số tiền | Ý nghĩa |
|---|---:|---|
| Giữ đóng quý cả năm | 24.960.000 | Phương án đối chứng, không phải lịch đã được duyệt sau thay đổi |
| Chuyển sang tháng từ 01/07 | 25.440.000 | Nghĩa vụ thực tế của phương án chuyển đổi |
| Đóng tháng cho một năm đủ | 25.920.000 | Số quy đổi để tham khảo, không phải tổng thực thu năm chuyển đổi |

Phương án chuyển đổi cao hơn phương án giữ quý 480.000 đồng trong năm này. Mỗi lần đóng từ tháng 7 giảm từ 6.240.000 xuống 2.160.000 đồng, nhưng không thể mô tả là “tiết kiệm phí”. Cách trình bày đúng phải cho thấy cả nhịp dòng tiền lẫn tổng nghĩa vụ.

Đến hết tháng 6, số còn phải thu theo lịch mới cho phần còn lại của năm là 12.960.000 đồng, với giả định không có tiền chưa phân bổ, hoàn tiền hay điều chỉnh khác. Đây là các kỳ tương lai chưa đến hạn, không phải toàn bộ nợ phí quá hạn tại cuối tháng 6. Đến tháng 8, không được tiếp tục gọi 12.960.000 là “còn phải thu” nếu kỳ tháng 7 đã thanh toán.

### 5.3. Nếu thực tế khác dữ kiện sạch

| Phát hiện thêm | Không được làm | Cần làm |
|---|---|---|
| Khách đã trả 6.240.000 cho kỳ quý 01/07 | Tự bỏ khoản thu hoặc tự hoàn chênh lệch | Tái đối soát và áp quy tắc điều chỉnh tiền đã trả trước |
| Yêu cầu nhận 20/05 nhưng chưa được duyệt | Dừng thu quý dựa vào ngày nhận yêu cầu | Tiếp tục căn cứ lịch đang có hiệu lực và xử lý yêu cầu đúng quy trình |
| Phương thức trích nợ chưa sẵn sàng | Đánh dấu thành công rồi thử thu tháng | Xác định điều kiện còn thiếu, trạng thái và ngày có thể áp dụng |
| Khách chuyển đúng 2.160.000 trước khi thay đổi được duyệt | Xem khoản chuyển là chấp thuận đổi kỳ | Ghi nhận tiền thực nhận và đối soát với nghĩa vụ hợp lệ |
| Phí sản phẩm bổ sung tăng tại ngày kỷ niệm năm sau | Gọi toàn bộ tăng phí là chênh lệch định kỳ | Tách tác động biểu phí, quyền lợi, tuổi tính phí và định kỳ |

### 5.4. Quyết định thiết kế và đầu ra nghiệm thu

Ba quyết định làm cho phương án này kiểm chứng được:

1. **Dùng ngày hiệu lực 01/07 làm ranh giới thay lịch, không dùng ngày nhận 20/05.** Vì hai kỳ quý đầu đã được thanh toán hợp lệ, lịch sử trước ranh giới phải giữ nguyên; chỉ các nghĩa vụ tương lai thuộc quyết định thay đổi mới bị thay thế.
2. **Giữ nghĩa vụ, giao dịch tiền và phân bổ thành ba đối tượng riêng.** Vì thông báo ngân hàng có thể gửi lại hoặc tiền có thể về thừa, một cờ “đã đóng” không giải thích được tiền nào trả kỳ nào. Kỳ quý bị thay thế vẫn cần mã và liên kết tới thay đổi, không bị xóa khỏi lịch sử.
3. **Tách tổng năm chuyển đổi khỏi tổng quy đổi năm đủ và sổ quyền lợi.** Vì 25.440.000 đồng mới là tổng của lịch thực tế trong năm này, còn 25.920.000 đồng chỉ là tổng so sánh nếu đóng tháng đủ năm. Cả hai đều không cấp thêm hạn mức hay sửa khấu trừ của sự kiện tháng 6.

**Đầu ra đầu-cuối của nhánh chuẩn:** hồ sơ yêu cầu đúng thẩm quyền được tiếp nhận ngày 20/05, chấp thuận ngày 10/06 và kích hoạt lịch tháng ngày 01/07. Bộ lịch sau thay đổi chính là bảng ở mục 5.2: giữ hai kỳ quý đã trả, đánh dấu hai kỳ quý tương lai bị thay thế, tạo sáu kỳ tháng 2.160.000 đồng và cập nhật thông báo/lệnh thu tương ứng. Nếu ngày 01/07 nhận một giao dịch đã xác minh đúng 2.160.000 đồng, phân bổ đủ cho kỳ tháng 7; số còn phải thu cho tháng 8–12 là 10.800.000 đồng, đều là kỳ tương lai chưa đến hạn tại thời điểm này, với giả định không có giao dịch hay điều chỉnh khác. Xử lý lại cùng quyết định không được tạo thêm lịch.

Sản phẩm bàn giao để nghiệp vụ và kiểm thử nghiệm thu gồm **lịch trước–sau ở mục 5.2**, **quy tắc KP27-CHANGE-01 ở mục 8.2** và **bộ tiêu chí Given–When–Then ở mục 9**. Nhánh có tiền trả trước hoặc lệnh cũ chưa rõ kết quả không được dùng kết quả “chuyển sạch”: phải giữ trạng thái chờ đối soát, ghi rõ nghĩa vụ nào còn hiệu lực và chưa thông báo chuyển đổi hoàn tất.

## 6. Đối soát thanh toán: chống trùng mà không làm mất tiền thật

### 6.1. Ba thứ cần giữ riêng

**Nghĩa vụ phí** là khoản phải đóng của một kỳ hợp lệ. **Giao dịch tiền** là tiền thực tế nhận hoặc hoàn. **Phân bổ** là liên kết số tiền của giao dịch vào nghĩa vụ. Ba đối tượng không nên bị gộp thành một cờ “đã đóng”.

Với kỳ tháng 07/2027 của HD-KP27:

- Nghĩa vụ hợp lệ là 2.160.000 đồng.
- Ngân hàng gửi lặp một thông báo có cùng định danh giao dịch đã xác minh: chỉ ghi nhận một giao dịch tiền, không tăng số tiền đã nhận lần thứ hai.
- Có hai giao dịch chuyển tiền **thực sự khác nhau**, mỗi giao dịch 2.160.000 đồng: tổng tiền nhận là 4.320.000 đồng. Không được bỏ giao dịch thứ hai như một thông báo lặp chỉ vì cùng số tiền và cùng ngày.
- Sau khi phân bổ đủ kỳ tháng 7, phần còn lại phải được xử lý theo quy tắc tiền thừa. Trong nhánh giả lập này, số tiền dư được giữ ở trạng thái chờ phân bổ hoặc chỉ dẫn hợp lệ; chưa tự trừ kỳ tháng 8, chưa tự hoàn và chưa coi là tăng quyền lợi.

Định danh chống ghi nhận lặp phải dựa trên quy ước nguồn thu, tài khoản nhận và mã giao dịch phù hợp. Chỉ kiểm tra “mã hợp đồng + ngày + số tiền” có thể làm mất một khoản chuyển thật hoặc không chặn được thông báo gửi lại.

### 6.2. Thay đổi đến trong lúc ngân hàng đang xử lý

Một rủi ro phổ biến là lịch quý đã sinh lệnh thu, sau đó hệ thống sinh thêm lệnh thu tháng. Quy tắc phải xác định:

1. Lệnh cũ đang ở trạng thái chưa gửi, đã gửi, đã chấp nhận hay đã có kết quả cuối?
2. Hủy lệnh ở hệ thống nội bộ có đồng nghĩa hủy ở ngân hàng không?
3. Trong thời gian chưa rõ kết quả, có chặn lệnh mới để tránh thu hai lần không?
4. Nếu cả hai khoản tiền đều đã về, ai có quyền quyết định phân bổ, hoàn hoặc bù trừ theo quy định?
5. Thông báo nào cho bên mua phản ánh số tiền thực nhận, không chỉ số tiền dự kiến?

Dấu vết xử lý cần cho phép giải thích vì sao một khoản tiền nằm chờ, nghĩa vụ nào đã được thanh toán và quyết định điều chỉnh nào đã làm thay đổi số dư. Không đổi ngày nhận tiền để ép giao dịch khớp với lịch mới.

## 7. Đổi kỳ phí không viết lại quyền lợi tại ngày sự kiện

### 7.1. Hai trục phiên bản khác nhau

Lịch thu mới có hiệu lực từ tháng 7 không tự sửa phạm vi bảo hiểm của một sự kiện xảy ra tháng 6. Khi giải quyết quyền lợi, phải xác định phiên bản hợp đồng, sản phẩm bổ sung và điều chỉnh quyền lợi **có hiệu lực tại ngày xảy ra sự kiện**, đồng thời kiểm tra hiệu lực bảo hiểm và điều kiện đóng phí theo đúng điều khoản áp dụng.

Nên tách ít nhất:

- Lịch sử định kỳ và bảng tính phí.
- Lịch sử phạm vi bảo hiểm, mức khấu trừ, giới hạn và điều kiện quyền lợi.
- Sổ thanh toán phí và kết quả phân bổ.
- Sổ sử dụng hạn mức quyền lợi, liên kết các hồ sơ dùng chung.

Không tự reset hạn mức sức khỏe theo kỳ tháng. Không tự khấu trừ phí vào quyền lợi hoặc bù tiền thừa phí sang hồ sơ chi trả nếu thiếu căn cứ được áp dụng.

### 7.2. Kiểm tra hồ sơ bổ sung trên cùng sự kiện

Tiếp tục một nhánh quyền lợi **giả lập độc lập với phép tính phí** của HD-KP27:

- Lan gặp sự kiện sức khỏe ngày 18/06/2027; hồ sơ nộp ngày 12/08/2027. Điều kiện hiệu lực bảo hiểm đã được kiểm chứng; các khoản phí đến hạn được thanh toán đủ.
- Phiên bản quyền lợi có hiệu lực ngày 18/06 quy định: khấu trừ 1.000.000 đồng **cho một sự kiện**, giới hạn 50.000.000 đồng cho sự kiện, cùng hạn mức năm 100.000.000 đồng cho nhóm quyền lợi đang xét.
- Các hồ sơ sự kiện khác đã chi trả hợp lệ 60.000.000 đồng từ chính hạn mức năm đó. Không có khoản giữ chỗ, chờ chi trả hay giới hạn con khác trong nhánh tính này.
- Chi phí thuộc phạm vi và đã kiểm chứng của hồ sơ ban đầu là 36.000.000 đồng. Không có đồng chi trả hay khoản loại trừ khác ngoài dữ kiện đã nêu.

```text
Ứng viên chi trả sau khấu trừ = 36.000.000 - 1.000.000 = 35.000.000
Giới hạn sự kiện = 50.000.000
Hạn mức năm còn trước hồ sơ = 100.000.000 - 60.000.000 = 40.000.000
Chi trả lần đầu = min(35.000.000; 50.000.000; 40.000.000)
                = 35.000.000 đồng
```

Sau đó, bên yêu cầu nộp chứng từ bổ sung hợp lệ 10.000.000 đồng cho **cùng sự kiện**. Chứng từ đã được đối chiếu, không phải bản gửi lại của khoản đã tính. Cần tính lại tổng nghĩa vụ của sự kiện rồi trừ số đã trả, không tính một sự kiện mới:

```text
Tổng chi phí hợp lệ của sự kiện = 36.000.000 + 10.000.000 = 46.000.000
Ứng viên sau một lần khấu trừ = 46.000.000 - 1.000.000 = 45.000.000
Hạn mức dành được tối đa cho sự kiện này trong nhánh = 40.000.000
Tổng chi trả tối đa sau bổ sung = min(45.000.000; 50.000.000; 40.000.000)
                               = 40.000.000
Số trả thêm = 40.000.000 - 35.000.000 = 5.000.000 đồng
```

Kết quả đúng là trả thêm 5.000.000 đồng. Lấy riêng chứng từ bổ sung 10.000.000 rồi trừ thêm 1.000.000 để trả 9.000.000 đồng vừa áp khấu trừ lặp vừa bỏ qua hạn mức năm còn lại; trả toàn bộ 10.000.000 đồng cũng vượt số dư 5.000.000 đồng. Sau lần chi trả bổ sung, tổng sử dụng hạn mức năm là 100.000.000 đồng.

Nếu chứng từ 10.000.000 chỉ là bản gửi lại của chi phí đã được tính, hồ sơ phải được nhận diện và đối chiếu trước khi tăng chi phí hợp lệ. Nếu một hồ sơ khác cùng dùng hạn mức đang được duyệt đồng thời, không được để cả hai cùng đọc số dư cũ rồi cùng chi vượt. Sổ hạn mức phải kiểm soát khoản đã trả, khoản đang được giữ chỗ theo quy tắc của sản phẩm và việc giải phóng khoản giữ chỗ khi hồ sơ bị hủy hoặc điều chỉnh.

Số liệu nhánh này không mô tả mọi quyền lợi sức khỏe: sản phẩm có thể có cách khấu trừ, đồng chi trả, giới hạn, năm quyền lợi và cơ chế bồi hoàn khác. Điều cần giữ là truy đúng sự kiện, đúng phiên bản, đúng hạn mức và chỉ trả phần bổ sung còn được hưởng.

## 8. Dữ liệu và quy tắc cần chốt trong yêu cầu nghiệp vụ

### 8.1. Bộ dữ liệu tối thiểu để giải thích một lần đổi kỳ

| Nhóm | Dữ liệu cần giữ | Mục đích |
|---|---|---|
| Hợp đồng và các bên | Mã hợp đồng, cấu phần sản phẩm, bên mua, người được bảo hiểm, thẩm quyền yêu cầu | Không cho nhầm người hoặc nhầm cấu phần thay đổi |
| Căn cứ sản phẩm | Phiên bản quy tắc, bảng phí, khoảng hiệu lực, định kỳ được phép | Tái hiện phép tính đúng bối cảnh |
| Định kỳ | Định kỳ cũ, mới, ngày neo lịch, ngày hiệu lực | Dựng lịch không lệch ngày |
| Phép tính | Phí tham chiếu, hệ số từng cấu phần, điều chỉnh, thứ tự làm tròn | Giải thích số tiền từng kỳ |
| Hồ sơ thay đổi | Ngày nhận, ngày đủ hồ sơ, quyết định, người duyệt, lý do | Không đánh đồng yêu cầu với chấp thuận |
| Nghĩa vụ phí | Mã kỳ, ngày hạn, số tiền, lịch phiên bản nào, trạng thái, liên kết thay thế | Không thu lịch đã bị thay thế |
| Tiền và phân bổ | Định danh giao dịch, thời điểm nhận, số tiền, nghĩa vụ được phân bổ, tiền dư | Không ghi nhận lặp hoặc làm mất tiền thực |
| Thông báo và lệnh thu | Phiên bản nội dung, số tiền, trạng thái gửi, kết quả hủy hoặc thu | Đồng bộ thông tin với hành động thực tế |
| Quyền lợi liên quan | Phiên bản quyền lợi, sự kiện, hồ sơ bổ sung, khóa hạn mức theo sản phẩm | Không biến đổi lịch thu thành thay đổi quyền lợi |

Mỗi dữ liệu phải có mục đích sử dụng rõ ràng và phân quyền phù hợp. Người xem báo giá không mặc nhiên cần xem chứng từ sức khỏe, còn người xử lý tiền không mặc nhiên được sửa dữ kiện sự kiện bảo hiểm.

### 8.2. Mẫu quy tắc có thể kiểm chứng

Ví dụ quy tắc giả lập cho HD-KP27:

```text
Mã: KP27-CHANGE-01
Phạm vi: Gói quyền lợi giả lập HD-KP27, biểu phí đang áp dụng trong năm 2027.
Điều kiện:
  - Chủ thể yêu cầu đã được xác minh đúng thẩm quyền.
  - Hợp đồng đáp ứng điều kiện chuyển đổi đã quy định.
  - Không có nợ phí; phương thức thu tháng đã đủ điều kiện.
  - Không có khoản trả trước hoặc lệnh thu cũ chưa rõ kết quả
    bao trùm ngày hiệu lực dự kiến trong nhánh xử lý chuẩn.
Ngày áp dụng:
  - Ngày bắt đầu kỳ quý tiếp theo được chấp thuận, không hồi tố.
Kết quả:
  - Bảo toàn các kỳ cũ trước ngày hiệu lực.
  - Thay thế các nghĩa vụ quý tương lai thuộc khoảng chuyển đổi.
  - Sinh các kỳ tháng theo ngày neo 01 và hệ số 0,09.
  - Lưu tổng năm chuyển đổi và tổng quy đổi năm đủ ở hai trường riêng.
Ngoại lệ:
  - Có trả trước, nợ hoặc lệnh thu chưa rõ kết quả: chuyển đối soát;
    không tự dùng công thức chia phí theo ngày.
```

Không chỉ viết “hệ thống tự tính lại phí theo quy định”. Câu đó thiếu đầu vào, ngày áp dụng và hành vi khi ngoại lệ xuất hiện. Cũng không chỉ kiểm thử một tổng tiền đúng mà bỏ qua khả năng lịch cũ vẫn tiếp tục gửi lệnh thu.

### 8.3. Những điều phải hiện rõ trên báo giá và xác nhận thay đổi

Một đầu ra hữu ích nên thể hiện:

- Phí mỗi kỳ, định kỳ, ngày bắt đầu và các ngày đến hạn trong khoảng minh họa.
- Phạm vi quyền lợi giữ nguyên hay có thay đổi riêng; không gộp hai quyết định.
- Sản phẩm chính và bổ sung nào được tính, điều kiện nào còn chờ xác nhận.
- Tổng cho năm chuyển đổi và tổng quy đổi một năm đủ, với nhãn không gây nhầm lẫn.
- Số tiền đã phân bổ, số còn phải thu và tiền chờ xử lý nếu có, theo đúng thời điểm báo cáo.
- Căn cứ phiên bản tính phí và thời điểm lập; không tự coi báo giá cũ còn hiệu lực sau khi dữ kiện đã thay đổi.
- Ngày hiệu lực đã chấp thuận, hoặc trạng thái dự kiến nếu chưa có quyết định.
- Cách xử lý lịch, thông báo và phương thức thu cũ trong phạm vi được duyệt.

Nếu có minh họa giá trị hợp đồng hoặc quyền lợi không bảo đảm, thay đổi lịch nộp phí có thể làm thay đổi dòng tiền của mô hình. Cần chạy lại theo phương pháp và giả định của sản phẩm được phép sử dụng, tách phần bảo đảm với phần không bảo đảm. Không chỉ thay một ô “định kỳ” rồi giữ nguyên mọi giá trị tương lai.

## 9. Tiêu chí chấp nhận Given–When–Then

Mỗi hàng dưới đây là một ca độc lập của HD-KP27. **Given** là dữ kiện đã xác lập, **When** là hành động hoặc sự kiện và **Then** là đầu ra phải quan sát được; không cộng dồn tiền của các nhánh khác nhau.

| Mã | Given — Cho trước | When — Khi | Then — Kết quả cần nghiệm thu |
|---|---|---|---|
| AC01 | Nhánh chuyển sạch, quyết định hiệu lực 01/07 | Kích hoạt thay đổi vào đúng ngày | Giữ hai kỳ quý đã trả; hai kỳ quý tương lai bị thay thế có dấu vết; sinh đúng sáu kỳ tháng từ tháng 7–12, mỗi kỳ 2.160.000 đồng |
| AC02 | Lịch sau AC01 và cùng gói quyền lợi, mức phí giả lập | Tạo xác nhận thay đổi | Tổng năm chuyển đổi là 25.440.000 đồng; tổng quy đổi đủ năm đóng tháng là 25.920.000 đồng ở nhãn riêng; không gọi khoản đóng mỗi lần giảm là tiết kiệm tổng phí |
| AC03 | Thông báo quý 01/07 đã tạo nhưng chưa thu, không có lệnh cũ đang chờ | Thay lịch theo quyết định | Cập nhật hoặc thu hồi thông báo cũ có dấu vết; không còn cả khoản quý lẫn khoản tháng cùng phải thu cho nghĩa vụ đã được thay thế |
| AC04 | Quyết định đổi kỳ đã kích hoạt thành công | Nhận lại cùng quyết định | Trả lại kết quả đã có; số lượng nghĩa vụ và khoản điều chỉnh không tăng, không gửi thêm lệnh thu vì xử lý lại |
| AC05 | Một giao dịch ngân hàng đã xác minh và ghi nhận | Nhận lại đúng thông báo cùng định danh và nguồn thu | Không tăng tiền nhận, không phân bổ thêm; lưu được kết quả nhận diện thông báo lặp |
| AC06 | Hai giao dịch tiền thật khác nhau, mỗi giao dịch 2.160.000 đồng; kỳ 7 chưa trả | Đối soát và phân bổ | Tổng thực nhận 4.320.000 đồng; phân bổ kỳ 7 đúng 2.160.000; phần dư 2.160.000 chờ chỉ dẫn hợp lệ theo quy tắc giả lập, không bị bỏ mất |
| AC07 | Yêu cầu đổi kỳ chưa có quyết định chấp thuận | Khách trả 2.160.000 đồng theo định kỳ mong muốn | Ghi nhận tiền thực nhận; không tự kích hoạt lịch tháng hoặc xóa nghĩa vụ quý chỉ vì nhận khoản tiền này |
| AC08 | Phát hiện kỳ quý 01/07 đã thanh toán trước hoặc lệnh thu cũ chưa rõ kết quả | Thẩm định phương án chuyển | Không kích hoạt nhánh chuyển sạch; chuyển đối soát, xác định trạng thái lệnh và xử lý tiền theo thẩm quyền trước khi hoàn tất lịch mới |
| AC09 | Sự kiện 18/06, hồ sơ nộp sau ngày đổi kỳ; hiệu lực và phí đã được kiểm chứng | Chọn điều khoản để tính quyền lợi | Dùng phiên bản quyền lợi hiệu lực 18/06 để xác định phạm vi, khấu trừ và giới hạn; không dùng ngày nộp hồ sơ hay ngày đổi lịch thu để chọn phiên bản mới |
| AC10 | Nhánh quyền lợi mục 7.2 đã trả 35.000.000 đồng | Nhận chứng từ bổ sung mới hợp lệ 10.000.000 đồng cho cùng sự kiện | Tính lại tổng sự kiện và đối chiếu hạn mức dùng chung; trả thêm 5.000.000 đồng, không trừ khấu trừ lần hai. Nếu chỉ là bản gửi lại chứng từ đã tính thì không tăng chi phí hợp lệ hoặc số chi trả |
| AC11 | Hai hồ sơ cùng sử dụng một hạn mức theo sản phẩm | Hai quyết định xử lý gần đồng thời | Kiểm soát số đã trả và khoản giữ chỗ hợp lệ theo cùng sổ hạn mức; nếu tổng dự kiến vượt số còn dùng được thì chuyển xử lý theo quy tắc sản phẩm, không để cả hai cùng chi theo số dư cũ |

## 10. Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Lấy phí năm chia số kỳ dù biểu sản phẩm có hệ số | Nhầm phí tham chiếu với tổng phải đóng; phí tháng bị báo 2.000.000 thay vì 2.160.000 đồng trong ví dụ | Dùng hệ số đúng phiên bản cho từng cấu phần; lưu phép tính và thứ tự làm tròn để đối chiếu |
| Gọi khoản đóng mỗi lần thấp hơn là tổng phí thấp hơn | Chỉ nhìn nhịp dòng tiền; bên mua hiểu nhầm chuyển kỳ làm giảm tổng nghĩa vụ | Hiển thị cả phí mỗi kỳ và tổng trên cùng khoảng thời gian, cùng quyền lợi; ví dụ tổng chuyển đổi tăng 480.000 đồng so với giữ quý |
| Dùng bảng phí mới nhất cho mọi hợp đồng | Không lưu căn cứ phiên bản; tính lại hợp đồng cũ bằng quy tắc không áp dụng | Chọn bảng phí theo điều khoản và khoảng hiệu lực của đúng hợp đồng, lưu mã phiên bản trong kết quả |
| Lấy ngày nhận yêu cầu làm ngày đổi kỳ | Gộp tiếp nhận, phê duyệt và hiệu lực; lịch cũ bị hủy trước khi có căn cứ thay thế | Lưu riêng các mốc ngày, chỉ thay lịch từ ngày được duyệt; yêu cầu nhận 20/05 không tự làm kỳ cũ mất hiệu lực |
| Sinh lịch tháng nhưng quên lệnh thu quý đã gửi | Chỉ cập nhật màn hình nội bộ; khách có thể bị thu cả quý và tháng | Kiểm tra trạng thái lệnh tại nguồn thu, xác nhận kết quả hủy hoặc thu; lệnh chưa rõ kết quả phải vào nhánh đối soát |
| Tự xem tiền trả trước là khoản được hoàn theo ngày | Giả định phí tuyến tính và tự có quyền hoàn; hoàn sai hoặc phân bổ sai nghĩa vụ | Dùng đúng quy tắc chuyển đổi, hoàn và phân bổ đã duyệt; thiếu công thức thì chờ làm rõ, không đưa tạm tính vào lịch chính thức |
| Bỏ mọi giao dịch cùng ngày, cùng số tiền vì nghĩ là trùng | Dùng khóa chống trùng thiếu căn cứ; khoản chuyển thật thứ hai biến mất | Phân biệt thông báo gửi lại với giao dịch mới bằng định danh và nguồn đã đối soát; ghi nhận đủ hai khoản tiền thật |
| Reset hạn mức năm sau mỗi kỳ tháng | Gộp lịch thu với kỳ quyền lợi; cùng rủi ro được cấp lại hạn mức ngoài điều khoản | Quản lý riêng sổ phí và sổ quyền lợi; chọn phiên bản tại ngày sự kiện và đúng năm quyền lợi theo sản phẩm |
| Cho người thụ hưởng đổi lịch chỉ vì có tên trong hợp đồng | Nhầm quyền nhận quyền lợi với quyền yêu cầu thay đổi; giao dịch do sai chủ thể khởi tạo được chấp thuận | Xác minh bên mua hoặc đại diện hợp lệ; vai trò thụ hưởng tử vong của Thu không thay thế chứng cứ ủy quyền |
| Xử lý hồ sơ bổ sung như sự kiện mới | Mất liên kết sự kiện, chứng từ và số đã trả; khấu trừ lặp, chi trùng hoặc vượt hạn mức chung | Kiểm chứng chứng từ bổ sung, đối chiếu yêu cầu trùng, tính lại tổng sự kiện rồi trừ số đã chi và kiểm soát hạn mức cùng các hồ sơ khác |

## 11. Bài thực hành

### Bài 1. So sánh bốn định kỳ

Một sản phẩm giả lập có phí năm tham chiếu 18.000.000 đồng. Hệ số nửa năm là 0,515; quý là 0,265; tháng là 0,09; năm là 1. Không có khoản thu khác, thay đổi phí hoặc số lẻ làm tròn trong bài.

Hãy tính phí mỗi kỳ, tổng phí năm đủ của bốn định kỳ và chênh lệch giữa đóng tháng với đóng năm. Giải thích vì sao không được gọi chênh lệch này là lãi suất.

### Bài 2. Tổng phí năm chuyển tiếp

Một hợp đồng giả lập có năm hợp đồng từ 01/01 đến 31/12/2027, phí năm tham chiếu 30.000.000 đồng. Hệ số quý 0,26, tháng 0,09. Hai kỳ quý ngày 01/01 và 01/04 đã thanh toán đủ. Chuyển sang tháng được duyệt có hiệu lực 01/07, không có trả trước hay tiền chờ phân bổ; các điều kiện còn lại giống nhánh sạch đã nêu.

Hãy liệt kê số kỳ còn lại, tính tổng năm chuyển đổi, tổng nếu giữ quý cả năm và tổng quy đổi một năm đủ đóng tháng. Ghi nhãn nào cần hiển thị riêng.

### Bài 3. Phân loại yêu cầu và tiền nhận

Trong HD-KP27, Thu là người thụ hưởng tử vong, không có thông tin xác minh ủy quyền. Thu gửi yêu cầu đổi kỳ. Sau đó, ngân hàng gửi hai lần cùng thông báo giao dịch mã TX-071, số tiền 2.160.000 đồng. Ngày kế tiếp có một giao dịch thực tế khác mã TX-072, cũng 2.160.000 đồng. Cả hai mã giao dịch đã được đối soát thuộc nguồn nhận tiền này.

Trả lời:

1. Có thể chấp thuận yêu cầu đổi kỳ chỉ dựa trên vai trò của Thu không?
2. Tổng tiền thực nhận là bao nhiêu, nếu hai thông báo TX-071 chỉ là gửi lại cùng giao dịch?
3. Nếu lịch tháng đã được chấp thuận và kỳ tháng 7 còn chưa thanh toán, phân bổ kỳ tháng 7 được bao nhiêu; phần còn lại xử lý thế nào theo quy tắc giả lập của bài?

### Bài 4. Hồ sơ bổ sung sau chuyển định kỳ

Một nhánh quyền lợi giả lập khác có hạn mức năm 80.000.000 đồng; các sự kiện khác đã dùng 50.000.000 đồng; không có giữ chỗ hoặc khoản chờ chi khác. Giới hạn một sự kiện 40.000.000 đồng và khấu trừ 1.000.000 đồng cho một sự kiện. Sự kiện được bảo hiểm xảy ra trước ngày đổi kỳ phí; phiên bản tại ngày sự kiện được kiểm chứng hợp lệ. Mọi điều kiện khác đã thỏa mãn.

Chi phí hợp lệ ban đầu là 25.000.000 đồng và doanh nghiệp đã chi 24.000.000 đồng. Sau đổi kỳ, có chứng từ bổ sung mới hợp lệ 12.000.000 đồng cho cùng sự kiện, không trùng khoản đã tính. Hãy tính tổng được chi sau bổ sung, số trả thêm và số dư hạn mức năm. Có được dùng ngày nộp bổ sung để cấp hạn mức mới không?

### Bài 5. Thiết kế lịch ngày 31 và nhánh lệnh thu chưa rõ kết quả

Một hợp đồng giả lập độc lập có phí năm tham chiếu 12.000.000 đồng, hệ số quý 0,26 và tháng 0,09. Ngày neo là 31; tháng không có ngày 31 dùng ngày cuối tháng rồi quay lại ngày 31 khi có. Quyết định cho phép chuyển quý sang tháng tại 31/01/2028, các điều kiện khác đã đạt. Tuy nhiên, lệnh thu quý 3.120.000 đồng cho kỳ 31/01 đã gửi ngân hàng, chưa có kết quả.

Quy tắc giả lập quy định: chỉ kích hoạt nhánh chuẩn khi kết quả lệnh cũ đã xác định và đối soát xong; nếu lệnh thất bại và không có tiền nhận thì được dùng lịch mới; nếu lệnh thành công thì chuyển xử lý tiền trả trước theo thẩm quyền, chưa tự hoàn hay phân bổ lại. Hồ sơ chờ đối soát không được báo hoàn tất hoặc tự phát lệnh thu tháng. Ba nhánh được quan sát độc lập tại thời điểm xét kích hoạt ngày 31/01; bài tập không xét việc áp dụng hồi tố sau ngày này.

Hãy lập lịch tháng dự kiến cho ba kỳ đầu, tính số tiền mỗi kỳ và viết ba tiêu chí Given–When–Then tương ứng với lệnh còn chờ, thất bại không nhận tiền và thành công đã nhận tiền. Nêu rõ khi nào lịch chỉ là dự kiến, khi nào được kích hoạt.

<details>
<summary>Đáp án tự đối chiếu bài tập</summary>

**Bài 1.** Đóng năm: 18.000.000 đồng/kỳ, tổng 18.000.000. Nửa năm: 9.270.000 đồng/kỳ, tổng 18.540.000. Quý: 4.770.000 đồng/kỳ, tổng 19.080.000. Tháng: 1.620.000 đồng/kỳ, tổng 19.440.000. Chênh lệch tháng so với năm là 1.440.000 đồng. Đây là so sánh tổng phí theo lịch đóng trong bộ giả định, không có cấu trúc khoản vay, thời điểm dòng tiền và phương pháp xác định lãi suất để kết luận là lãi suất.

**Bài 2.** Phí quý 7.800.000 đồng; phí tháng 2.700.000 đồng. Có sáu kỳ tháng, vào ngày 01 của tháng 7, 8, 9, 10, 11, 12. Tổng chuyển đổi = `2 × 7.800.000 + 6 × 2.700.000 = 31.800.000` đồng. Giữ quý cả năm = 31.200.000 đồng. Tổng quy đổi năm đủ đóng tháng = 32.400.000 đồng. Phương án chuyển đổi cao hơn giữ quý 600.000 đồng. Ba tổng này phải có nhãn riêng; không gắn 32.400.000 vào nhãn tổng thực tế năm chuyển đổi.

**Bài 3.** Chưa đủ căn cứ chấp thuận yêu cầu của Thu; cần xác minh quyền yêu cầu hoặc đại diện hợp lệ. TX-071 chỉ ghi nhận một lần, TX-072 là khoản tiền thật khác; tổng thực nhận 4.320.000 đồng. Khi kỳ tháng 7 hợp lệ còn nợ 2.160.000 đồng, phân bổ tối đa đúng số đó vào kỳ này. Phần còn lại 2.160.000 đồng ở trạng thái chờ xử lý theo quy tắc giả lập, không tự mất đi, không mặc định hoàn cho người thụ hưởng, cũng không tự coi là đã đóng tháng 8.

**Bài 4.** Tổng chi phí hợp lệ = 37.000.000 đồng. Sau một lần khấu trừ là 36.000.000 đồng, dưới giới hạn sự kiện 40.000.000. Hạn mức năm dành tối đa cho sự kiện này là `80.000.000 - 50.000.000 = 30.000.000`. Tổng được chi sau bổ sung 30.000.000 đồng; đã trả 24.000.000 nên trả thêm 6.000.000 đồng. Hạn mức năm còn 0. Không cấp lại hạn mức chỉ vì đổi kỳ phí hoặc nộp bổ sung vào một ngày khác.

**Bài 5.** Phí quý là **12.000.000 × 0,26 = 3.120.000** đồng; phí tháng là **12.000.000 × 0,09 = 1.080.000** đồng. Lịch dự kiến có các ngày **31/01/2028, 29/02/2028, 31/03/2028**, mỗi kỳ 1.080.000 đồng: 2028 là năm nhuận và tháng 2 ngắn không làm mất ngày neo 31.

| Given | When | Then |
|---|---|---|
| Lệnh quý đang chờ kết quả, mọi điều kiện khác đã đạt | Đến ngày dự kiến 31/01 | Giữ hồ sơ chờ đối soát và lịch tháng ở trạng thái dự kiến; không báo hoàn tất, không phát thêm lệnh thu tháng |
| Ngân hàng xác nhận lệnh quý thất bại, không có tiền thực nhận và đã đối soát xong | Xử lý quyết định chuyển hiệu lực 31/01 theo quy tắc giả lập | Được kích hoạt lịch mới, thay thế nghĩa vụ quý có dấu vết; ba kỳ tháng theo lịch đã tính, không ghi nhận khoản tiền 3.120.000 đồng chưa hề nhận |
| Ngân hàng xác nhận lệnh quý thành công và tiền đã nhận | Đối soát kết quả lệnh cũ | Ghi nhận đúng tiền thật và chuyển nhánh tiền trả trước; chưa kích hoạt nhánh chuẩn, không tự hoàn chênh lệch hoặc tự phân bổ lại |

Ba nhánh không cộng dồn. Lịch đúng ngày chưa đủ để kích hoạt: phải xử lý xong rủi ro thu trùng và biết tiền thực tế đang ở đâu.

</details>

## 12. Câu hỏi tự kiểm tra

1. Vì sao phí tháng nhân 12 có thể khác phí đóng năm và cũng khác tổng nghĩa vụ năm chuyển đổi?
2. Ngày nhận yêu cầu, ngày chấp thuận và ngày hiệu lực khác nhau thì lịch nào được dùng trước ngày hiệu lực?
3. Đã thu phí quý bao trùm ngày muốn chuyển có được tự lấy phần ngày còn lại để hoàn không?
4. Thông báo ngân hàng gửi lặp khác hai lần chuyển tiền thật ở điểm nào?
5. Đổi kỳ phí từ tháng 7 có làm thay đổi khấu trừ của sự kiện tháng 6 không?
6. Với hồ sơ bổ sung, vì sao phải xem tổng đã chi và các hồ sơ khác dùng chung hạn mức?

<details>
<summary>Gợi ý trả lời tự kiểm tra</summary>

1. Hệ số của kỳ tháng không mặc định là 1/12; năm chuyển đổi lại gồm các kỳ thuộc hai định kỳ, có thể kèm điều chỉnh được duyệt. Cần phân biệt tổng quy đổi năm đủ với lịch thực tế.
2. Dùng lịch đang có hiệu lực theo điều khoản và quyết định hợp lệ. Yêu cầu hoặc chấp thuận với ngày áp dụng tương lai không tự thay lịch trước ngày đó.
3. Không. Phải có quy tắc về thời điểm chuyển, phần phí được điều chỉnh, hoàn hoặc phân bổ. Phí không mặc nhiên chia tuyến tính theo ngày.
4. Thông báo lặp không có tiền nhận mới; hai giao dịch thực khác nhau có thể làm tăng tổng tiền thực nhận. Phải đối soát định danh giao dịch và nguồn, không chỉ so số tiền.
5. Không tự làm thay đổi. Dùng phiên bản quyền lợi tại ngày sự kiện, kiểm tra riêng hiệu lực bảo hiểm và điều kiện liên quan đến phí theo hợp đồng.
6. Để tránh trả lại phần đã trả, áp khấu trừ sai và vượt hạn mức. Chứng từ bổ sung phải được kiểm chứng, liên kết sự kiện, đối chiếu trùng và tính phần còn được chi.

</details>

## 13. Checklist nghiệm thu

- [ ] Đã xác định đúng sản phẩm chính, sản phẩm bổ sung và phiên bản quy tắc áp dụng.
- [ ] Đã phân biệt định kỳ, phương thức thanh toán, thời hạn đóng phí và chu kỳ khấu trừ chi phí.
- [ ] Đã xác minh quyền yêu cầu của bên mua hoặc người đại diện hợp lệ.
- [ ] Đã kiểm tra danh sách định kỳ được phép và điều kiện phương thức thu.
- [ ] Đã dùng đúng bảng phí hoặc hệ số cho từng cấu phần, không tự chia phí năm.
- [ ] Đã chốt thứ tự điều chỉnh và làm tròn bằng quy tắc có thể kiểm chứng.
- [ ] Đã tách ngày nhận, ngày đầy đủ hồ sơ, ngày chấp thuận và ngày hiệu lực.
- [ ] Đã kiểm tra nợ phí, khoản trả trước, tiền chưa phân bổ và lệnh thu chưa rõ kết quả.
- [ ] Đã xác định lịch cũ nào được giữ, bị thay thế hoặc cần điều chỉnh; có dấu vết liên kết.
- [ ] Đã sinh đủ kỳ mới theo ngày neo và kiểm tra ngày cuối tháng, năm nhuận khi liên quan.
- [ ] Đã tách tổng năm chuyển đổi, tổng quy đổi năm đủ và số còn phải thu tại thời điểm báo cáo.
- [ ] Đã kiểm tra báo giá, minh họa, thông báo và lệnh thu dùng cùng kết quả được duyệt.
- [ ] Đã phân biệt thông báo thanh toán lặp với giao dịch tiền thật khác nhau.
- [ ] Đã bảo toàn lịch sử quyền lợi và dùng phiên bản có hiệu lực tại ngày sự kiện.
- [ ] Đã đối chiếu hồ sơ bổ sung, yêu cầu trùng và nhiều hồ sơ dùng chung hạn mức theo sản phẩm.
- [ ] Đã ghi rõ các giả định hoặc quy tắc còn thiếu, không biến chúng thành quyết định chính thức.

## Tài liệu tham khảo

Các nguồn dưới đây được kiểm tra ngày 17/12/2026. Nguồn quản lý của Hoa Kỳ chỉ hỗ trợ khái niệm và cách so sánh, không thay thế quy định pháp luật Việt Nam hoặc điều khoản của sản phẩm đang phân tích. Biểu mẫu doanh nghiệp là ví dụ giới hạn trong phạm vi, phiên bản của chính tài liệu đó; toàn bộ bảng hệ số và tình huống tính trong bài là giả lập.

1. [New York Department of Financial Services: Consumer Life Insurance FAQ](https://www.dfs.ny.gov/faqs/consumer_faqs/life_insurance?page=1), mục lựa chọn định kỳ đóng phí. Dùng để đối chiếu các loại định kỳ và yêu cầu so sánh chi phí, không áp dụng quy định riêng của New York vào ví dụ Việt Nam.
2. [Virginia State Corporation Commission: Virginia Life Insurance Guide](https://www.scc.virginia.gov/consumers/insurance/health-insurance-consumer/tips,-guides-publications/virginia-life-insurance-guide/), phần phí và lựa chọn cách thanh toán. Dùng để tham khảo mối liên hệ giữa nhịp thu, chi phí và phương thức thanh toán.
3. [AIA Việt Nam: Phiếu yêu cầu điều chỉnh nội dung hợp đồng bảo hiểm, mẫu POS02_2026.11](https://www.aia.com.vn/content/dam/vn-wise/dich-vu/thay-doi-thong-tin-hop-dong-bao-hiem/2026/POS02-PYC-dieu-chinh-noi-dung-HDBH-2026-11.pdf), trang 1. Dùng để minh họa rằng lựa chọn định kỳ có thể kèm điều kiện về phương thức thu và thông tin bên mua bảo hiểm.
