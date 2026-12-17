# Xác định sự kiện kích hoạt, tiền điều kiện và hậu điều kiện

Một kịch bản cần có điểm bắt đầu rõ và kết quả kết thúc có thể kiểm tra. Tuy nhiên, “điều gì làm kịch bản bắt đầu”, “điều gì đã phải đúng trước đó” và “điều gì phải đúng khi kết thúc” là ba nội dung khác nhau. Nếu trộn chúng, BA có thể vô tình bỏ các đầu vào sai ra ngoài phạm vi hoặc gọi một phản hồi giao diện là thành công dù kết quả nghiệp vụ chưa được xác nhận.

Trong module BUSINESS_ANALYSIS, ba nội dung này giúp viết use case, đặc tả chức năng, BPMN, quy tắc DMN và tiêu chí nghiệm thu nhất quán. Chúng cũng giúp xác định dữ liệu cần đối soát bằng SQL và trách nhiệm ở ranh giới giữa các chức năng.

Sau bài học, bạn có thể:

- Phân biệt sự kiện kích hoạt, tiền điều kiện, kiểm tra trong luồng và hậu điều kiện.
- Viết điều kiện có đối tượng, phạm vi và thời điểm đủ rõ.
- Xác định hậu điều kiện của luồng thành công và từng kết quả không thành công.
- Tránh tự giả định khả năng phục hồi, lưu dữ liệu hoặc kết quả giao dịch khi chưa có căn cứ.
- Chuyển điều kiện thành kịch bản nghiệm thu phù hợp.

## 1. Bốn câu hỏi tạo khung cho kịch bản

| Thành phần | Câu hỏi | Ví dụ ở mức khái niệm |
|---|---|---|
| **Sự kiện kích hoạt — Trigger** | Điều gì khiến kịch bản bắt đầu? | Người đề nghị gửi phiếu tới chức năng tiếp nhận |
| **Tiền điều kiện — Precondition** | Điều gì được coi là đã đúng để kịch bản này được thực hiện? | Các điều kiện truy cập/giao tiếp đã xác nhận, nếu phạm vi yêu cầu |
| **Kiểm tra trong luồng** | Chức năng phải đánh giá điều gì sau khi bắt đầu? | Số tiền có phải số nguyên dương không? |
| **Hậu điều kiện — Postcondition** | Điều gì phải đúng khi kịch bản kết thúc với kết quả xác định? | Phiếu thiếu chứng từ được trả lại, chưa chọn cấp |

Không phải use case nào cũng cần một tiền điều kiện đặc biệt. Nếu chưa có căn cứ cho một điều kiện, không thêm vào chỉ để điền đủ mẫu. Có thể ghi “chưa xác định tiền điều kiện bổ sung; cần làm rõ theo giao tiếp/phân quyền” khi đúng trạng thái hiểu biết.

Một phát biểu được đặt ở phần nào phụ thuộc ranh giới use case. “Số tiền hợp lệ” có thể là tiền điều kiện của một hàm phân cấp chỉ nhận dữ kiện đã kiểm tra, nhưng phải là kiểm tra trong luồng của chức năng tiếp nhận chịu trách nhiệm xử lý đầu vào sai. Ranh giới và trách nhiệm phải được nêu rõ.

## 2. Sự kiện kích hoạt: xác định điều bắt đầu, không hứa điều kết thúc

Một trigger tốt nêu tác nhân hoặc nguồn, sự kiện và đối tượng liên quan. Có thể là yêu cầu từ người dùng, bản tin từ hệ thống ngoài hoặc một sự kiện thời gian được xác nhận trong phạm vi.

| Phát biểu chưa rõ | Điều cần làm rõ |
|---|---|
| Khi cần xử lý | Ai hoặc nguồn nào xác định đã đến lúc, bằng sự kiện gì? |
| Khi có phiếu | Có phiếu được tạo nháp hay đã được gửi vào chức năng? |
| Hệ thống tự chạy | Theo yêu cầu, sự kiện hoặc lịch nào; đối tượng nào được chọn? |
| Khi phiếu thành công | Đang dùng kết quả kết thúc làm khởi đầu của chức năng nào? |

### Trigger khác bước đầu tiên

Người đề nghị gửi phiếu là sự kiện kích hoạt. Chức năng kiểm tra số tiền là phản ứng bên trong sau khi nhận sự kiện. Nếu cùng ghi “kiểm tra số tiền” làm trigger, có thể che mất tác nhân và dữ liệu đầu vào.

