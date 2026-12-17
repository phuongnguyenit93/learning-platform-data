# Lựa chọn Scrum, Kanban hoặc cách làm phù hợp với dòng công việc

> **Trọng tâm bài học:** Chọn Scrum, Kanban hoặc cách kết hợp dựa trên dòng nhu cầu, mục tiêu sản phẩm và điểm nghẽn thực tế của đội. **Nguyên tắc cốt lõi:** Làm rõ quyền ưu tiên, giới hạn việc đang làm và cách kiểm chứng kết quả trước khi kỳ vọng một phương pháp hay công cụ sẽ cải thiện hiệu quả.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân tích dòng yêu cầu để phân biệt bất định về giải pháp, biến động đầu vào và ưu tiên thiếu kỷ luật.
- So sánh Scrum với Kanban theo mục tiêu phối hợp, cơ chế chọn việc và điều kiện áp dụng.
- Thiết kế thỏa thuận làm việc gồm quyền quyết định, ranh giới đo, giới hạn WIP và chính sách ngoại lệ.
- Tính throughput, xác định WIP và diễn giải cycle time mà không biến số trung bình thành cam kết cho từng việc.
- Lập thử nghiệm cách làm có dữ liệu nền, chỉ số chất lượng, kết quả sản phẩm và điều kiện điều chỉnh.

## 1. Bắt đầu từ công việc và giá trị, không bắt đầu từ tên phương pháp

Một Product Manager cần giúp đội phát triển biến vấn đề của người dùng thành thay đổi có ích trên sản phẩm. Việc chọn Scrum, Kanban hay một cách phối hợp khác chỉ có ý nghĩa nếu nó giúp đội kiểm chứng giả thuyết, ưu tiên đúng việc, giao giá trị và học từ kết quả nhanh hơn.

Một đội có thể tổ chức đầy đủ cuộc họp Scrum nhưng vẫn liên tục đổi mục tiêu, nhận việc vượt năng lực và chỉ đo số tính năng đã xong. Một đội khác có bảng Kanban rất đẹp nhưng không giới hạn việc đang làm, nên mọi hạng mục đều khởi động mà ít hạng mục hoàn thành. Trong cả hai trường hợp, tên phương pháp không giải quyết được vấn đề vận hành.

Bài học này dùng ba câu hỏi làm điểm tựa:

1. **Dòng việc đi vào như thế nào?** Có thể sắp xếp trước, đến bất chợt, hay kết hợp cả hai?
2. **Đội cần phối hợp quanh điều gì?** Một mục tiêu sản phẩm ngắn hạn, nhiều yêu cầu độc lập, hay các mốc phụ thuộc bên ngoài?
3. **Điều gì đang cản trở giá trị đến tay người dùng?** Chờ quyết định, quá nhiều việc dở dang, chất lượng, phụ thuộc hay lựa chọn sai vấn đề?

Kết quả mong đợi không phải là chọn được một nhãn đúng mãi mãi. Đó là một thỏa thuận làm việc có thể giải thích, có giới hạn rõ ràng và có dữ liệu để điều chỉnh.

## 2. Chẩn đoán dòng công việc trước khi lựa chọn

### 2.1. Lần theo một hạng mục từ nhu cầu đến kết quả

Hãy lấy vài hạng mục đã hoàn tất và vẽ lại hành trình thực tế, thay vì chỉ liệt kê các bước trong quy trình chính thức:

```mermaid
flowchart TD
    A["Tín hiệu từ người dùng"] --> B["Làm rõ vấn đề và bằng chứng"]
    B --> C["Chọn giả thuyết cần kiểm chứng"]
    C --> D["Ưu tiên và làm rõ phạm vi"]
    D --> E["Thiết kế và phát triển"]
    E --> F["Kiểm tra chất lượng"]
    F --> G["Phát hành"]
    G --> H["Quan sát sử dụng"]
    H --> I{"Đủ bằng chứng để quyết định?"}
    I -->|Chưa đủ| B
    I -->|Có| J["Giữ, điều chỉnh hoặc dừng giả thuyết"]
    F -->|Phát hiện sai giả định| C
```

Đây không nhất thiết là chuỗi bàn giao một chiều. Thiết kế có thể chỉ ra giả định cần nghiên cứu thêm; kiểm tra có thể làm thay đổi cách triển khai; dữ liệu sau phát hành có thể khiến đội dừng tính năng thay vì mở rộng nó.

Cần phân biệt ít nhất hai ranh giới:

- **Ranh giới phân phối:** bắt đầu thực hiện một thay đổi đến khi thay đổi đạt điều kiện hoàn tất đã định nghĩa.
- **Ranh giới học hỏi:** bắt đầu theo đuổi một giả thuyết đến khi có đủ bằng chứng cho một quyết định sản phẩm.

Một tính năng đã triển khai không đồng nghĩa với giả thuyết giá trị đã được xác nhận. Khi chọn cách làm, PM cần bảo vệ cả hai dòng này, không chỉ tối ưu tốc độ viết mã.

### 2.2. Thu thập bằng chứng thay vì hỏi sở thích

| Khía cạnh | Câu hỏi cần trả lời | Dấu hiệu đáng chú ý |
|---|---|---|
| Nhu cầu đến | Bao nhiêu việc được biết trước? Bao nhiêu việc xuất hiện giữa chừng? | Đội thường xuyên bỏ việc đã bắt đầu để nhận yêu cầu mới |
| Mức khẩn cấp | Việc nào thực sự không thể đợi đến lần chọn việc tiếp theo? | Mọi yêu cầu đều được gắn nhãn “gấp” |
| Mục tiêu chung | Các hạng mục có cùng phục vụ một kết quả ngắn hạn không? | Mỗi người làm một yêu cầu từ một bên liên quan khác nhau |
| Độ lớn công việc | Có thể chia thành lát cắt nhỏ, kiểm tra độc lập không? | Một thẻ kéo dài nhiều tuần và che giấu nhiều việc chưa rõ |
| Điểm chờ | Hạng mục thường nằm chờ ở đâu, trong bao lâu? | Nhiều việc xong phát triển nhưng chờ kiểm tra hoặc phê duyệt |
| Phụ thuộc | Cần ai bên ngoài đội để hoàn thành? | Mục tiêu liên tục trượt do chờ đội khác hoặc nhà cung cấp |
| Khả năng phát hành | Có thể đưa thay đổi ra khi sẵn sàng không? | Tồn kho thay đổi đã hoàn tất nhưng chưa phát hành |
| Quyền quyết định | Ai chọn thứ tự và ai có quyền thay đổi nó? | Thành viên nhận việc trực tiếp từ nhiều người quản lý |

Dữ liệu lịch sử không cần hoàn hảo mới có ích. Có thể bắt đầu bằng một mẫu các hạng mục gần đây, ghi ngày bắt đầu, ngày hoàn tất, các lần bị chặn và lý do đổi ưu tiên. Nếu chưa có dữ liệu, quan sát một khoảng ngắn trước khi đưa ra cam kết cứng.

## 3. Scrum: tạo nhịp kiểm tra và thích nghi quanh mục tiêu

### 3.1. Scrum hữu ích khi nào?

Scrum là một khung làm việc để một đội cùng giải quyết vấn đề phức tạp thông qua các vòng ngắn gọi là Sprint. Sprint kéo dài tối đa một tháng. Mục tiêu là thường xuyên tạo ra phần gia tăng sản phẩm có thể sử dụng, kiểm tra điều vừa học được và điều chỉnh hướng đi.

Scrum thường là lựa chọn hợp lý khi:

- Có một sản phẩm và một hướng ưu tiên đủ rõ để đội tập trung.
- Đội có thể xây dựng một Sprint Goal có ý nghĩa, thay vì chỉ gom danh sách việc rời rạc.
- Cần nhịp phối hợp ngắn, đều đặn giữa sản phẩm, thiết kế và phát triển.
- Có thể giữ sự tập trung tương đối trong Sprint, dù chi tiết triển khai vẫn được khám phá dần.
- Đội có khả năng cùng đưa công việc đến trạng thái hoàn tất, thay vì chỉ bàn giao qua nhiều phòng ban.