### Sự kiện thời gian phải có quy tắc

“Sau hai giờ tự nhắc” chỉ có nghĩa khi đã xác nhận hai giờ tính từ đâu, trạng thái nào còn áp dụng, dùng thời gian trôi qua hay giờ làm việc và ai nhận nhắc. Không tự đặt một mốc thời gian chỉ để tạo trigger minh họa cho yêu cầu thật.

Một lần sự kiện đến cũng chưa tự là một ý định nghiệp vụ mới. Trong giao tiếp có gửi lại, cần định danh và quy tắc xử lý cùng yêu cầu. Bài này không tự chốt mọi hành vi gửi lại của hệ thống thật.

## 3. Tiền điều kiện: chỉ giữ những gì thật sự nằm ngoài kiểm tra của luồng

Tiền điều kiện mô tả điều kiện được giả thiết hoặc bảo đảm ở ranh giới trước khi thực hiện. Nếu nó không đúng, luồng đang mô tả không được coi là áp dụng như đã xác định. Cần có cơ chế hoặc trách nhiệm bảo đảm phù hợp, không chỉ một câu trong tài liệu.

### 3.1. Tránh tiền điều kiện loại mất ca cần xử lý

Nếu mục tiêu là tiếp nhận phiếu và xử lý tiền sai/thiếu hồ sơ, ghi “phiếu đã hợp lệ và đủ chứng từ” làm tiền điều kiện sẽ khiến các nhánh cần đặc tả biến mất.

Tương tự, “mọi nguồn luôn hoạt động” hoặc “người nhận luôn tồn tại” có thể chỉ là giả định chưa kiểm chứng. Nếu chức năng cần xử lý nguồn lỗi hoặc không có người nhận, phải làm rõ nhánh tương ứng, không đẩy ra ngoài bằng tiền điều kiện tùy ý.

### 3.2. Tiền điều kiện không thay biện pháp kiểm tra

Ghi “người dùng được phép thao tác” chưa mô tả cơ chế xác thực/phân quyền nếu đó thuộc phạm vi. Có thể tham chiếu use case hoặc điều kiện dùng chung đã được xác nhận. Không tự suy ra vai trò được truy cập từ việc họ có tên trong quy trình.

### 3.3. Phân biệt điều đã biết với giả định

| Phát biểu | Cần xem xét |
|---|---|
| Nguồn đầu vào bảo đảm kiểu dữ liệu theo giao tiếp đã được xác nhận | Có thể là điều kiện ở ranh giới, cần nguồn và cách bảo đảm |
| Màn hình chắc đã kiểm tra hết | Giả định nếu chưa kiểm tra các kênh và trách nhiệm |
| Có đủ chứng từ | Không dùng làm tiền điều kiện nếu chức năng phải phát hiện thiếu |
| Một thao tác trước đã hoàn tất | Cần định nghĩa kết quả, định danh và nguồn trạng thái |

Nếu một điều kiện được coi là đúng nhưng không có nguồn xác nhận, quản lý như giả định với tác động nếu sai và cách kiểm chứng. Không dùng thuật ngữ “tiền điều kiện” để làm giả định có vẻ chắc chắn.

## 4. Hậu điều kiện: kết quả đúng khi kết thúc mỗi nhánh

Hậu điều kiện mô tả trạng thái hoặc kết quả phải đúng sau khi một luồng cụ thể kết thúc. Có thể phân biệt:

- **Hậu điều kiện thành công:** kết quả mục tiêu của use case đã đạt trong phạm vi.
- **Hậu điều kiện của nhánh khác:** kết quả đúng khi bị chặn, trả lại hoặc chưa xác định được.
- **Bảo đảm tối thiểu nếu được thống nhất:** điều vẫn phải được giữ ở những kết quả không hoàn tất mục tiêu.

Không tự khẳng định “không mất dữ liệu”, “mọi thay đổi đều được hoàn tác” hoặc “luôn có thể gửi lại” nếu chưa được xác nhận. Đây là các nghĩa vụ cần đặc tả và kiểm chứng nếu thuộc nhu cầu, không phải điều mặc định có sẵn trong mọi use case.

### 4.1. Hậu điều kiện không chỉ là thông báo

“Hiển thị thành công” chưa nói đối tượng đã ở trạng thái nào, có tạo kết quả hay giao công việc chưa. Có thể cần bằng chứng kết quả nghiệp vụ cùng phản hồi cho tác nhân.

Ví dụ, phiếu thiếu chứng từ phải được trả lại và chưa chọn cấp. Chỉ thấy dòng chữ “vui lòng bổ sung” chưa đủ nếu phía sau vẫn đã tạo cấp giám đốc.

### 4.2. Hậu điều kiện phải khớp ranh giới

Nếu use case chỉ xác định cấp, thành công không được viết “phiếu đã được duyệt và thanh toán”. Nếu bao gồm giao, phải xác nhận thế nào là đã giao và cần bằng chứng nào. Nếu chỉ đã gửi yêu cầu cho hệ thống khác, không tự gọi kết quả bên kia là thành công.

Trong API giao hàng, nhận bản tin chưa đồng nghĩa hoàn tất nghiệp vụ giao. Trong hoàn tiền, nhận yêu cầu chưa chứng minh tiền đã chuyển. Hậu điều kiện phải dùng đúng đơn vị và trạng thái.

## 5. Tình huống giả lập: tiếp nhận và xác định cấp duyệt

### 5.1. Quy tắc bắt buộc

Dùng đúng dữ kiện:

1. **Trước tiên kiểm tra số tiền phải là số nguyên dương.** Giá trị thiếu, 0, âm hoặc có phần thập phân chưa đủ điều kiện.
2. Nếu số tiền hợp lệ nhưng **thiếu chứng từ**, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ, đủ chứng từ và **dưới 20.000.000 đồng** do trưởng bộ phận duyệt.
4. Phiếu hợp lệ, đủ chứng từ và **từ 20.000.000 đồng** do giám đốc duyệt.
5. Cần đo **thời gian chờ** và **tỷ lệ sai cấp**.

Đúng 20 triệu đồng thuộc giám đốc nếu đủ điều kiện. Phiếu 25 triệu đồng thiếu chứng từ chưa được chọn cấp. Không làm tròn ngầm giá trị không nguyên để chuyển tiếp.

Bài chưa cho danh mục chứng từ, cách sửa/gửi lại, nguồn người giữ vai trò, xác thực/phân quyền hoặc ủy quyền. Không tự thêm chúng như quyết định đã được xác nhận.

### 5.2. Ranh giới của use case mẫu

Đối tượng của mẫu là chức năng **tiếp nhận dữ kiện, kiểm tra và cung cấp kết quả xác định cấp**. Người đề nghị được giả định gửi trực tiếp trong kịch bản luyện tập. Giao người cụ thể, quyết định chấp thuận/từ chối, thanh toán và hạch toán chưa tự nằm trong mẫu.

Bảng khung:

| Thành phần | Mô tả |
|---|---|
| Mã/tên | UC-01 — Tiếp nhận phiếu và xác định kết quả chuyển tiếp |
| Tác nhân chính | Người đề nghị theo giả định gửi trực tiếp |
| Mục tiêu | Biết phiếu chưa đạt điều kiện nào hoặc cấp duyệt được xác định khi đủ điều kiện |
| Trigger | Chức năng nhận yêu cầu gửi phiếu cùng dữ kiện theo giao tiếp được xác nhận |
| Tiền điều kiện bổ sung | Chưa được đề bài cung cấp; các điều kiện truy cập/giao tiếp nếu có phải xác nhận theo phạm vi |
| Kiểm tra trong luồng | Tiền nguyên dương trước, chứng từ sau, chọn cấp cuối |
| Kết thúc thành công | Phiếu hợp lệ, đủ chứng từ có kết quả cấp đúng theo ngưỡng |
| Kết thúc nhánh khác | Tiền sai chưa chuyển duyệt; hoặc thiếu chứng từ được trả lại trước chọn cấp |

Không cần lặp việc đã nhận yêu cầu như một tiền điều kiện độc lập nếu đó chính là trigger. Quan trọng là mô tả sự kiện và trách nhiệm đủ rõ, không tạo một quy ước tên gọi gây hiểu khác.

### 5.3. Luồng và hậu điều kiện theo nhánh

| Điểm kết thúc | Điều kiện xác định | Hậu điều kiện trong phạm vi mẫu |
|---|---|---|
| E1 — Tiền không hợp lệ | Giá trị không phải số nguyên dương | Không có kết quả chọn cấp từ giá trị sai; phiếu chưa chuyển duyệt. Cách phản hồi/sửa cần xác nhận nếu đi vào triển khai |
| E2 — Cần bổ sung | Tiền hợp lệ nhưng thiếu chứng từ | Phiếu được trả lại để bổ sung; chưa chọn cấp |
| E3 — Cấp trưởng bộ phận | Tiền hợp lệ, chứng từ đủ, dưới 20.000.000 | Kết quả cấp là trưởng bộ phận; chưa tự có nghĩa đã giao người cụ thể hoặc đã duyệt |
| E4 — Cấp giám đốc | Tiền hợp lệ, chứng từ đủ, từ 20.000.000 | Kết quả cấp là giám đốc; gồm đúng ngưỡng |