Điều này không có nghĩa Scrum chỉ dùng cho công việc dễ dự đoán. Ngược lại, đội có thể chưa biết giải pháp nào sẽ hiệu quả. Sprint tạo một khoảng tập trung để tiến tới mục tiêu và nhận phản hồi, không phải để giả vờ biết trước mọi chi tiết.

### 3.2. Ba trách nhiệm cần được phân biệt

| Trách nhiệm trong Scrum | Trọng tâm | Điểm PM cần hiểu |
|---|---|---|
| Product Owner | Tối đa hóa giá trị sản phẩm và quản lý Product Backlog hiệu quả | Cần một nơi chịu trách nhiệm rõ ràng về mục tiêu và thứ tự ưu tiên |
| Developers | Tạo ra phần gia tăng sản phẩm có thể sử dụng trong mỗi Sprint | Đội quyết định cách thực hiện, tổ chức công việc và duy trì chất lượng |
| Scrum Master | Giúp thiết lập Scrum và nâng cao hiệu quả của Scrum Team | Không chỉ là người đặt lịch họp hoặc ghi biên bản |

Chức danh Product Manager không tự động đồng nghĩa với Product Owner. Một người có thể đảm nhiệm cả hai, hoặc tổ chức có thể tách chúng. Trong trường hợp tách vai trò, phải làm rõ ai có quyết định cuối cùng về Product Backlog, PM cung cấp định hướng và bằng chứng thế nào, và bất đồng được giải quyết ra sao. Hai danh sách ưu tiên cạnh tranh nhau sẽ làm suy yếu cả cách làm tốt nhất.

### 3.3. Mục tiêu, công việc và chất lượng

Ba cặp khái niệm cần nắm:

- **Product Backlog và Product Goal:** danh sách công việc được sắp xếp phục vụ một mục tiêu sản phẩm; không phải mọi yêu cầu được gửi đến đều mặc nhiên phải thực hiện.
- **Sprint Backlog và Sprint Goal:** mục tiêu của Sprint, các hạng mục được chọn và kế hoạch thực hiện do Developers quản lý. Sprint Goal giải thích vì sao nhóm công việc này đáng làm cùng nhau.
- **Increment và Definition of Done:** phần gia tăng có thể sử dụng phải đạt chuẩn hoàn tất chung. Việc “lập trình xong” nhưng chưa tích hợp, chưa kiểm tra hoặc chưa đạt chuẩn chất lượng không nên được mô tả như giá trị đã sẵn sàng.

**Ví dụ về Sprint Goal:** “Giúp người dùng mới hoàn tất đơn hàng thử đầu tiên mà không cần nhân viên hỗ trợ.” Đội có thể chọn cải thiện bước nhập địa chỉ, thông báo lỗi và hướng dẫn đầu tiên. Nếu phát hiện thông báo lỗi là nút thắt chính, đội có thể thương lượng lại chi tiết phạm vi với Product Owner mà vẫn hướng tới cùng mục tiêu.

Ngược lại, “hoàn thành 12 thẻ” chỉ là mục tiêu đầu ra. Nó không cho biết đội đang giải quyết vấn đề gì hoặc có thể đánh đổi hạng mục nào khi học được điều mới.

### 3.4. Các sự kiện hỗ trợ quyết định gì?

| Sự kiện | Quyết định hoặc sự thích nghi cần tạo ra |
|---|---|
| Sprint Planning | Vì sao Sprint này có giá trị, có thể làm gì và kế hoạch thực hiện ban đầu là gì |
| Daily Scrum | Developers kiểm tra tiến độ tới Sprint Goal và điều chỉnh kế hoạch cho ngày làm việc tiếp theo |
| Sprint Review | Cùng các bên liên quan xem kết quả và thay đổi trong bối cảnh sản phẩm để điều chỉnh việc tiếp theo |
| Sprint Retrospective | Chọn cách cải thiện chất lượng và hiệu quả làm việc của đội |

Sprint là khung chứa các sự kiện trên. Làm rõ Product Backlog là hoạt động diễn ra khi cần, không phải một sự kiện Scrum riêng bắt buộc phải tổ chức theo một mẫu họp cố định.

Một số giới hạn quan trọng:

- Daily Scrum không nên biến thành buổi từng người báo cáo cho PM.
- Sprint Review không phải cổng nghiệm thu duy nhất và không cần đợi đến cuối Sprint mới hỏi phản hồi.
- Không nhất thiết phải chờ kết thúc Sprint mới phát hành; sản phẩm có thể được đưa ra khi đáp ứng điều kiện cần thiết.
- Scrum không bắt buộc dùng story point hay một công cụ quản lý cụ thể.
- Sprint không phải hợp đồng đóng băng mọi yêu cầu. Phạm vi có thể được làm rõ và thương lượng lại khi có thông tin mới, nhưng không đưa vào thay đổi làm nguy hại Sprint Goal hoặc hạ chuẩn chất lượng để giữ số lượng hạng mục.

## 4. Kanban: quản lý và cải thiện dòng chảy công việc

### 4.1. Kanban không chỉ là các cột trạng thái

Kanban tập trung vào việc làm rõ dòng công việc, kiểm soát công việc đang làm và cải thiện khả năng đưa việc đến hoàn tất. Nó có thể được áp dụng lên cách làm đang có, kể cả khi đội vẫn sử dụng Scrum.

Kanban thường đáng cân nhắc khi:

- Nhu cầu đến liên tục và không phải lúc nào cũng quy về một mục tiêu ngắn hạn chung.
- Các yêu cầu độc lập có thể được chọn tiếp khi đội có năng lực trống.
- Công việc có nhiều thời gian chờ hoặc bị tắc ở một số bước.
- Đội cần nhìn rõ mức phục vụ đối với từng loại yêu cầu.
- Việc gom tất cả công việc vào một nhịp bắt đầu và kết thúc cố định tạo nhiều chi phí mà ít cải thiện quyết định.

Kanban cũng dùng được cho phát triển tính năng được lên kế hoạch. Đây không phải phương pháp chỉ dành cho hỗ trợ hoặc công việc “không có kế hoạch”. Nó đòi hỏi kỷ luật ưu tiên và giới hạn nhận việc, chứ không phải ai rảnh thì lấy bất kỳ việc nào mình thích.

### 4.2. Xác định rõ dòng công việc

Một thiết kế tối thiểu cần làm rõ:

1. Hạng mục công việc là gì và có thể chia nhỏ đến mức nào.
2. Các trạng thái mà hạng mục đi qua.
3. Điểm bắt đầu và điểm kết thúc dùng để đo thời gian.
4. Giới hạn công việc đang làm, gọi là **WIP**: Work in Progress.
5. Điều kiện chuyển bước, chính sách nhận việc, xử lý chặn và xử lý khẩn cấp.