Kết quả E1/E2 có thể là hành vi đúng của use case dù không đạt mục tiêu chuyển phiếu tới bước duyệt. Không nên gọi chúng là “hệ thống thất bại” chỉ vì phiếu không được đi tiếp. Ngược lại, một lỗi kỹ thuật chưa xác định kết quả là loại tình huống khác cần đặc tả riêng nếu thuộc phạm vi.

### 5.4. Trạng thái chưa biết không tự là thiếu

Bài cho sẵn đủ/thiếu chứng từ trong các ca luyện tập. Nếu hệ thống thật chưa xác định được do thiếu danh mục hoặc nguồn lỗi, cần quyết định trạng thái và trách nhiệm. Không tự gộp “chưa biết” thành “đủ” hoặc “thiếu”, vì chúng có thể cần hành vi khác.

Tương tự, không có dữ liệu người nhận khác với đã xác nhận không có ai phù hợp. Những trường hợp này cần nguồn và quy tắc xử lý trước khi đặc tả hoàn chỉnh phần giao.

## 6. Viết điều kiện có thể kiểm tra

### 6.1. Dùng đối tượng, giá trị và phạm vi rõ

| Phát biểu chưa rõ | Hướng viết/việc cần làm rõ |
|---|---|
| “Phiếu đã xử lý” | Xử lý đến bước nào, kết quả nào và nguồn nào xác nhận? |
| “Dữ liệu chuẩn” | Trường nào, đơn vị, kiểu, phạm vi và điều kiện thiếu là gì? |
| “Người dùng sẵn sàng” | Vai trò nào, quyền hoặc điều kiện nào đã được xác nhận? |
| “Thành công” | Đối tượng có trạng thái/kết quả gì, đâu là bằng chứng? |
| “Không thay đổi gì khi lỗi” | Thay đổi nào, lỗi nào, có nghĩa vụ hoàn tác được xác nhận không? |

Không cần đưa mọi chi tiết vật lý vào điều kiện. Có thể tham chiếu một nguồn chung rõ, nhưng người đọc phải xác định được đúng nghĩa trong cùng phiên bản.

### 6.2. Tiêu chí nghiệm thu dựa trên khung

```text
Cho trước: dữ kiện và trạng thái cần thiết để thử nhánh
Khi: sự kiện kích hoạt hoặc hành vi được thực hiện
Thì: kết quả và ràng buộc hậu điều kiện phải quan sát được
```

Ví dụ:

```text
Cho trước: phiếu có số tiền 25.000.000 đồng và thiếu chứng từ
Khi: chức năng tiếp nhận kiểm tra điều kiện
Thì: phiếu được trả lại bổ sung và chưa có cấp duyệt được chọn
```

“Cho trước” trong một ca kiểm tra không luôn đồng nghĩa tiền điều kiện của toàn use case. Ca cần cung cấp dữ liệu không hợp lệ để thử nhánh kiểm tra; điều đó không có nghĩa toàn chức năng chỉ được khởi động với dữ liệu đó.

## 7. Quan hệ với giao tiếp và phép đo

Khi một chức năng kết thúc bằng đầu ra cho chức năng khác, làm rõ đầu ra, định danh và trạng thái nào bên nhận có thể dựa vào. “Đã gửi” không tự bảo đảm “bên nhận đã thực hiện”. Nếu cần xác nhận, phải đặc tả phản hồi hoặc cách đối soát theo phạm vi.

Với hai chỉ số phiếu chi, dùng định nghĩa làm việc:

- **Thời gian chờ lượt giao đầu tiên:** thời điểm người được giao bắt đầu xử lý trừ thời điểm giao lượt đó, tính theo thời gian trôi qua. Lượt chưa bắt đầu báo riêng tuổi chờ tại thời điểm quan sát.
- **Tỷ lệ sai cấp khi giao lần đầu:** số phiếu hợp lệ, đủ chứng từ có cấp giao đầu tiên khác cấp chuẩn, chia tổng số phiếu hợp lệ, đủ chứng từ đã giao lần đầu trong cùng tập đo, nhân 100%.

Phiếu sai tiền hoặc thiếu chứng từ chưa giao không thuộc mẫu số sai cấp. Mẫu số bằng 0 thì báo chưa có dữ liệu để tính. Một phiếu tính một lần; giao lại/bản ghi trùng không tự tạo phiếu mới.

Use case mẫu chỉ xác định cấp, nên chưa tự cung cấp hai mốc giao và bắt đầu. Cần nguồn/giao tiếp từ phần liên quan hoặc một quyết định mở phạm vi. Không gọi “cấp đã chọn” là “đã giao” chỉ để có mốc đo. Không dùng thời điểm hoàn tất thay mốc bắt đầu rồi giữ cùng tên chờ.

SQL hỗ trợ đối soát khi ý nghĩa, khóa, thời điểm và phạm vi đã được xác nhận. Không giải quyết được việc một hậu điều kiện chưa được định nghĩa rõ chỉ bằng chọn một trường có tên gần giống.

## 8. Thực hành: sửa khung use case sai điều kiện

### Đề bài

Dùng UC-01 và dữ kiện ở phần 5. Nhóm viết bản nháp:

| Mục | Nội dung nháp |
|---|---|
| T1 — Trigger | Khi hệ thống đã chọn được người duyệt |
| P1 — Tiền điều kiện | Phiếu có số tiền hợp lệ, đủ chứng từ và mọi nguồn luôn hoạt động |
| P2 — Tiền điều kiện | Người đề nghị đã được cho phép làm mọi thao tác; chưa có nguồn phân quyền |
| H1 — Hậu điều kiện | Màn hình hiện chữ thành công, phiếu đã được duyệt và thanh toán |
| H2 — Khi thiếu chứng từ | Chọn giám đốc trước rồi trả lại bổ sung |
| H3 — Khi tiền có phần thập phân | Làm tròn rồi coi là hợp lệ |
| H4 — Khi bất kỳ lỗi nào | Mọi dữ liệu tự hoàn tác, không cần ghi thêm yêu cầu |
| M1 — Đo chờ | Dùng thời điểm chọn cấp làm thời điểm giao và lúc kết thúc duyệt làm lúc bắt đầu |

Chưa có quyết định phạm vi thanh toán, cơ chế hoàn tác, quyền truy cập, nguồn người nhận hoặc hành vi lỗi kỹ thuật. Các ca kiểm tra:

| Ca | Tiền, đồng | Chứng từ |
|---|---:|---|
| C1 | 0 | Đủ |
| C2 | 19.999.999 | Đủ |
| C3 | 20.000.000 | Đủ |
| C4 | 25.000.000 | Thiếu |
| C5 | 20.000.000,5 | Đủ |

Dấu phẩy ở C5 là dấu thập phân.

Hãy thực hiện:

1. Chỉ ra lỗi của từng mục và phân biệt sai quy tắc với giả định/đề xuất chưa có căn cứ.
2. Viết lại trigger, cách ghi tiền điều kiện và các hậu điều kiện theo bốn điểm kết thúc.
3. Xác định kết quả C1–C5, kèm điều chưa được phép xảy ra.
4. Nêu ít nhất bốn câu hỏi phải xác nhận nếu mở phạm vi sang giao người cụ thể hoặc xử lý lỗi kỹ thuật.
5. Giải thích vì sao “cho trước tiền không hợp lệ” trong ca kiểm tra không cần trở thành tiền điều kiện chung.
6. Viết cách báo giới hạn khả năng đo của UC-01.

### Tự đối chiếu: lỗi bản nháp

T1 dùng một kết quả bên trong/cuối chức năng làm sự kiện bắt đầu, bỏ mất yêu cầu gửi. P1 loại các nhánh kiểm tra cần có và biến nguồn luôn hoạt động thành bảo đảm chưa được chứng minh. P2 tự tạo quyền truy cập chưa có căn cứ.

H1 chỉ có thông báo và vượt ranh giới từ xác định cấp sang đã duyệt/thanh toán. H2 trái điều kiện chứng từ trước chọn cấp. H3 trái số nguyên dương. H4 tự mặc định nghĩa vụ hoàn tác cho mọi lỗi, chưa có hành vi và bằng chứng. M1 gộp các sự kiện khác nghĩa để tạo số chờ, làm sai chỉ số.