Để hoàn chỉnh định nghĩa dòng công việc theo [The Kanban Guide](https://kanbanguides.org/the-kanban-guide/2025.5/), cần thêm **kỳ vọng mức phục vụ (SLE)**: một khoảng thời gian đi kèm xác suất hoàn tất. Dùng dữ liệu cycle time lịch sử để thiết lập; khi chưa có dữ liệu, ghi rõ ước lượng tạm và cập nhật khi có mẫu phù hợp. SLE là dự báo để nhận biết rủi ro tuổi việc, không phải hạn giao chắc chắn cho từng thẻ.

Ví dụ với một đội phát triển sản phẩm:

```text
Chờ chọn
   ↓ kéo việc khi có chỗ trống
Đang phát triển [WIP ≤ 3]
   ↓
Rà soát và kiểm tra [WIP ≤ 2]
   ↓
Hoàn tất
```

Trong ví dụ này, điểm bắt đầu được đặt khi hạng mục vào “Đang phát triển”; điểm kết thúc là khi thỏa mãn định nghĩa “Hoàn tất”. Tổng WIP của hai trạng thái ở giữa không được vượt quá 5. Đây là giới hạn minh họa để bắt đầu thử nghiệm, không phải con số chuẩn cho mọi đội.

Nếu “Hoàn tất” chỉ có nghĩa là sẵn sàng phát hành, đội phải theo dõi riêng thời gian chờ phát hành. Nếu mục tiêu là giảm thời gian đến tay người dùng, chọn ranh giới kết thúc ở “đã phát hành” có thể phù hợp hơn. Không được đổi ranh giới giữa chừng rồi so sánh hai tập số liệu như thể cùng một thước đo.

### 4.3. Dùng giới hạn WIP để tạo hành vi mới

WIP là toàn bộ hạng mục đã bắt đầu nhưng chưa hoàn tất trong ranh giới đang xét, bao gồm cả hạng mục bị chặn hoặc đang chờ. Chuyển một thẻ sang vùng “Blocked” không tự làm biến mất công việc dở dang.

Giả sử cột kiểm tra đã đủ hai hạng mục và còn hai hạng mục phát triển sắp xong. Phản ứng theo tư duy dòng chảy là:

- Tạm ngừng kéo thêm việc mới vào phát triển.
- Xem đội có thể cùng kiểm tra, sửa lỗi, làm rõ điều kiện chấp nhận hoặc tháo gỡ phụ thuộc không.
- Tìm nguyên nhân hàng chờ lặp lại, thay vì chỉ tăng giới hạn để bảng trông bớt đỏ.

Giới hạn WIP không phải công cụ để mọi người bận 100% thời gian. Đôi khi một người dành thời gian giúp hoàn tất công việc của người khác tạo giá trị hơn việc khởi động thêm một tính năng.

### 4.4. Viết chính sách đủ rõ để ra quyết định

Một chính sách vận hành có thể gồm:

| Tình huống | Chính sách minh họa |
|---|---|
| Chọn việc mới | Chỉ kéo từ danh sách đã sắp thứ tự khi trạng thái tiếp nhận còn chỗ; ưu tiên hạng mục trên cùng đáp ứng điều kiện bắt đầu |
| Chuyển sang kiểm tra | Có tiêu chí chấp nhận, thay đổi đã tích hợp và thông tin đủ để kiểm tra |
| Có hạng mục bị chặn | Ghi nguyên nhân, thời điểm bắt đầu bị chặn, người theo dõi và mốc kiểm tra lại; hạng mục vẫn tính vào WIP |
| Yêu cầu khẩn cấp | Chỉ xử lý theo luồng khẩn cấp khi thỏa điều kiện tác động đã thống nhất; nêu rõ việc nào bị trì hoãn |
| Vượt giới hạn | Không âm thầm thêm thẻ; nếu cần ngoại lệ phải ghi lý do, người quyết định và thời điểm rà soát |
| Hoàn tất | Đạt chuẩn chất lượng chung và điều kiện chấp nhận của hạng mục; ranh giới phát hành được ghi rõ |

Luồng khẩn cấp nên có giới hạn rất thấp, chẳng hạn tối đa một hạng mục tại một thời điểm trong thử nghiệm. Hạng mục khẩn cấp vẫn tính vào tổng WIP. Nếu buộc phải vượt giới hạn để xử lý sự cố nghiêm trọng, đó là ngoại lệ công khai, không phải lối đi tắt thường trực cho mọi bên liên quan.

## 5. So sánh để chọn, không để tạo cuộc thi phương pháp

| Tiêu chí | Scrum | Kanban | Hàm ý lựa chọn |
|---|---|---|---|
| Trục phối hợp | Mục tiêu và nhịp Sprint | Dòng công việc, năng lực và chính sách kéo | Chọn thứ đội cần ổn định trước: hướng tập trung hay dòng phục vụ |
| Chọn công việc | Chọn công việc cho Sprint và thích nghi trong Sprint | Bổ sung khi có năng lực theo chính sách | Xem nhu cầu có thể chờ đến nhịp chọn việc đến mức nào |
| Thay đổi ưu tiên | Bảo vệ Sprint Goal; thương lượng chi tiết phạm vi | Sắp lại việc chưa bắt đầu; quản lý tác động nếu đổi việc đang làm | Không cách nào làm việc đổi ưu tiên liên tục trở nên miễn phí |
| Trách nhiệm | Có các trách nhiệm được định nghĩa trong khung Scrum | Cần trách nhiệm rõ nhưng không quy định một bộ chức danh tương đương | Đừng dùng tên vai trò để che mờ quyền quyết định thật |
| Nhịp phản hồi | Có các sự kiện kiểm tra và thích nghi theo Sprint | Thiết kế nhịp xem xét phù hợp dòng việc | Kanban không có nghĩa là bỏ mọi cuộc họp |
| Kiểm soát quá tải | Scrum không tự đặt giới hạn WIP cụ thể cho các bước | Giới hạn WIP là cơ chế quan trọng của hệ thống kéo | Có thể bổ sung thực hành dòng chảy cho đội Scrum |
| Thời điểm phát hành | Không bắt buộc chỉ phát hành cuối Sprint | Không bắt buộc phát hành ngay từng thẻ | Năng lực kỹ thuật và ràng buộc sản phẩm vẫn quyết định |
| Đo lường | Có thể dùng chỉ số dòng chảy và kết quả sản phẩm | Dùng chỉ số dòng chảy cùng kết quả sản phẩm | Không lấy số cuộc họp hay số thẻ làm bằng chứng duy nhất |

Không nên suy luận “nhiều thay đổi thì Kanban, ít thay đổi thì Scrum” một cách máy móc. Cần phân biệt:

- **Bất định về giải pháp:** chưa biết cách giải quyết vấn đề nào hiệu quả. Cả hai cách đều có thể hỗ trợ thử nghiệm và phản hồi.
- **Biến động của yêu cầu đầu vào:** liên tục có việc phải phản ứng ngay. Điều này ảnh hưởng mạnh đến khả năng giữ một Sprint Goal.
- **Ưu tiên thiếu kỷ luật:** ai gây sức ép mạnh hơn được chen việc trước. Đổi sang Kanban mà không sửa quyền quyết định và chính sách tiếp nhận sẽ không giải quyết được nguyên nhân này.

## 6. Một quy trình ra quyết định thực dụng cho PM

### Bước 1: Nêu vấn đề vận hành cần cải thiện

Viết một phát biểu có thể quan sát: “Yêu cầu thường mất nhiều thời gian từ lúc bắt đầu đến khi tới tay người dùng vì hàng chờ kiểm tra tăng và đội liên tục mở việc mới.” Tránh phát biểu vòng tròn như “đội chưa Agile nên cần Scrum”.

Đồng thời giữ mục tiêu sản phẩm bên cạnh mục tiêu vận hành. Giao tính năng nhanh hơn chỉ đáng giá nếu đó là tính năng giải quyết đúng vấn đề hoặc giúp kiểm chứng điều quan trọng.

### Bước 2: Chọn nguyên tắc phối hợp chủ đạo

- Nếu đội có thể tập trung quanh một mục tiêu ngắn hạn và cần nhịp kiểm tra chung, cân nhắc Scrum.
- Nếu công việc đến liên tục, độc lập và vấn đề lớn là hàng chờ, cân nhắc Kanban.
- Nếu có cả hai loại công việc, trước tiên xác định tỷ trọng, mức khẩn cấp và năng lực cần bảo vệ; đừng vội tổ chức hai hệ thống mà cùng tranh một nhóm người.

### Bước 3: Kiểm tra điều kiện thực hiện

Hỏi thẳng: ai có thể quyết định ưu tiên? Đội có đủ năng lực đưa việc đến hoàn tất không? Có thể tiếp cận người dùng và bên liên quan để lấy phản hồi không? Có phụ thuộc nào làm cho mọi mục tiêu đều nằm ngoài quyền kiểm soát của đội không?

Một phương pháp không thay thế được quyền quyết định, năng lực kỹ thuật hay khả năng phối hợp liên đội. Ghi các rào cản đó thành việc cần xử lý, thay vì gán mọi thất bại cho thái độ của thành viên.

### Bước 4: Thiết kế một thử nghiệm đủ nhỏ

Một bản đề xuất thử nghiệm nên có:

```text
Vấn đề cần cải thiện:
Mục tiêu sản phẩm được bảo vệ:
Cách làm sẽ thử và lý do:
Dòng công việc, điểm bắt đầu, điểm kết thúc:
Ai quyết định ưu tiên và ai xử lý xung đột:
Chính sách thay đổi công việc đang làm:
Giới hạn WIP hoặc cách bảo vệ năng lực:
Chỉ số và dữ liệu nền:
Khoảng thử nghiệm, thời điểm xem lại:
Điều kiện giữ, điều chỉnh hoặc dừng:
```

Độ dài thử nghiệm phải đủ để quan sát nhiều hạng mục hoàn tất hoặc vài vòng phản hồi có ý nghĩa. Với đội có công việc kéo dài, một tuần có thể chưa cho biết gì. Với một thay đổi nhỏ, không cần chờ nhiều tháng mới sửa chính sách rõ ràng đang gây tắc nghẽn.

### Bước 5: Đánh giá và điều chỉnh công khai

So sánh không chỉ tốc độ mà cả chất lượng, khả năng giữ hướng sản phẩm và trải nghiệm làm việc. Nếu số việc xong tăng nhưng lỗi sau phát hành tăng hoặc mọi việc đều là yêu cầu nhỏ ít giá trị, thử nghiệm chưa thể được xem là thành công.

Không thay đồng thời mọi vai trò, công cụ, đơn vị công việc và thước đo rồi kết luận một phương pháp tốt hơn. Nêu rõ điều gì đã đổi để đội hiểu tác động và tránh so sánh sai.

## 7. Kết hợp có chủ đích thay vì chắp vá

### 7.1. Scrum cùng thực hành Kanban

Một đội có thể giữ Sprint Goal, các trách nhiệm và sự kiện Scrum, đồng thời trực quan hóa công việc, giới hạn WIP, theo dõi tuổi việc và thời gian hoàn thành. Đây là cách bổ sung kiểm soát dòng chảy, không phải lý do bỏ sự tập trung của Sprint.

Ví dụ, trong Sprint, đội giới hạn tối đa ba hạng mục phát triển và hai hạng mục kiểm tra. Khi kiểm tra đầy, cả đội giúp hoàn tất việc đang làm trước khi mở thêm việc. Sprint Goal vẫn định hướng đánh đổi phạm vi.

### 7.2. Dòng hỗ trợ bên cạnh phát triển sản phẩm

Nếu cùng một đội vừa làm tính năng vừa trực hỗ trợ, có thể thử cơ chế luân phiên người trực hoặc dành một phần năng lực được công khai. Phần năng lực đó cần dựa trên quan sát nhu cầu và mức phục vụ mong muốn, không phải một tỷ lệ cố định áp dụng mọi nơi.

Hai bảng không tạo ra hai lần năng lực. Khi việc hỗ trợ vượt mức dự kiến, PM phải cùng đội điều chỉnh kế hoạch, phạm vi hoặc mức phục vụ. Không yêu cầu thành viên âm thầm bù bằng làm thêm giờ để giữ cả hai cam kết.

### 7.3. Điều chỉnh nhưng gọi đúng bản chất

Một đội có thể chọn nhịp lập kế hoạch hàng tuần, bổ sung công việc theo năng lực và tổ chức xem lại sản phẩm định kỳ mà không sử dụng đầy đủ Scrum. Cách làm đó có thể phù hợp. Hãy mô tả rõ cơ chế thực tế thay vì gọi mọi cuộc họp hàng tuần là Sprint.

Dấu hiệu chắp vá là mỗi phương pháp được dùng để biện minh cho điều tiện nhất: dùng “Sprint” để ép cam kết, dùng “Kanban linh hoạt” để chen việc không giới hạn, rồi bỏ phản hồi vì “đội tự tổ chức”. Một cách kết hợp tốt phải trả lời được ai quyết định, giới hạn ở đâu và học từ kết quả thế nào.

## 8. Đo dòng chảy mà không đánh mất giá trị sản phẩm

### 8.1. Các chỉ số vận hành tối thiểu

| Chỉ số | Định nghĩa dùng trong bài | Câu hỏi giúp trả lời |
|---|---|---|
| WIP | Số hạng mục đã bắt đầu nhưng chưa hoàn tất tại một thời điểm | Đội đang phân tán vào bao nhiêu việc? |
| Throughput | Số hạng mục hoàn tất trong một đơn vị thời gian | Dòng ra thực tế là bao nhiêu? |
| Cycle time | Thời gian từ điểm bắt đầu đến điểm hoàn tất của một hạng mục | Một việc mất bao lâu sau khi đã bắt đầu? |
| Tuổi việc đang làm | Thời gian từ lúc bắt đầu đến hiện tại của hạng mục chưa xong | Việc nào đang già đi và cần được chú ý? |
| Thời gian bị chặn | Thời gian hạng mục không thể tiến lên vì một cản trở đã ghi nhận | Điểm chờ nào cần tháo gỡ? |

Nếu dùng từ “lead time”, phải nói rõ đo từ khi khách hàng gửi yêu cầu, khi đội chấp nhận, hay một mốc khác. Các đội có thể dùng ranh giới khác nhau; một tên gọi giống nhau không đảm bảo hai chỉ số so sánh được.

### 8.2. Ví dụ tính toán có giới hạn

Giả sử trong bốn tuần, một đội hoàn tất lần lượt 5, 4, 6 và 5 hạng mục cùng loại, với chính sách và cách chia việc tương đối ổn định:

```text
Tổng hoàn tất = 5 + 4 + 6 + 5 = 20 hạng mục
Throughput trung bình = 20 / 4 = 5 hạng mục/tuần
```

Nếu WIP trung bình quan sát được là 10 hạng mục, quan hệ dòng chảy thường được gọi là định luật Little gợi ý thời gian trung bình xấp xỉ:

```text
Cycle time trung bình ≈ WIP trung bình / Throughput trung bình
                     ≈ 10 / 5 = 2 tuần
```

Cách suy luận này chỉ có ý nghĩa khi dùng cùng ranh giới hệ thống, khoảng đo đủ đại diện và dòng việc tương đối ổn định. Nếu hàng chờ đang tăng nhanh, loại công việc thay đổi mạnh hoặc dữ liệu chưa đủ, không nên dùng phép chia này để cam kết ngày giao. Ngay cả khi điều kiện phù hợp, trung bình hai tuần cũng không có nghĩa mọi hạng mục đều xong trong hai tuần.

Để trao đổi dự báo, nên xem cả phân bố thời gian của các hạng mục tương đồng, kích thước mẫu và bối cảnh. Chẳng hạn, một kỳ vọng “phần lớn hạng mục loại này sẽ xong trong khoảng X ngày” cần dựa trên dữ liệu có thật và xác suất được nêu rõ; không tự đặt X chỉ vì bên liên quan muốn một con số.

### 8.3. Ghép chỉ số dòng chảy với kết quả và chất lượng

Với mục tiêu giúp người dùng mới hoàn tất đơn hàng đầu tiên, đội có thể theo dõi:

- **Kết quả sản phẩm:** tỷ lệ người dùng mới hoàn tất đơn đầu tiên trong cửa sổ thời gian đã thống nhất.
- **Tín hiệu học hỏi:** bằng chứng về nguyên nhân bỏ dở, phản hồi từ người dùng mục tiêu và kết quả thử nghiệm.
- **Dòng chảy:** thời gian từ bắt đầu thay đổi đến phát hành, tuổi việc và lượng việc đang làm.
- **Chỉ số bảo vệ:** lỗi chặn đặt hàng, yêu cầu hỗ trợ và dấu hiệu làm giảm chất lượng trải nghiệm.

Cần giữ nguyên định nghĩa nhóm người dùng, mẫu số và cửa sổ đo khi so sánh. Nếu không, một thay đổi về cách đo có thể trông giống cải thiện sản phẩm.

Không dùng throughput hoặc story point để xếp hạng cá nhân hay so kè đội khác nhau. Cách chia việc và loại việc khác nhau làm con số khác nhau. Khi biến một chỉ số thành chỉ tiêu thưởng phạt đơn độc, đội dễ tối ưu con số thay vì giá trị.

## 9. Sản phẩm mẫu: thỏa thuận vận hành cho một đội, hai loại nhu cầu

### 9.1. Dữ kiện để tự quyết định

Tình huống dưới đây là giả định học tập, không phải dữ liệu của một doanh nghiệp có thật.

Một đội sản phẩm gồm PM, thiết kế và các thành viên phát triển, kiểm tra đang cải thiện trải nghiệm tạo đơn đầu tiên cho người dùng mới. Đội có thể tự đưa thay đổi qua phát triển, kiểm tra và phát hành. Các bên liên quan muốn xem tiến triển hai tuần một lần.

Trong bốn tuần gần đây:

- Đội nhận trung bình tám yêu cầu mới mỗi tuần, nhưng chỉ hoàn tất trung bình năm yêu cầu mỗi tuần, dùng cùng một định nghĩa hạng mục.
- Khoảng hai yêu cầu mỗi tuần liên quan đến hỗ trợ vận hành; phần còn lại là đề xuất cải tiến hoặc yêu cầu cần làm rõ, không phải tất cả đều cần làm ngay.
- Có một yêu cầu mỗi hai tuần thực sự không thể chờ vì đang chặn người dùng sử dụng chức năng quan trọng.
- Tại một thời điểm quan sát, có chín hạng mục đang phát triển và bốn hạng mục chờ kiểm tra; chưa có giới hạn WIP.
- Mọi bên liên quan đều có thể gửi việc trực tiếp cho thành viên. Đội hiện chưa có một thứ tự ưu tiên chung.
- Chưa đo được tỷ lệ hoàn tất đơn đầu tiên theo một định nghĩa ổn định.

Một đề xuất hoàn chỉnh cần chốt năm nhóm quyết định:

1. Ba vấn đề cần xử lý trước hoặc cùng lúc với việc chọn phương pháp.
2. Chọn Scrum, Kanban hay một cách kết hợp, và nêu điều kiện khiến lựa chọn đó hợp lý.
3. Chính sách tiếp nhận yêu cầu khẩn cấp và cách công khai đánh đổi.
4. Ba nhóm dữ liệu cần thu thập trong giai đoạn thử nghiệm.
5. Một dấu hiệu khiến đội nên điều chỉnh cách làm sau thử nghiệm.

### 9.2. Phân tích lựa chọn

**Chẩn đoán trước khi chọn:** đội đang có đầu vào vượt đầu ra, thiếu quyền quyết định ưu tiên rõ ràng và tích tụ việc trước kiểm tra. Con số tám yêu cầu đến so với năm hoàn tất cho thấy phải sàng lọc và điều chỉnh lượng việc được chấp nhận; nó không có nghĩa toàn bộ tám yêu cầu đều phải trở thành cam kết. Chưa có định nghĩa chỉ số sản phẩm cũng là một khoảng trống cần xử lý.

Nếu mọi yêu cầu đến đều phải được hoàn tất và không có yêu cầu nào bị rút, chênh lệch trung bình là ba yêu cầu mỗi tuần. Nhưng không được suy ra chính xác lượng tồn thực tế đã tăng bao nhiêu khi chưa biết số yêu cầu bị loại, trùng, rút hoặc thay đổi. Đây là lý do cần tách “yêu cầu được gửi đến” khỏi “công việc được chấp nhận vào hệ thống”.

**Một lựa chọn hợp lý:** bắt đầu bằng Kanban để làm rõ tiếp nhận, giới hạn WIP và tháo nút thắt kiểm tra; giữ buổi xem lại sản phẩm hai tuần một lần nhằm kiểm tra tiến triển và bằng chứng. Cách này giải quyết trực tiếp các vấn đề đã quan sát mà không cần ép mọi yêu cầu vào một Sprint. PM vẫn dành ưu tiên rõ cho mục tiêu cải thiện đơn đầu tiên.

**Một lựa chọn khác cũng có cơ sở:** nếu sau khi thống nhất ưu tiên, phần lớn năng lực thực sự phục vụ cùng một mục tiêu và luồng hỗ trợ có thể được bảo vệ bằng cơ chế trực rõ ràng, đội có thể dùng Scrum cùng giới hạn WIP. Lý do là giữ tập trung quanh mục tiêu, không phải chỉ vì đã có cuộc họp hai tuần một lần.

**Xử lý khẩn cấp:** định nghĩa bằng tác động đến người dùng, xác định người ra quyết định và công khai hạng mục nào bị chậm. Giới hạn luồng khẩn cấp; yêu cầu cải tiến thông thường đi qua sàng lọc và sắp thứ tự. Không cho phép người gửi tự gắn nhãn khẩn cấp rồi giao trực tiếp.

**Dữ liệu cần thu:** lượng đến, lượng được chấp nhận và lượng hoàn tất theo loại việc; WIP, tuổi việc và thời gian chờ kiểm tra; kết quả đơn đầu tiên cùng lỗi và nhu cầu hỗ trợ. Khi thu cycle time cần ghi rõ điểm bắt đầu, kết thúc và đơn vị ngày dùng để đo.

**Điều kiện điều chỉnh:** nếu hàng chờ kiểm tra vẫn tăng, phải xem lại giới hạn, kích thước hạng mục và năng lực hoàn tất. Nếu luồng hỗ trợ thường xuyên làm mất mục tiêu, cần xem lại năng lực dành cho hỗ trợ hoặc lựa chọn cơ chế tập trung. Nếu giao nhanh hơn nhưng chưa có bằng chứng cải thiện trải nghiệm, phải quay lại giả thuyết sản phẩm, không chỉ tiếp tục tối ưu tốc độ.

### 9.3. Sản phẩm đầu ra: thỏa thuận thử nghiệm bốn tuần

Đây là phương án đề xuất cho dữ kiện giả định trên, không phải kết quả thử nghiệm đã xảy ra. Những giới hạn mới dưới đây phải được đội thống nhất trước khi áp dụng.

| Thành phần | Quy tắc có thể vận hành và kiểm chứng |
|---|---|
| Mục đích | Giảm tồn đang làm và chờ kiểm tra, đồng thời bảo vệ mục tiêu cải thiện trải nghiệm đơn đầu tiên |
| Cách làm | Thử Kanban trong bốn tuần; xem lại sản phẩm và bằng chứng hai tuần một lần; không gọi nhịp này là Sprint khi chưa áp dụng đầy đủ Scrum |
| Đơn vị công việc | Một lát cắt cải tiến hoặc sửa lỗi có tiêu chí chấp nhận, có thể kiểm tra và phát hành độc lập; đề xuất chưa rõ được làm rõ trước khi bắt đầu phân phối |
| Tiếp nhận và ưu tiên | Mọi yêu cầu vào một danh sách chung. PM chịu trách nhiệm thứ tự sau trao đổi với đội; thành viên chuyển yêu cầu riêng về danh sách, không tự nhận cam kết ngoài bảng |
| Ranh giới | Chờ chọn → Đang phát triển → Rà soát và kiểm tra → Sẵn sàng phát hành → Đã phát hành. Bắt đầu đo khi vào phát triển; kết thúc khi phát hành thành công và kiểm tra sau phát hành đạt |
| WIP thử nghiệm | Phát triển tối đa 3; rà soát và kiểm tra tối đa 2; sẵn sàng phát hành tối đa 1; tổng tối đa 6. Việc bị chặn và khẩn cấp vẫn tính vào giới hạn |
| Chuyển tiếp từ hiện trạng | Có 13 việc đã bắt đầu, vượt giới hạn mục tiêu. Không đóng giả hoặc đẩy ngược thẻ để làm sạch số. Tạm dừng mở việc thông thường, ghi vượt giới hạn chuyển tiếp và cùng hoàn tất theo rủi ro, ưu tiên; chỉ kéo lại khi đáp ứng giới hạn của bước nhận và toàn hệ thống |
| Điều kiện bắt đầu | Nêu vấn đề người dùng, bằng chứng hoặc lý do ưu tiên, phạm vi lát cắt và tiêu chí chấp nhận; đội xác nhận đủ thông tin để thực hiện |
| Điều kiện hoàn tất | Đạt tiêu chí chấp nhận, tích hợp và kiểm tra chất lượng chung; phát hành thành công, có cách theo dõi lỗi và dữ liệu cần thiết cho giả thuyết. Kết quả sản phẩm tiếp tục được đo sau khi thẻ hoàn tất |
| Công việc bị chặn | Giữ trong WIP; ghi nguyên nhân, thời điểm, người theo dõi và mốc kiểm tra lại vào mỗi ngày làm việc. Ưu tiên tháo chặn thay vì mở thẻ thay thế |
| Khẩn cấp | Chỉ dùng khi đang chặn chức năng quan trọng và không có cách xử lý tạm chấp nhận được. PM cùng người phụ trách kỹ thuật xác minh tác động; tối đa một việc khẩn cấp đang hoạt động, vẫn nằm trong tổng WIP |
| Khi khẩn cấp gặp giới hạn đầy | Cùng đội giải phóng năng lực trước. Nếu tác động không cho phép chờ, ghi ngoại lệ vượt giới hạn có người quyết định, việc bị chậm, giờ rà lại; không xóa WIP của việc bị gián đoạn. Nếu xuất hiện sự cố thứ hai, đánh giá tác động để xếp thứ tự hoặc xử lý chung nguyên nhân, không mở thêm luồng đặc quyền âm thầm |
| Nhịp quyết định | Mỗi ngày làm việc xem thẻ già, bị chặn và cột đầy; mỗi tuần rà tiếp nhận và ưu tiên; hai tuần xem thay đổi đã phát hành cùng phản hồi người dùng; cuối tuần thứ tư rà thử nghiệm |
| Dữ liệu nền và SLE | Giữ các số nền đã có nhưng ghi rõ ranh giới cũ nếu khác. Thu ngày bắt đầu, hoàn tất, loại việc và khoảng chặn của từng thẻ. Chưa có phân bố cycle time nên chưa công bố SLE như cam kết; đội thống nhất ước lượng tạm có nhãn và thay bằng dự báo từ dữ liệu tương đồng khi đủ cơ sở |
| Kết quả và bảo vệ chất lượng | Định nghĩa tỷ lệ đơn đầu tiên: người dùng mới tạo tài khoản trong tuần hoàn tất ít nhất một đơn trong 7 ngày / người dùng mới tạo tài khoản trong tuần. Chờ đủ cửa sổ 7 ngày trước khi so sánh; theo dõi thêm lỗi chặn đặt hàng và yêu cầu hỗ trợ |
| Điều kiện đánh giá | Giữ chính sách nếu WIP trở về giới hạn, hàng chờ kiểm tra không tăng trong hai lần rà tuần liên tiếp và không có tín hiệu chất lượng xấu đi. Nếu chưa đạt, phân tích nguyên nhân rồi đổi một chính sách có chủ đích; nếu thiếu mẫu hoặc cohort chưa đủ 7 ngày, tiếp tục quan sát và chưa kết luận về tác động sản phẩm |

**Chạy thử một việc thông thường:** Đề xuất làm rõ lỗi nhập địa chỉ được PM sắp ưu tiên vì có bằng chứng người mới bị chặn. Sau khi tồn chuyển tiếp giảm và có chỗ trống, đội kéo lát cắt có tiêu chí: nhập địa chỉ không hợp lệ phải chỉ rõ trường cần sửa và giữ dữ liệu đã nhập. Thẻ đi qua phát triển, kiểm tra và chờ phát hành trong giới hạn từng bước. Đội chỉ đánh dấu hoàn tất sau phát hành và kiểm tra; dữ liệu cohort sau đó giúp quyết định có cần cải tiến tiếp, không tự kết luận thành công vì thẻ đã đóng.

**Chạy thử nhánh ngoại lệ:** Khi cột kiểm tra đủ hai thẻ, một lỗi đang khiến người dùng không thể tạo đơn xuất hiện. PM và người phụ trách kỹ thuật xác minh tác động và cách xử lý tạm. Nếu phải xử lý ngay trong lúc WIP đầy, họ ghi ngoại lệ, gán người phụ trách sự cố và công khai thẻ cải tiến địa chỉ sẽ chậm; thẻ đó vẫn tính WIP. Sau khắc phục, đội kiểm tra phát hành, kết thúc ngoại lệ, rồi phân tích nguyên nhân để tránh biến sự cố thành lý do mở việc không giới hạn.

### 9.4. Vì sao thiết kế này phù hợp?

1. **Sửa quyền tiếp nhận trước:** một thứ tự chung xử lý nguyên nhân nhiều người giao việc; chỉ đổi bảng sẽ không ngăn công việc chen ngang.
2. **Giới hạn toàn dòng, gồm chờ phát hành:** nếu chỉ giới hạn phát triển, tồn có thể chuyển sang kiểm tra hoặc phát hành mà thời gian đến người dùng không giảm. Các số 3–2–1 là giả thuyết vận hành cần xem lại, không phải năng lực đã được chứng minh.
3. **Chuyển tiếp trung thực:** 13 việc hiện có không thể biến thành 6 việc chỉ bằng đổi chính sách. Dừng mở mới và ghi ngoại lệ chuyển tiếp giữ dữ liệu đúng, đồng thời hướng đội đến hoàn tất.
4. **Tách hoàn tất khỏi hiệu quả:** ranh giới phát hành cho phép đo dòng chảy nhất quán; cửa sổ cohort 7 ngày giúp PM đánh giá trải nghiệm thay vì nhầm số thẻ với giá trị.

## Lỗi thường gặp và cách sửa

| Lỗi | Vì sao gây hại | Cách sửa thực dụng |
|---|---|---|
| Chọn Scrum vì quản lý muốn biết ai đang làm gì | Tối ưu báo cáo thay vì tạo giá trị và thích nghi | Thay “mỗi người báo cáo cho PM” bằng việc Developers điều chỉnh kế hoạch tới Sprint Goal; công khai mục tiêu, quyền ưu tiên và tiến độ chung |
| Chọn Kanban để không phải cam kết điều gì | Biến linh hoạt thành thiếu khả năng phục vụ | Thay “cứ nhận rồi tính” bằng điều kiện nhận việc, giới hạn WIP và SLE có căn cứ; khi chưa có dữ liệu, gắn nhãn ước lượng tạm |
| Mở thêm việc khi cột sau đang đầy | Tăng tồn kho, chuyển đổi ngữ cảnh và thời gian chờ | Thay “kiểm tra đủ hai thẻ nên mở thẻ thứ tư” bằng cùng kiểm tra, sửa lỗi hoặc tháo chặn trước khi kéo việc mới |
| Đổi ưu tiên bằng tin nhắn riêng | Che giấu chi phí và tạo nhiều hàng đợi cạnh tranh | Chuyển yêu cầu riêng vào danh sách chung; người có quyền ưu tiên quyết định và ghi rõ thẻ nào bị chậm nếu chen việc |
| Gộp nhiều thay đổi lớn vào một thẻ | Che khuất tiến độ và làm dự báo kém tin cậy | Thay “làm lại toàn bộ đặt hàng” bằng lát cắt như “giữ địa chỉ đã nhập khi sửa lỗi”, có điều kiện kiểm tra độc lập |
| Xem mỗi Sprint như một mốc phát hành bắt buộc | Dễ trì hoãn giá trị hoặc hạ chất lượng để kịp lịch | Tách nhịp học hỏi khỏi phát hành: thay đổi đạt chuẩn có thể phát hành sớm; việc chưa đạt Definition of Done không được tính hoàn tất để đẹp báo cáo |
| Đo tốc độ mà bỏ lỗi và kết quả sử dụng | Tăng đầu ra nhưng có thể làm sản phẩm tệ hơn | Đặt tỷ lệ hoàn tất đơn đầu tiên và lỗi chặn đơn cạnh throughput; điều tra khi số thẻ tăng nhưng lỗi hoặc bỏ dở tăng |
| Cho rằng đổi công cụ là đổi cách làm | Giữ nguyên quá tải và xung đột trong một giao diện mới | Viết và thử chính sách trước: chỉ kéo khi có chỗ, thẻ chặn vẫn tính WIP; sau đó mới cấu hình bảng và quyền chuyển trạng thái theo thỏa thuận |

## Bài thực hành

Các dữ kiện dưới đây là giả định học tập. Mỗi bài độc lập, không cộng dữ liệu giữa các bài.

### Bài 1. Chọn nhịp phối hợp cho một mục tiêu chung

Đội A có đầy đủ năng lực thiết kế, phát triển, kiểm tra và phát hành. Trong tháng tới, đội tập trung giảm việc người dùng mới bỏ dở xác minh tài khoản. Phần lớn yêu cầu có thể chờ lần chọn việc tiếp theo; không có luồng sự cố thường trực. Đội chưa biết giải pháp nào hiệu quả, và người dùng có thể phản hồi mỗi tuần.

**Đầu ra:** Viết một đoạn đề xuất gồm cách làm chủ đạo, hai lý do dựa trên dữ kiện, một Sprint Goal nếu chọn Scrum và hai điều kiện tổ chức cần xác minh trước khi bắt đầu. Không lấy “chưa biết giải pháp” làm lý do duy nhất để loại Scrum.

### Bài 2. Đọc đúng WIP và số liệu dòng chảy

Đội B định nghĩa bắt đầu khi thẻ vào phát triển, hoàn tất khi đã phát hành. Hôm nay có 4 thẻ chờ chọn, 3 đang phát triển, 2 chờ kiểm tra, 1 bị chặn sau khi bắt đầu và 2 sẵn sàng phát hành. Các thẻ thuộc những nhóm riêng, không đếm trùng. Giới hạn tổng WIP là 8. Ba tuần vừa qua lần lượt phát hành 4, 6 và 5 thẻ cùng loại; WIP trung bình cả ba tuần là 10. Đội chưa kiểm chứng độ ổn định của dòng việc.

**Đầu ra:** Tính WIP hiện tại, lượng vượt giới hạn và throughput trung bình. Nêu có nên kéo thêm một thẻ thông thường không, phép chia WIP trung bình / throughput cho ra giá trị nào và vì sao chưa thể dùng nó cam kết hạn giao một thẻ mới.

### Bài 3. Xử lý ngoại lệ trong Sprint

Đội C dùng Scrum, Sprint Goal là giúp người dùng khôi phục tài khoản mà không gọi tổng đài. Ngày làm việc hiện tại có một sự cố khiến nhóm người dùng đang hoạt động không đăng nhập được. Chính sách sự cố cho phép ưu tiên lỗi chặn truy cập đã được xác minh. Cùng lúc, bộ phận kinh doanh đề nghị thêm màu giao diện cho một buổi giới thiệu nhưng không có bằng chứng khẩn cấp. Sự cố có thể làm thiếu năng lực cho một hạng mục giao diện trong Sprint; Sprint Goal vẫn có thể đạt bằng phạm vi nhỏ hơn.

**Đầu ra:** Lập bảng hai yêu cầu với quyết định, người tham gia quyết định, đánh đổi phải công khai và cách bảo vệ chất lượng. Giải thích liệu cần tự động hủy Sprint hay không.

### Bài 4. Thiết kế thử nghiệm cho dòng dịch vụ liên tục

Đội D nhận các yêu cầu tích hợp độc lập từ nhiều đối tác, phải đáp ứng liên tục và có quyền từ chối yêu cầu thiếu dữ liệu. Trong bốn tuần nền, 12 thẻ đã hoàn tất theo ranh giới từ bắt đầu xử lý đến đối tác xác nhận dùng được; median cycle time là 8 ngày làm việc. Tại thời điểm hiện tại có 10 việc đang làm, 6 việc chờ đối tác phản hồi, tất cả đều nằm sau điểm bắt đầu và trước kết thúc. Không có giới hạn WIP; mọi người chọn việc riêng. Đội muốn giảm chờ nhưng chưa biết giới hạn thích hợp, và chưa có phân bố thời gian đủ tin cậy để công bố SLE.

**Đầu ra:** Soạn thỏa thuận thử nghiệm bốn tuần gồm dòng trạng thái, WIP thử nghiệm và cách chuyển tiếp tồn hiện tại, quyền chọn việc, chính sách chờ đối tác/khẩn cấp, ranh giới đo giữ nguyên, ba nhóm chỉ số và điều kiện giữ hoặc sửa chính sách. Ghi rõ cách xử lý SLE khi thiếu dữ liệu; không suy ra phân vị 85% từ median.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Một đề xuất phù hợp là thử Scrum với Sprint một tuần để đội cùng kiểm chứng các lát cắt cải thiện xác minh tài khoản. Scrum có cơ sở vì đội có một mục tiêu chung, có thể giữ tập trung và có khả năng tạo phần gia tăng sử dụng được; bất định về giải pháp là lý do cần kiểm tra và thích nghi. Sprint Goal có thể là “Giúp người dùng mới xử lý được lỗi mã xác minh hết hạn mà không cần hỗ trợ”. Trước khi bắt đầu, xác minh ai đảm nhiệm Product Owner với quyền sắp Product Backlog và đội có Scrum Master cùng khả năng đáp ứng Definition of Done. Mỗi Sprint xem lại thay đổi và phản hồi, không cam kết trước rằng tỷ lệ bỏ dở chắc chắn giảm. Kanban vẫn có thể phù hợp nếu đề xuất giải thích được cơ chế bảo vệ mục tiêu và học hỏi; không có một nhãn bắt buộc cho mọi đội.

**Bài 2.** WIP hiện tại = 3 + 2 + 1 + 2 = **8**, bằng giới hạn, vượt **0**; 4 thẻ chờ chọn chưa bắt đầu nên không tính. Không kéo thêm thẻ thông thường; ưu tiên hoàn tất, tháo chặn hoặc phát hành. Throughput trung bình = (4 + 6 + 5) / 3 = **5 thẻ/tuần**. WIP trung bình / throughput = 10 / 5 = **2 tuần**. Đây chỉ là gợi ý thời gian trung bình nếu ranh giới và các điều kiện dòng chảy phù hợp; chưa kiểm chứng ổn định nên không thể coi là dự báo chắc chắn, càng không phải hạn giao cho mọi thẻ. Không thay WIP trung bình 10 bằng ảnh chụp hiện tại 8 khi phân tích khoảng ba tuần.

**Bài 3.**

| Yêu cầu | Quyết định và người tham gia | Đánh đổi, chất lượng |
|---|---|---|
| Sự cố chặn đăng nhập | Xác minh theo chính sách; Developers cùng Product Owner điều chỉnh kế hoạch/phạm vi, phối hợp người chịu trách nhiệm sự cố | Công khai hạng mục giao diện có thể bị hoãn; vẫn kiểm tra, tích hợp và đáp ứng Definition of Done, không nhận là xong khi mới sửa mã |
| Thêm màu cho giới thiệu | Ghi vào Product Backlog để Product Owner sắp thứ tự; không chen chỉ vì người gửi gây sức ép | Chỉ đưa vào khi không làm nguy hại Sprint Goal và có năng lực được đội xác nhận; không đánh đổi kiểm thử cho buổi giới thiệu |

Không tự động hủy Sprint: mục tiêu vẫn có giá trị và có thể đạt bằng phạm vi nhỏ hơn. Theo [The Scrum Guide](https://scrumguides.org/scrum-guide.html), chỉ Product Owner có thẩm quyền hủy Sprint khi Sprint Goal trở nên lỗi thời. Thiếu năng lực cho một hạng mục không đồng nghĩa mục tiêu đã lỗi thời.

**Bài 4.** Có thể thử Kanban vì các yêu cầu độc lập đến liên tục và điểm đau là công việc chờ, không phải thiếu tên sự kiện. Một phương án là Chờ đủ dữ liệu → Đang xử lý → Chờ đối tác → Xác minh dùng được → Hoàn tất. Giữ nguyên bắt đầu ở lúc xử lý, kết thúc ở lúc đối tác xác nhận; mọi trạng thái giữa hai mốc đều tính WIP. Thử giới hạn tổng 8 (giả thuyết cần đội thống nhất), theo dõi riêng số thẻ chờ đối tác. Hiện có 16 WIP, nên dừng mở mới thông thường và giảm dần tồn, không đưa 6 thẻ chờ ra ngoài để giả vờ đạt giới hạn.

PM hoặc người quản lý dịch vụ duy nhất sắp danh sách chung; đội chỉ kéo thẻ đủ dữ liệu khi có chỗ. Mỗi thẻ chờ ghi người liên hệ, câu hỏi cụ thể, ngày nhắc lại đã thỏa thuận và chính sách đóng/rút nếu đối tác không còn nhu cầu; chỉ đóng khi đủ điều kiện công khai, không xóa lịch sử. Khẩn cấp cần tiêu chí tác động đã thống nhất, tối đa một việc; nếu buộc vượt giới hạn phải ghi người quyết định và yêu cầu bị chậm. Thu (1) lượng đến/chấp nhận/hoàn tất và WIP, (2) cycle time, tuổi việc và thời gian chờ, (3) lỗi tích hợp phải mở lại và phản hồi về khả năng dùng được. Chưa suy ra mức phục vụ 85% từ median 8 ngày; thống nhất ước lượng tạm có nhãn nếu cần, rồi xây SLE từ dữ liệu tương đồng đủ cơ sở. Rà mỗi tuần; giữ nếu WIP giảm dần, hàng chờ không tiếp tục phình và lỗi không tăng; nếu đối tác là nút thắt kéo dài thì sửa chính sách phối hợp trước khi tăng WIP. Cuối bốn tuần nêu giới hạn mẫu nếu chưa đủ bằng chứng.

</details>

## Câu hỏi tự kiểm tra

1. Scrum và Kanban có loại trừ nhau không? Điều gì phải được giữ rõ khi kết hợp?
2. Vì sao “xong 12 thẻ” chưa đủ làm một Sprint Goal có ý nghĩa?
3. Một thẻ chuyển sang Blocked có còn tính vào WIP không, và vì sao?
4. Cycle time khác tuổi việc đang làm ở điểm kết thúc phép đo thế nào?
5. Vì sao Kanban không chữa được việc các bên liên quan tự chen yêu cầu bằng tin nhắn riêng?
6. Nếu throughput tăng nhưng lỗi sau phát hành và tỷ lệ bỏ dở cùng tăng, PM nên kết luận gì về thử nghiệm cách làm?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không loại trừ.** Có thể bổ sung trực quan hóa, kiểm soát WIP và chỉ số dòng chảy vào Scrum; vẫn cần giữ mục tiêu, trách nhiệm, sự kiện và chuẩn hoàn tất của Scrum thay vì dùng tên kết hợp để bỏ kỷ luật.
2. **Đó là lượng đầu ra, chưa nêu lý do tạo giá trị.** Sprint Goal cần giúp đội quyết định đánh đổi phạm vi mà vẫn tiến về cùng một mục đích; 12 thẻ rời rạc không cung cấp định hướng đó.
3. **Có, nếu đã bắt đầu và chưa hoàn tất trong ranh giới xét.** Thẻ vẫn đang tiêu thụ sự chú ý hoặc chờ nguồn lực; loại nó khỏi WIP sẽ che giấu tồn và khuyến khích mở thêm việc.
4. **Cycle time kết thúc khi hạng mục hoàn tất; tuổi việc kết thúc ở thời điểm hiện tại khi hạng mục chưa xong.** Cả hai phải dùng cùng quy ước mốc bắt đầu và đơn vị để diễn giải đúng.
5. **Vì vấn đề nằm ở quyền quyết định và chính sách tiếp nhận.** Bảng chỉ làm việc minh bạch hơn; đội còn phải thống nhất nơi sắp ưu tiên, ai được duyệt ngoại lệ và cách ghi chi phí gián đoạn.
6. **Chưa thể coi là thành công.** Tốc độ tăng đang đi cùng tín hiệu chất lượng và kết quả xấu đi; PM cần kiểm tra định nghĩa đo, loại việc và nguyên nhân, rồi điều chỉnh giả thuyết hoặc chính sách thay vì tiếp tục chạy theo số thẻ.

</details>

## Checklist nghiệm thu

- [ ] Đội thống nhất vấn đề của người dùng và kết quả sản phẩm đang theo đuổi.
- [ ] Đã quan sát cách công việc thực sự đến, đi qua và bị chặn.
- [ ] Có một người hoặc cơ chế chịu trách nhiệm rõ ràng về thứ tự ưu tiên.
- [ ] Đã chọn Scrum, Kanban hoặc cách kết hợp bằng lý do gắn với dòng việc.
- [ ] Có định nghĩa bắt đầu, hoàn tất và chuẩn chất lượng rõ ràng.
- [ ] Có cách bảo vệ sự tập trung hoặc năng lực, cùng giới hạn công việc dở dang.
- [ ] Có chính sách cho yêu cầu khẩn cấp và thay đổi việc đang làm.
- [ ] Nhịp phối hợp tạo ra quyết định, phản hồi hoặc cải tiến cụ thể.
- [ ] Có dữ liệu nền, cách đo nhất quán và ngày xem lại thử nghiệm.
- [ ] Việc đánh giá bao gồm kết quả sản phẩm, chất lượng và sức khỏe dòng chảy.
- [ ] Việc bị chặn, chờ phát hành và khẩn cấp đã được tính đúng theo ranh giới WIP; ngoại lệ có người quyết định và mốc xem lại.
- [ ] SLE hoặc dự báo có khoảng thời gian, xác suất và căn cứ dữ liệu; ước lượng khi thiếu dữ liệu được gắn nhãn, không trình bày như bảo đảm.

## Kết luận

Scrum giúp tổ chức sự tập trung và thích nghi quanh mục tiêu trong các Sprint. Kanban giúp làm rõ và cải thiện dòng công việc bằng chính sách kéo, giới hạn WIP và quan sát dòng chảy. Hai cách không loại trừ nhau, nhưng kết hợp chỉ có giá trị khi làm rõ hơn cách ra quyết định chứ không tạo thêm nghi thức.

Đối với Product Manager, lựa chọn tốt là lựa chọn giúp đội dành năng lực cho vấn đề đáng giải quyết, hoàn tất thay đổi với chất lượng phù hợp và có bằng chứng để quyết định bước tiếp theo. Hãy chọn dựa trên công việc thực tế, thử trong phạm vi quan sát được và điều chỉnh bằng dữ liệu thay vì trung thành với một nhãn phương pháp.

## Tài liệu tham khảo

- [The Scrum Guide — Ken Schwaber và Jeff Sutherland](https://scrumguides.org/scrum-guide.html): Tra định nghĩa Scrum, các trách nhiệm, mục tiêu, sự kiện và quy tắc thích nghi trong Sprint.
- [The Kanban Guide — Kanban Guides](https://kanbanguides.org/the-kanban-guide/2025.5/): Tra định nghĩa dòng công việc, kiểm soát WIP, SLE và bốn chỉ số dòng chảy tối thiểu.
- [Kanban Guide for Scrum Teams — Scrum.org](https://www.scrum.org/resources/kanban-guide-scrum-teams): Tra cách dùng thực hành Kanban để bổ sung và cải thiện dòng chảy trong Scrum, không thay thế khung Scrum.