Không chỉ chuyển H2/H3 sang phần “ngoại lệ” là đủ: nội dung vẫn sai quy tắc. Không chỉ đổi P1 thành từ “giả định” rồi bỏ kiểm tra tiền; chức năng tiếp nhận đã có trách nhiệm kiểm tra trong dữ kiện.

### Tự đối chiếu: khung và ca

Trigger phù hợp là nhận yêu cầu gửi phiếu cùng dữ kiện theo giao tiếp được xác nhận. Không có căn cứ đặt tiền hợp lệ/đủ hồ sơ làm tiền điều kiện của use case tiếp nhận. Các điều kiện truy cập/giao tiếp chưa được cho phải làm rõ theo phạm vi.

Hậu điều kiện E1–E4 ở phần 5 là một phương án viết lại. Chúng giữ kết quả riêng, không hứa đã giao, đã duyệt hoặc thanh toán khi chức năng chỉ xác định cấp.

| Ca | Kết quả đúng và giới hạn |
|---|---|
| C1 | Chưa chuyển duyệt vì 0 không nguyên dương; chưa chọn cấp |
| C2 | Cấp trưởng bộ phận; chưa tự có nghĩa đã giao người hoặc đã quyết định duyệt |
| C3 | Cấp giám đốc; bao gồm đúng ngưỡng, chưa tự có nghĩa đã thanh toán |
| C4 | Trả lại bổ sung; chưa chọn giám đốc |
| C5 | Không hợp lệ do không nguyên; chưa chuyển duyệt và không làm tròn ngầm |

Trong ca kiểm tra, dữ liệu “cho trước” là cách chọn tình huống để thử hành vi. Toàn use case vẫn phải tiếp nhận và kiểm tra nhiều loại đầu vào; không bị giới hạn vào một ca.

### Tự đối chiếu: câu hỏi và phép đo

Các câu hỏi có thể là:

- Nguồn người giữ vai trò là gì, hiệu lực và phạm vi bộ phận ra sao?
- Không có/nhiều người nhận phù hợp hoặc nguồn không phản hồi thì ai xử lý và kết quả nào đúng?
- Bằng chứng nào xác nhận đã giao, thay vì chỉ đã gửi yêu cầu giao?
- Nếu một phần kết quả đã ghi rồi bước sau chưa hoàn tất, cần giữ, thử lại hoặc đối soát thế nào theo quyết định có thẩm quyền?
- Có quyền hoặc kênh truy cập nào phải đáp ứng trước, được nguồn nào xác nhận?
- Dữ liệu sự kiện nào cần lưu để kiểm tra kết quả và tránh nhận nhầm khi gửi lại?

Không tự điền đáp án kỹ thuật/nghiệp vụ chỉ vì câu hỏi quan trọng. Làm rõ với vai trò phù hợp và ghi tác động lên phần được phép làm tiếp.

Một cách báo giới hạn là: “UC-01 xác định kết quả kiểm tra và cấp chuẩn, chưa bao gồm sự kiện giao/bắt đầu. Chưa thể tính hai chỉ số chỉ từ đầu ra cấp; cần xác nhận nguồn thực tế của cấp giao đầu, mốc giao và mốc bắt đầu. Phần thiếu được đưa vào phụ thuộc dữ liệu hoặc đề nghị phạm vi theo quyết định tiếp theo.”

## 9. Kiểm tra trước khi hoàn thiện kịch bản

- Trigger có tác nhân/nguồn, sự kiện và đối tượng rõ không?
- Tiền điều kiện có nguồn hoặc cách bảo đảm, tránh là giả định im lặng không?
- Các kiểm tra mà chức năng phải làm có bị đẩy ra ngoài bằng tiền điều kiện không?
- Hậu điều kiện có đúng cho từng kết quả, gồm chặn/trả lại không?
- Có đang dùng thông báo thay kết quả nghiệp vụ hoặc vượt ranh giới không?
- Những bảo đảm về lưu, hoàn tác, thử lại và dữ liệu có căn cứ chưa?
- Kết quả ở ranh giới giao tiếp có phân biệt gửi, nhận và xử lý thành công không?
- Ca nghiệm thu và phép đo có dùng cùng trạng thái/mốc/định danh không?

Trigger, tiền điều kiện và hậu điều kiện rõ giúp người đọc biết khi nào kịch bản áp dụng và phải kết thúc ở kết quả nào. Khi các điều kiện được liên kết với trách nhiệm, quy tắc và bằng chứng, luồng chính cùng các nhánh có thể được viết và kiểm chứng nhất quán.