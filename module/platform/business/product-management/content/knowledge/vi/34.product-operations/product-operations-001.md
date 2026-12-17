# Thiết lập nhịp vận hành cho discovery, delivery và đánh giá kết quả

> **Trọng tâm bài học:** thiết kế một vòng vận hành nối bằng chứng về người dùng, quyết định đầu tư, phát hành và đánh giá kết quả. **Nguyên tắc cốt lõi:** mỗi nhịp phải tạo ra quyết định có người chịu trách nhiệm và điều kiện xem lại; lịch họp không thay thế độ chín của dữ liệu hay quyền xử lý sự cố.

## Mục tiêu học tập

- Phân biệt đầu ra của discovery, delivery và đánh giá kết quả bằng bằng chứng dùng để ra quyết định.
- Thiết kế hợp đồng vận hành có đầu vào, quyền chốt, tần suất, đầu ra và luồng ngoại lệ cho từng nhịp.
- Liên kết mục tiêu, vấn đề, giả thuyết, hạng mục triển khai, phát hành và bản ghi đánh giá trong một hồ sơ truy vết.
- Tính chi phí thời gian đồng bộ theo từng vai trò và điều chỉnh lịch trong giới hạn sức chứa.
- Kiểm tra điều kiện đọc chỉ số theo đoàn hệ, phân biệt thay đổi quan sát được với tác động nhân quả.
- Xử lý dữ liệu chưa đủ tuổi và sự cố sau phát hành mà không chờ lịch đánh giá cố định.

Một nhóm sản phẩm có thể họp đều, giao tính năng đúng hạn nhưng vẫn không biết người dùng có được lợi gì. Ngược lại, nhóm có nhiều nghiên cứu hữu ích nhưng không chuyển được hiểu biết thành sản phẩm cũng khó tạo ra giá trị. Vấn đề nằm ở cách nối hoạt động học hỏi, xây dựng và ra quyết định, chứ không chỉ ở việc có đủ cuộc họp.

Trong quản lý sản phẩm, **nhịp vận hành** là tập hợp những thỏa thuận lặp lại giúp nhóm biết: khi nào xem bằng chứng, ai quyết định, quyết định dựa trên điều gì và kết quả sẽ được kiểm tra lại lúc nào. Nhịp này hỗ trợ toàn bộ chu trình xác định vấn đề của người dùng, kiểm chứng giả thuyết, ưu tiên theo giá trị, lập lộ trình, ra mắt và điều chỉnh hướng phát triển bằng số liệu.

## 1. Ba luồng công việc cần được nối với nhau

### Discovery: giảm bất định để chọn hướng đầu tư

Discovery là quá trình tìm hiểu vấn đề và kiểm tra các giả định có thể làm một lựa chọn sản phẩm thất bại. Nhóm cần biết ai đang gặp vấn đề, vấn đề có đáng giải quyết không, giải pháp dự kiến có phù hợp không và có thể triển khai trong các ràng buộc hiện có không.

Kết quả hữu ích của discovery có thể là:

- Bằng chứng làm rõ một nhu cầu chưa được đáp ứng.
- Một giả định bị bác bỏ, nhờ đó nhóm dừng một khoản đầu tư không hợp lý.
- Một hướng giải pháp đủ cơ sở để thử ở phạm vi nhỏ.
- Một khoảng trống thông tin cần tiếp tục tìm hiểu trước khi cam kết lớn.

Số cuộc phỏng vấn hoặc số bản thiết kế chỉ phản ánh hoạt động. Giá trị của discovery nằm ở việc nhóm giảm được bất định nào và thay đổi quyết định ra sao.

### Delivery: đưa thay đổi có chất lượng đến người dùng

Delivery bao gồm thiết kế chi tiết, xây dựng, kiểm thử, chuẩn bị vận hành, phát hành và theo dõi thay đổi. Một hạng mục hoàn thành về mặt kỹ thuật chưa chắc đã được người dùng tiếp cận, sử dụng hoặc nhận được lợi ích.

Nhịp delivery cần làm rõ phạm vi đang được thực hiện, các phụ thuộc, điều kiện chất lượng, cách phát hành an toàn và người xử lý khi có bất thường. Độ tin cậy của việc giao hàng giúp nhóm học hỏi bằng sản phẩm thật thay vì chỉ học từ kế hoạch.

### Đánh giá kết quả: quyết định bước đầu tư tiếp theo

Đánh giá kết quả xem xét thay đổi có tạo ra hành vi hoặc giá trị mong đợi không, có gây tác dụng phụ không và bằng chứng đã đủ để hành động chưa.

Đầu ra phải là một quyết định: tiếp tục, mở rộng, sửa đổi, dừng, quay lại tìm hiểu vấn đề hoặc chờ thêm một điều kiện dữ liệu cụ thể. Một buổi trình bày biểu đồ mà không tạo ra lựa chọn hoặc câu hỏi tiếp theo chưa hoàn thành vai trò này.

```mermaid
flowchart TD
    A["Vấn đề người dùng và mục tiêu"] --> B["Discovery: kiểm tra giả định rủi ro"]
    B --> C{"Đủ cơ sở cho lát cắt nhỏ?"}
    C -- "Chưa đủ" --> B
    C -- "Đủ cho phạm vi đã chọn" --> D["Delivery: xây dựng và kiểm tra đo lường"]
    D --> E["Phát hành theo phạm vi và giám sát"]
    E --> F{"Có sự cố vượt ngưỡng bảo vệ?"}
    F -- "Có" --> G["Người có quyền tạm dừng hoặc thu hồi"]
    G --> B
    F -- "Không" --> H{"Dữ liệu đủ cửa sổ và đạt chất lượng?"}
    H -- "Chưa" --> I["Ghi người phụ trách và mốc đọc lại"]
    I --> H
    H -- "Đủ" --> J["Đánh giá giá trị và giới hạn bằng chứng"]
    J --> K["Quyết định tiếp tục, sửa, dừng hoặc đổi ưu tiên"]
    K --> A
```

Sơ đồ biểu diễn luồng quyết định, không yêu cầu nhóm hoàn thành toàn bộ discovery rồi mới bắt đầu delivery. Trong thực tế, nhóm có thể đang nghiên cứu vấn đề tiếp theo, xây một lát cắt nhỏ và theo dõi tác động của lần phát hành trước trong cùng một tuần.

## 2. Thiết kế nhịp từ quyết định, không bắt đầu từ lịch họp

Trước khi tạo một cuộc họp định kỳ, hãy viết câu trả lời cho sáu câu hỏi:

1. **Quyết định nào thường bị chậm hoặc bị bỏ quên?** Ví dụ: một giả thuyết đã đủ cơ sở để thử hay chưa.
2. **Ai chịu trách nhiệm ra quyết định?** Người điều phối cuộc họp và người có quyền chốt có thể khác nhau.
3. **Cần những bằng chứng nào?** Ví dụ: ghi chú nghiên cứu, dữ liệu hành vi, ước lượng kỹ thuật và rủi ro vận hành.
4. **Khi nào bằng chứng có thể thay đổi đáng kể?** Điều này ảnh hưởng tần suất xem lại.
5. **Đầu ra được ghi ở đâu?** Phải có một nơi nhóm có thể tìm lại quyết định và lý do.
6. **Điều gì không thể chờ đến kỳ tiếp theo?** Cần luồng xử lý ngoại lệ rõ ràng.

Mỗi nhịp nên có một “hợp đồng vận hành” ngắn:

| Thành phần | Cần quy định | Ví dụ minh họa |
|---|---|---|
| Mục đích | Quyết định cần tạo ra | Chọn giả định cần kiểm tra tiếp theo |
| Chủ trì | Người giữ cho nhịp hoạt động | PM điều phối, cả nhóm đóng góp bằng chứng |
| Quyền chốt | Người quyết định trong phạm vi đã giao | Người chịu trách nhiệm sản phẩm chốt thứ tự ưu tiên |
| Người tham gia | Chỉ những vai trò cần cho quyết định | PM, thiết kế, kỹ thuật, dữ liệu khi liên quan |
| Đầu vào | Tài liệu đủ ngắn để đọc trước | Một trang giả thuyết, bằng chứng mới và đề xuất |
| Tần suất | Nhịp phù hợp với tốc độ phát sinh thông tin | Hằng tuần, bổ sung phiên đột xuất nếu có rủi ro lớn |
| Đầu ra | Quyết định, người làm, thời điểm xem lại | Thử phương án A; người phụ trách; điều kiện đọc kết quả |
| Ngoại lệ | Cách xử lý khi không thể chờ | Báo người trực xử lý sự cố, không đợi buổi đánh giá |

Không phải mọi mục đều cần một cuộc họp riêng. Nếu quyết định đơn giản, phạm vi đã rõ và các bên đồng thuận, có thể xử lý bằng tài liệu và phản hồi không đồng bộ. Dành thời gian đồng bộ cho việc cần tranh luận, giải quyết đánh đổi hoặc cam kết phối hợp.

## 3. Giữ một chuỗi thông tin xuyên suốt

Nhóm không nhất thiết cần một công cụ mới. Điều quan trọng là các thông tin sau liên kết được với nhau và có người cập nhật:

- **Mục tiêu và chỉ số kết quả:** nhóm đang cố thay đổi điều gì cho ai, trong khoảng thời gian nào.
- **Danh sách cơ hội hoặc vấn đề:** bằng chứng về nhu cầu, nhóm người dùng, mức độ ảnh hưởng và câu hỏi còn mở.
- **Danh sách giả thuyết và thử nghiệm:** giả định, cách kiểm tra, điều kiện diễn giải và quyết định dự kiến.
- **Luồng delivery:** việc đang làm, đang chờ, bị chặn, đã phát hành; liên kết tới vấn đề và giả thuyết gốc.
- **Nhật ký quyết định:** lựa chọn đã chốt, lý do, người chịu trách nhiệm và điều kiện xem lại.
- **Hồ sơ phát hành và đo lường:** thay đổi nào đến nhóm người dùng nào, khi nào, kèm định nghĩa chỉ số.

Một liên kết tối thiểu có thể như sau:

```text
Mục tiêu O-01
  → Vấn đề P-03
    → Giả thuyết H-07
      → Thử nghiệm E-02 / Hạng mục D-12
        → Phát hành R-05
          → Đánh giá kết quả V-04
```

Các mã trên chỉ là minh họa. Không cần tạo mã hoặc biểu mẫu phức tạp nếu công cụ hiện tại đã liên kết được nội dung. Cần tránh tình trạng bản trình chiếu nói một mục tiêu, bảng công việc theo mục tiêu khác và không ai biết lần phát hành nào có thể ảnh hưởng biểu đồ đang xem.

**Nhật ký quyết định khác biên bản họp.** Biên bản có thể ghi toàn bộ thảo luận; nhật ký chỉ cần cho người đọc biết nhóm đã chọn gì, dựa trên cơ sở nào và còn điều gì chưa chắc chắn.

Ví dụ một bản ghi:

> **Quyết định:** thử luồng hướng dẫn rút gọn cho một nhóm người dùng mới đủ điều kiện. **Cơ sở:** quan sát cho thấy một số người dùng hiểu sai bước nhập dữ liệu đầu tiên; hiện chưa đủ bằng chứng cho việc làm lại toàn bộ tính năng. **Giới hạn:** chỉ thay hướng dẫn và thứ tự trình bày, không thay cơ chế lưu dữ liệu. **Người phụ trách:** PM phối hợp thiết kế và kỹ thuật. **Xem lại:** khi đoàn hệ dùng thử đã đủ cửa sổ đo và kiểm tra chất lượng dữ liệu hoàn tất. **Chưa biết:** tác động lâu dài đến việc quay lại sử dụng.

## 4. Thiết lập nhịp discovery

### Duy trì nguồn tín hiệu thay vì chờ một đợt nghiên cứu lớn

Nhóm có thể tổng hợp tín hiệu từ hỗ trợ khách hàng, phỏng vấn, quan sát sử dụng, phản hồi bán hàng và dữ liệu hành vi. Mỗi nguồn có giới hạn riêng. Một khách hàng yêu cầu rất mạnh không đại diện cho toàn bộ thị trường; dữ liệu hành vi cho biết điểm rơi nhưng thường chưa giải thích được động cơ.

Một cách vận hành vừa sức là có người phụ trách tổng hợp tín hiệu trong tuần, gắn với vấn đề đang xét và đưa những bằng chứng có thể đổi quyết định vào phiên discovery. Khi tiếp cận dữ liệu hoặc bản ghi người dùng, chỉ dùng thông tin cần thiết, trong phạm vi được phép; tài liệu chia sẻ rộng nên được loại bỏ thông tin nhận diện không cần thiết.

### Cấu trúc một phiên discovery ngắn

Thay vì cho từng người báo cáo đã làm gì, buổi làm việc có thể đi theo trình tự:

1. Nhắc lại quyết định đang cần đưa ra và mục tiêu liên quan.
2. Xem bằng chứng mới, bao gồm cả bằng chứng trái với giả thuyết đang được ưa thích.
3. Tách điều đã quan sát khỏi cách diễn giải của nhóm.
4. Chọn bất định có rủi ro cao nhất đối với quyết định sắp tới.
5. Chọn cách kiểm tra nhỏ nhất có thể cung cấp thông tin hữu ích.
6. Ghi người phụ trách, phạm vi kiểm tra và thời điểm hoặc điều kiện đọc kết quả.

Ví dụ: nhóm thấy người dùng rời khỏi màn hình nhập thông tin. “Màn hình quá dài” là một cách giải thích, chưa phải sự thật đã được xác nhận. Người dùng cũng có thể thiếu tài liệu, lo lắng về quyền riêng tư hoặc chưa hiểu lợi ích của bước đó. Thử rút ngắn giao diện ngay có thể bỏ lỡ nguyên nhân chính.

### Khi nào chuyển một lựa chọn sang delivery?

Không có mức độ chắc chắn tuyệt đối. Trước một cam kết triển khai đáng kể, nhóm nên đủ rõ về:

- Vấn đề, đối tượng và giá trị kỳ vọng.
- Bằng chứng hiện có và các giả định còn rủi ro.
- Lát cắt nhỏ có thể phát hành hoặc thử nghiệm.
- Giới hạn kỹ thuật, nguồn lực và phụ thuộc quan trọng.
- Chỉ số cần theo dõi, tác dụng phụ cần bảo vệ và khả năng thu thập dữ liệu.
- Người quyết định và điều kiện dừng hoặc xem lại.

Đây là nội dung để đối thoại, không phải cổng duyệt nhiều tầng cho mọi thay đổi. Một sửa lỗi đã rõ nguyên nhân có thể cần rất ít discovery. Một thay đổi mô hình kinh doanh có thể cần nhiều vòng kiểm chứng trước khi đầu tư lớn. Mức bằng chứng cần tương xứng với chi phí sai và khả năng đảo ngược quyết định.

## 5. Thiết lập nhịp delivery

### Quan sát luồng việc, không chỉ hỏi phần trăm hoàn thành

Một bảng delivery hữu ích phải làm rõ được việc nào đang thực sự tiến triển và việc nào đang chờ. Nhóm có thể xem:

- Công việc đã bắt đầu nhưng chưa hoàn tất, thường gọi là WIP; bao gồm cả việc bị chặn hoặc tạm dừng, không chỉ việc đang có người thao tác.
- Tuổi của những hạng mục chưa xong và thời gian bị chặn.
- Thời gian từ lúc bắt đầu làm đến khi hoàn tất theo cùng một định nghĩa.
- Phụ thuộc sắp đến hạn, rủi ro chất lượng và mức sẵn sàng phát hành.

Không cần thu thập mọi chỉ số ngay. Nếu vấn đề chính là hạng mục phải chờ duyệt thiết kế, hãy quan sát hàng chờ đó trước. Đếm nhiều chỉ số nhưng không thay đổi cách làm chỉ tạo thêm việc báo cáo.

### Phân biệt kiểm tra hằng ngày và lập kế hoạch

Kiểm tra hằng ngày hoặc bản cập nhật không đồng bộ trả lời: điều gì cản trở mục tiêu hiện tại, cần ai hỗ trợ, có cần đổi cách phối hợp không. Nó không nên biến thành cuộc họp phê duyệt lại toàn bộ ưu tiên.

Phiên lập kế hoạch hoặc bổ sung việc vào luồng trả lời: nhóm còn sức chứa không, mục nào đủ rõ để bắt đầu, có thể chia nhỏ phần nào và việc mới sẽ đẩy việc nào ra. Nếu một yêu cầu khẩn được đưa vào, phải ghi nhận sự đánh đổi thay vì giữ nguyên mọi cam kết cũ trên giấy.

Giới hạn công việc đang làm giúp nhóm nhìn thấy khi đã hết sức chứa. Giá trị giới hạn phải dựa trên khả năng phối hợp thực tế, không sao chép một con số chung. Khi đã chạm giới hạn, ưu tiên gỡ tắc và hoàn thành trước khi mở thêm nhiều việc.

### Tách hoàn tất, phát hành và đánh giá tác động

| Mốc | Câu hỏi cần trả lời | Bằng chứng tối thiểu minh họa |
|---|---|---|
| Hoàn tất kỹ thuật | Thay đổi có đáp ứng chất lượng đã thống nhất không? | Kiểm thử, xử lý lỗi, khả năng quan sát và tài liệu cần thiết |
| Sẵn sàng phát hành | Có thể đưa đến người dùng an toàn không? | Phạm vi người dùng, truyền thông liên quan, giám sát và phương án thu hồi |
| Đã phát hành | Ai thực sự được tiếp cận thay đổi? | Nhật ký phiên bản, nhóm triển khai và thời điểm kích hoạt |
| Đủ điều kiện đánh giá | Dữ liệu có đủ chín và đáng tin không? | Cửa sổ quan sát hoàn tất, định nghĩa đúng, kiểm tra dữ liệu đạt yêu cầu |

Một bản demo giúp kiểm tra sản phẩm và thu phản hồi, nhưng chưa chứng minh được tác động ngoài thực tế. Tương tự, việc đánh dấu “đã phát hành” không phải lý do để xóa hạng mục khỏi danh sách theo dõi kết quả.

## 6. Thiết lập nhịp đánh giá kết quả

### Chọn nhịp theo thời gian có thể quan sát giá trị

Không phải chỉ số nào cũng đọc theo tuần được. Một lỗi luồng thanh toán cần được phát hiện nhanh; tỷ lệ quay lại sau 30 ngày cần đủ thời gian theo dõi người dùng. Đánh giá chiến lược hoặc phân bổ nguồn lực thường cần phạm vi rộng hơn một lần phát hành.

Vì vậy có thể duy trì ba lớp:

- **Giám sát sau phát hành:** phát hiện lỗi, bất thường dữ liệu và tác dụng phụ để can thiệp kịp thời.
- **Đánh giá kết quả ở cấp sáng kiến:** khi nhóm đã có bằng chứng phù hợp với câu hỏi cần trả lời.
- **Đánh giá mục tiêu và danh mục đầu tư:** xem lại việc tiếp tục, tăng, giảm hoặc chuyển nguồn lực giữa các hướng sản phẩm.

Tần suất họp có thể cố định, nhưng quyền kết luận phải phụ thuộc độ chín của bằng chứng. Được phép ghi “chưa đủ dữ liệu”, kèm lý do, người phụ trách và lần xem lại; không được dùng câu đó để trì hoãn vô thời hạn.

### Chuẩn bị một trang đánh giá

Một trang đánh giá nên chứa:

1. Giả thuyết ban đầu và quyết định nhóm muốn hỗ trợ.
2. Phạm vi phát hành, nhóm người dùng, thời điểm và những thay đổi đồng thời có thể ảnh hưởng.
3. Chỉ số chính với tử số, mẫu số, cửa sổ đo, nguồn và điều kiện loại trừ.
4. Chỉ số bảo vệ, chẳng hạn lỗi, thời gian xử lý hoặc khiếu nại.
5. Kết quả theo nhóm có ý nghĩa, tránh chỉ nhìn số trung bình chung.
6. Phản hồi định tính giúp giải thích hành vi.
7. Độ tin cậy, thiếu hụt dữ liệu và giới hạn suy luận.
8. Đề xuất tiếp theo, người chốt và điều kiện xem lại.

**Tách ba lớp diễn giải:** “số liệu thay đổi” là quan sát; “thay đổi do tính năng” là kết luận nhân quả cần thiết kế đánh giá phù hợp; “nên đầu tư tiếp” còn là lựa chọn về giá trị, chi phí và rủi ro. Không gộp cả ba thành một mũi tên xanh trong báo cáo.

Nếu có thử nghiệm đối chứng, thống nhất trước chỉ số, phân nhóm, thời gian hoặc quy tắc dừng và cách phân tích. Không kết luận thành công chỉ vì nhìn thấy một mức tăng sớm. Nếu chỉ so sánh trước và sau, hãy nêu những yếu tố như nguồn người dùng, mùa vụ hoặc thay đổi khác có thể giải thích kết quả. Trong cả hai trường hợp, nhịp vận hành phải dành chỗ cho việc kiểm tra chất lượng dữ liệu.

### Buổi đánh giá phải đóng bằng quyết định

Các lựa chọn thường gặp gồm:

- Mở rộng có điều kiện khi lợi ích và rủi ro đã được hiểu đủ cho bước mở rộng đó.
- Giữ phạm vi, tiếp tục đo đến một mốc cụ thể.
- Sửa một phần giải pháp và kiểm tra lại giả thuyết liên quan.
- Dừng đầu tư vì bằng chứng không ủng hộ hoặc chi phí cơ hội quá lớn.
- Quay lại tìm hiểu vấn đề vì giả định gốc không còn đứng vững.

Người chịu trách nhiệm sản phẩm cần nối quyết định này với ưu tiên và lộ trình. Nếu cuộc họp kết luận “dừng” nhưng mọi hạng mục liên quan vẫn tiếp tục được kéo vào delivery, vòng phản hồi chưa thực sự hoạt động.

## 7. Một lịch vận hành tích hợp, có thể điều chỉnh

Lịch dưới đây là **một phương án minh họa**, không phải lịch chuẩn áp dụng cho mọi tổ chức. Giả sử nhóm có PM, thiết kế và kỹ thuật làm việc thường xuyên cùng nhau, được hỗ trợ về dữ liệu khi cần.

| Nhịp | Cách tổ chức minh họa | Quyết định hoặc đầu ra chính |
|---|---|---|
| Liên tục | Nhận tín hiệu người dùng và cảnh báo vận hành | Phân loại tín hiệu; xử lý sự cố theo luồng riêng |
| Mỗi ngày làm việc | Cập nhật ngắn không đồng bộ; chỉ trao đổi trực tiếp khi có tắc nghẽn | Ai hỗ trợ, gỡ tắc bằng cách nào, có cần điều chỉnh phối hợp |
| Mỗi tuần | Phiên discovery 45 phút | Giả định ưu tiên, kiểm tra tiếp theo hoặc lựa chọn dừng |
| Mỗi tuần | Phiên xem luồng delivery 30 phút | Bổ sung việc trong sức chứa, giải quyết phụ thuộc và đổi phạm vi |
| Mỗi tuần | Cập nhật bằng văn bản cho các bên liên quan | Tiến triển, thay đổi kỳ vọng, quyết định cần hỗ trợ |
| Theo điều kiện phát hành | Kiểm tra sẵn sàng và kế hoạch giám sát | Có phát hành không, phạm vi nào, ai theo dõi và ai có quyền thu hồi |
| Mỗi hai tuần | Phiên đánh giá kết quả 45 phút | Kết luận về các hạng mục đã đủ dữ liệu; lịch xem lại các hạng mục còn chờ |
| Mỗi tháng | Cải tiến cách làm 45 phút | Một hoặc hai thay đổi quy trình có người phụ trách |
| Theo chu kỳ mục tiêu | Xem lại mục tiêu, ưu tiên và phân bổ nguồn lực | Tiếp tục, tăng, giảm hoặc chuyển đầu tư |

Bốn loại phiên đồng bộ cố định trong ví dụ, gồm discovery hằng tuần, xem delivery hằng tuần, đánh giá kết quả mỗi hai tuần và cải tiến hằng tháng, tương đương khoảng **7 giờ 15 phút mỗi người trong một chu kỳ bốn tuần** nếu người đó tham dự đủ các phiên. Thời gian chuẩn bị, nghiên cứu, trao đổi phát sinh và phiên phát hành chưa nằm trong con số này. Cần tính tổng chi phí thực tế theo người tham gia, không chỉ cộng độ dài lịch họp.

Có thể ghép discovery với đánh giá kết quả nếu cùng thành phần và khối lượng nhỏ, nhưng vẫn phải giữ riêng câu hỏi quyết định của từng phần. Không mời mọi bên liên quan vào mọi nhịp. Người chỉ cần biết kết quả nên nhận bản cập nhật, còn người có thông tin hoặc quyền quyết định thiết yếu mới cần tham gia trực tiếp.

## 8. Phân vai và xử lý ngoại lệ

### Quyền quyết định cần rõ hơn chức danh

PM thường giữ mạch nối giữa mục tiêu, ưu tiên và kết quả; thiết kế góp phần tìm hiểu nhu cầu và kiểm tra trải nghiệm; kỹ thuật làm rõ tính khả thi, chất lượng và cách phát hành; vai trò dữ liệu hỗ trợ định nghĩa đo lường và diễn giải. Hỗ trợ khách hàng, bán hàng hoặc vận hành mang vào các tín hiệu và ràng buộc liên quan.

Cách phân vai cụ thể tùy tổ chức, nhưng cần có thỏa thuận cho ít nhất bốn tình huống:

- Ai chốt ưu tiên trong sức chứa đã được giao cho nhóm?
- Ai quyết định chưa đủ an toàn để phát hành?
- Ai có quyền tạm dừng hoặc thu hồi thay đổi khi có sự cố?
- Khi một quyết định vượt ngân sách, phạm vi hoặc quyền hạn của nhóm, ai xử lý và cần thông tin gì?

Quyền chốt không đồng nghĩa với quyền bỏ qua chuyên môn. Nếu kỹ thuật phát hiện nguy cơ mất dữ liệu, nhóm không nên biến việc phát hành thành cuộc bỏ phiếu chỉ dựa trên mong muốn về tiến độ.

### Không để lịch cố định giữ chân một quyết định khẩn

Nhịp định kỳ phục vụ các quyết định có thể chờ. Sự cố nghiêm trọng, nguy cơ an toàn, dữ liệu hoặc cam kết quan trọng bị ảnh hưởng cần luồng riêng. Thỏa thuận ngoại lệ nên có:

- Điều kiện kích hoạt và kênh báo đúng người.
- Người điều phối, phạm vi quyền hạn và phương án thay thế khi vắng mặt.
- Cách ghi nhận việc đang bị gián đoạn và thông báo lại kỳ vọng.
- Thời điểm đưa phát hiện trở lại discovery hoặc cải tiến delivery.

Không biến mọi yêu cầu “gấp” thành ngoại lệ. Khi yêu cầu được tiếp nhận, phải nêu vì sao cần xử lý ngay và chi phí của việc ngắt công việc hiện tại. Nếu ngoại lệ xuất hiện liên tục, hãy xem lại cách ưu tiên và sức chứa thay vì tăng số cuộc họp chữa cháy.

## 9. Sản phẩm mẫu: cải thiện bước tạo dự án đầu tiên

Toàn bộ dữ kiện trong ví dụ này là **giả định phục vụ học tập**, không phải kết quả của một sản phẩm thực tế.

### Bối cảnh và cách đo

Một sản phẩm quản lý công việc muốn tăng tỷ lệ người dùng mới tạo được dự án đầu tiên trong bảy ngày kể từ lúc đăng ký. Nhóm quan sát một đoàn hệ nền đã đủ bảy ngày: 1.000 tài khoản mới đủ điều kiện, trong đó 400 tài khoản tạo dự án thành công. Tỷ lệ nền là:

```text
Tỷ lệ kích hoạt 7 ngày =
Số tài khoản trong đoàn hệ tạo dự án đầu tiên trong 7 ngày
/ Số tài khoản mới đủ điều kiện trong cùng đoàn hệ

Tỷ lệ nền = 400 / 1.000 = 40%
```

Một tài khoản được tính một lần. Điều kiện đủ tiêu chuẩn và quy tắc loại tài khoản nội bộ, thử nghiệm hoặc tự động phải được định nghĩa trước và giữ nhất quán. Đoàn hệ chưa đủ bảy ngày không được ghép với đoàn hệ đã đủ cửa sổ để kết luận cùng một chỉ số.

Nhóm chọn mục tiêu minh họa là đạt 46% trong một chu kỳ sáu tuần, đồng thời không làm tỷ lệ lỗi tạo dự án xấu đi. Đây là mục tiêu do nhóm giả định lựa chọn, không phải mức cải thiện được bảo đảm. Nhóm cũng chưa thể suy ra kích thước mẫu cần thiết hoặc tính chắc chắn thống kê chỉ từ mục tiêu này.

### Discovery tạo đầu vào cho một lát cắt delivery

Nhóm nghiên cứu các phiên sử dụng được phép quan sát và phỏng vấn một số người mới. Bằng chứng gợi ý một số người không hiểu cách bắt đầu từ trang trống. Nhóm ghi giả thuyết: “Mẫu dự án khởi tạo có thể giúp người dùng mới bắt đầu dễ hơn”. Chưa kết luận rằng mọi trường hợp không kích hoạt đều do trang trống.

Trong phiên discovery tuần đầu, nhóm chọn thử cách trình bày mẫu dự án trước, thay vì xây cả thư viện mẫu. Thiết kế và kỹ thuật cùng tham gia để giới hạn thay đổi, xác định phần dữ liệu cần theo dõi và tránh một bản mẫu chỉ đẹp nhưng không thể phát hành theo phạm vi đã chọn.

Kết quả phiên làm việc gồm: giả thuyết, nhóm người dùng dự kiến, bản thiết kế nhỏ, câu hỏi còn mở và một quyết định chỉ đầu tư vào lát cắt đầu tiên. Những ý tưởng khác được giữ lại, không tự động trở thành cam kết delivery.

### Delivery giữ liên kết tới cách đánh giá

Trong tuần tiếp theo, nhóm xây một lựa chọn tạo dự án từ mẫu, kiểm tra việc ghi nhận tài khoản đủ điều kiện, thao tác bắt đầu và kết quả tạo thành công. Nhóm phân công người theo dõi lỗi sau phát hành và chuẩn bị cách tắt lựa chọn mới nếu có vấn đề.

Khi xem luồng delivery, một phụ thuộc ghi nhận sự kiện đang bị chặn được đưa ra xử lý. Nhóm không bỏ đo lường để kịp ngày demo rồi hứa bổ sung sau, vì thiếu dữ liệu này sẽ làm hỏng khả năng đánh giá giả thuyết. Nếu cần giảm phạm vi, nhóm giảm số mẫu hiển thị thay vì âm thầm bỏ phần kiểm tra dữ liệu thiết yếu.

### Đánh giá theo thời điểm đủ dữ liệu

Giả sử nhóm phát hành theo từng đợt và có đoàn hệ mới gồm 1.000 tài khoản đủ điều kiện đã hoàn thành cửa sổ bảy ngày. Có 460 tài khoản tạo được dự án. Tỷ lệ quan sát là 46%:

```text
Chênh lệch tuyệt đối = 46% - 40% = 6 điểm phần trăm
Mức tăng tương đối = (46% - 40%) / 40% = 15%
```

Không diễn đạt thành “tăng 6%” nếu ý muốn nói tăng sáu điểm phần trăm. Cũng không kết luận rằng mẫu dự án tạo ra toàn bộ mức tăng 15% tương đối, vì đây là so sánh hai đoàn hệ trước và sau, chưa có nhóm đối chứng được mô tả. Nguồn người dùng hoặc yếu tố khác có thể đã thay đổi.

Trong phiên đánh giá, nhóm cần xem dữ liệu có ghi nhận đúng không, cơ cấu người dùng có khác không, lỗi có tăng không và dự án được tạo có tiếp tục được sử dụng không. Việc tạo một dự án cho xong chưa chắc phản ánh người dùng đã nhận được giá trị bền vững.

Quyết định hợp lý có thể là giữ phạm vi triển khai hiện tại, kiểm tra lại khác biệt về nguồn người dùng và thiết kế bước kiểm chứng tiếp theo. Nếu có tín hiệu lỗi nghiêm trọng, xử lý ngay theo luồng sự cố dù chưa tới phiên đánh giá. Nếu cần kết luận tác động nhân quả để đầu tư lớn, nhóm phải chọn thiết kế đánh giá phù hợp thay vì chỉ kéo dài báo cáo trước và sau.

### Vòng phản hồi quay lại ưu tiên

Kết quả không tự động dẫn tới xây thêm nhiều mẫu. Nếu bằng chứng tiếp theo cho thấy người dùng đã tạo dự án nhưng không mời cộng tác viên, nhóm có thể cần tìm hiểu một vấn đề khác trong hành trình. Nhịp vận hành tốt cho phép chuyển ưu tiên theo điều đã học, đồng thời ghi rõ vì sao lộ trình thay đổi.

### Hồ sơ vận hành hoàn chỉnh có thể đem ra áp dụng thử

Dưới đây là sản phẩm đầu ra đã điền cho chính kịch bản trên. Các vai trò, phạm vi triển khai và ngưỡng bảo vệ bổ sung cũng là **giả định học tập**, không phải định mức chung cho mọi sản phẩm. Nhóm gồm PM, thiết kế, trưởng kỹ thuật; một người phân tích dữ liệu hỗ trợ kiểm tra phép đo, không phải dự mọi phiên họp.

**Hợp đồng vận hành phiên bản 1, thử trong bốn tuần đầu của mục tiêu sáu tuần:**

| Nhịp và người chịu trách nhiệm | Đầu vào bắt buộc | Khi nào và ai tham gia | Quyền chốt và đầu ra phải lưu |
|---|---|---|---|
| Discovery, PM giữ hồ sơ | O-01: kích hoạt 7 ngày từ 40% lên mục tiêu 46%; P-03: khó bắt đầu từ trang trống; ghi chú đã bỏ thông tin nhận diện | 45 phút mỗi tuần; PM, thiết kế, trưởng kỹ thuật | PM chốt khoản thử trong nguồn lực đã giao; ghi H-07, bằng chứng thuận/nghịch, người kiểm tra và điều kiện sang delivery |
| Delivery, trưởng kỹ thuật giữ luồng | H-07; D-12: một mẫu khởi tạo; điều kiện chất lượng, sự kiện đo và phụ thuộc | 30 phút mỗi tuần; cùng ba vai trò; cập nhật tắc nghẽn không đồng bộ mỗi ngày làm việc | PM chốt thứ tự ưu tiên, trưởng kỹ thuật chốt mức an toàn kỹ thuật; giới hạn hai hạng mục đã bắt đầu chưa hoàn tất, ghi người gỡ tắc và ngoại lệ sức chứa khi nhận việc khẩn |
| Phát hành R-05, trưởng kỹ thuật phụ trách | Kiểm thử đạt; sự kiện tạo dự án đối soát đúng với dữ liệu nghiệp vụ; có công tắc tắt lựa chọn mới; phân công người theo dõi | Khi đủ điều kiện, không đợi tuần mới; kỹ thuật, PM và người phân tích xác nhận phần liên quan | Trưởng kỹ thuật có quyền chưa phát hành; nếu đạt thì mở cho 20% tài khoản mới đủ điều kiện, ghi thời điểm, phiên bản và danh sách phân nhóm để xác định ai đã tiếp cận |
| Đánh giá V-04, PM phụ trách | R-05; đoàn hệ đã đủ 7 ngày; kiểm tra chất lượng dữ liệu; lỗi tạo dự án; khác biệt nguồn người dùng | 45 phút mỗi hai tuần; ba vai trò chính, người phân tích tham gia khi cần xác minh | PM chốt giữ, mở rộng, sửa hoặc dừng trong phạm vi được giao; lưu quyết định, giới hạn kết luận và điều kiện xem lại, không tự mở rộng theo lịch |
| Cải tiến nhịp, PM điều phối | Thời gian họp thực tế; quyết định bị chậm; hạng mục không được đánh giá | 45 phút cuối chu kỳ bốn tuần; ba vai trò chính | Nhóm chọn một thay đổi quy trình có người phụ trách; PM cập nhật hợp đồng cho chu kỳ kế tiếp |

Giới hạn hai hạng mục áp dụng cho bảng delivery, kể cả việc bị chặn hoặc tạm dừng, không có nghĩa dừng mọi hoạt động khám phá khi bảng đầy. PM chịu trách nhiệm phân bổ sức chứa giữa học hỏi, triển khai và xử lý sự cố. Nếu cần nhận sự cố khi bảng đầy, PM và trưởng kỹ thuật ghi ngoại lệ WIP tạm thời, việc bị gián đoạn và điều kiện quay lại giới hạn; không loại việc tạm dừng khỏi số đếm để che tải thực tế. Nếu người phân tích không thể xác minh dữ liệu, hạng mục chưa được coi là đủ điều kiện đánh giá; trưởng kỹ thuật được chỉ định làm đầu mối tìm người kiểm tra thay thế.

**Quy ước đo và xử lý ngoại lệ:**

- Tỷ lệ kích hoạt dùng một đoàn hệ đăng ký xác định trước: tử số là số tài khoản đủ điều kiện tạo ít nhất một dự án thành công trong 7 ngày kể từ đăng ký; mẫu số là toàn bộ tài khoản đủ điều kiện của đoàn hệ đó. Trong ví dụ, 1.000 tài khoản sau phát hành thuộc phần được cấp quyền tiếp cận R-05 ngay lúc đăng ký theo phân nhóm đã chốt; vẫn tính cả người không mở màn hình hoặc không chọn mẫu, không trộn thêm 80% chưa được triển khai. Loại tài khoản nội bộ, tự động và thử nghiệm theo quy tắc đã ghi trước; không loại người dùng chỉ vì họ không quay lại. Chốt số khi mọi tài khoản trong đoàn hệ đã đủ cửa sổ và việc đối soát dữ liệu hoàn tất.
- Chỉ số bảo vệ là số yêu cầu tạo dự án thất bại chia tổng yêu cầu tạo dự án trong cửa sổ quan sát của nhóm được triển khai. Một tài khoản có thể gửi nhiều yêu cầu nên mẫu số này khác mẫu số kích hoạt. Giả định nền để đối chiếu là 10 lỗi/2.000 yêu cầu = 0,5% với cùng định nghĩa. Ngưỡng cảnh báo minh họa: trên 1% trong cửa sổ 1.000 yêu cầu gần nhất thì tạm dừng triển khai mới và kiểm tra; ít hơn 1.000 yêu cầu chưa cho phép suy ra an toàn chỉ từ tỷ lệ. Khi có một trường hợp mất dữ liệu được xác nhận, trưởng kỹ thuật tắt lựa chọn mới ngay, không chờ đủ yêu cầu hay chờ phiên đánh giá.
- Người trực kỹ thuật tiếp nhận cảnh báo; trưởng kỹ thuật có quyền tắt, người thay thế là kỹ sư trực đã được chỉ định trước. PM ghi thay đổi phạm vi, việc bị hoãn và thông báo trong nhóm. Khôi phục chỉ sau khi kiểm tra sửa lỗi và dữ liệu đạt yêu cầu; sự cố quay lại phiên cải tiến, vấn đề người dùng còn mở quay lại discovery.
- Nếu buổi đánh giá đến khi đoàn hệ mới được 4 ngày, ghi “chưa đủ cửa sổ”; người phân tích đọc lại sau ít nhất 3 ngày và sau kiểm tra dữ liệu, không đổi mẫu số để làm đẹp báo cáo. Lịch họp vẫn có thể dùng để quyết định việc khác đã đủ bằng chứng.

**Bản ghi quyết định V-04 đã điền:**

| Trường | Nội dung ghi nhận |
|---|---|
| Chuỗi truy vết | O-01 → P-03 → H-07 → D-12 → R-05 → V-04; từng bản ghi liên kết tới bằng chứng hoặc hạng mục tương ứng trong công cụ nhóm |
| Thời điểm đọc | Cuối tuần 4; chỉ xét đoàn hệ R-05 đã đủ cửa sổ 7 ngày và được người phân tích xác nhận đối soát đạt |
| Quan sát | Nền: 400/1.000 = 40%; sau phát hành: 460/1.000 = 46%; chênh lệch 6 điểm phần trăm, tăng tương đối 15% |
| Kiểm tra bảo vệ | Nền và sau phát hành đều có 10 lỗi/2.000 yêu cầu = 0,5%; giả định không cửa sổ 1.000 yêu cầu nào vượt 1%, không có mất dữ liệu xác nhận. Chưa thấy tỷ lệ lỗi xấu đi trong dữ liệu này, vẫn tiếp tục giám sát |
| Giới hạn | So sánh trước–sau; chưa tách được ảnh hưởng nguồn người dùng, chưa có kết luận nhân quả và chưa chứng minh giá trị dài hạn |
| Quyết định và quyền chốt | PM giữ mức triển khai 20%, chưa xây thêm thư viện mẫu và chưa tăng phạm vi chỉ vì đã chạm 46% |
| Người làm và điều kiện xem lại | Người phân tích kiểm tra cơ cấu nguồn đăng ký trong tuần 5; thiết kế tìm hiểu việc tiếp tục dùng dự án; PM và kỹ thuật đề xuất phép kiểm chứng phù hợp cho khoản đầu tư kế tiếp. Xem lại cuối tuần 6 nếu các đầu vào này hoàn tất; nếu chưa hoàn tất, ghi rõ phần thiếu và mốc mới |
| Nhánh khẩn | Bất kỳ mất dữ liệu xác nhận nào kích hoạt quyền tắt của kỹ thuật ngay cả khi chỉ số kích hoạt đang tăng |

Nhật ký này không phải quyết định “thành công” cuối cùng. Nó ghi đủ quan sát, trách nhiệm và điều kiện để vòng vận hành tiếp tục mà không biến mục tiêu 46% thành bằng chứng về nguyên nhân.

**Vì sao chọn thiết kế này?**

1. **Gắn điều kiện đọc với tuổi đoàn hệ:** người mới có đủ cơ hội hoàn tất hành vi, tránh kết luận sai chỉ để vừa lịch hai tuần.
2. **Tách quyền đầu tư khỏi quyền an toàn:** PM giữ ưu tiên nhưng không được dùng mục tiêu tăng trưởng để trì hoãn việc tắt thay đổi gây mất dữ liệu.
3. **Giữ một chuỗi truy vết ngắn:** người xem biết vì sao D-12 tồn tại và kết quả nào sẽ đổi quyết định, thay vì coi số lượng mẫu đã xây là thành công.
4. **Giữ phạm vi khi bằng chứng chưa đủ:** triển khai 20% có thể giúp kiểm soát phạm vi vận hành, nhưng tự nó không tạo nhóm đối chứng hay bảo đảm an toàn. Việc mở rộng vẫn cần đánh giá lợi ích, rủi ro và chất lượng bằng chứng riêng.

## 10. Đưa nhịp vận hành vào thực tế mà không tăng gánh nặng

Có thể triển khai theo một chu kỳ thử ngắn do nhóm thống nhất:

**Bước 1: chỉ ra chỗ đang đứt.** Chẳng hạn, nhóm giao đều nhưng không có ai xem lại tác động; hoặc discovery tạo nhiều đề xuất nhưng delivery không hiểu lý do. Chọn một vấn đề đủ cụ thể để đánh giá việc cải tiến.

**Bước 2: xem những nhịp hiện có.** Giữ lại cuộc họp có ích, đổi mục đích hoặc bỏ cuộc trùng lặp. Không cộng thêm toàn bộ lịch mới lên lịch cũ.

**Bước 3: thống nhất hợp đồng vận hành tối thiểu.** Mỗi nhịp có quyết định cần tạo ra, người chịu trách nhiệm, đầu vào, đầu ra và ngoại lệ. Chọn một nơi lưu quyết định mà nhóm đang dùng được.

**Bước 4: thử trong một khoảng thời gian xác định.** Ví dụ, nhóm tự chọn thử bốn tuần. Trong thời gian đó, ưu tiên duy trì chất lượng quyết định hơn việc làm đẹp biểu mẫu.

**Bước 5: đánh giá chính nhịp vận hành.** Xem nó có giảm việc chờ quyết định, giảm làm lại, giúp phát hiện rủi ro sớm hoặc tăng tỷ lệ sáng kiến được xem lại kết quả hay không. Hỏi cả những người phải chuẩn bị và tham dự.

**Bước 6: giữ, sửa hoặc bỏ.** Mỗi lần cải tiến nên chọn ít thay đổi để quan sát được tác động. Nếu một cuộc họp liên tục không có bằng chứng mới hoặc không có quyết định cần thảo luận, có thể thay bằng bản cập nhật hoặc giảm tần suất.

Khi quy mô nhóm thay đổi, giữ nguyên nhu cầu nối quyết định nhưng thay cách tổ chức. Nhóm nhỏ có thể dùng một tài liệu chung và một phiên hằng tuần. Nhiều nhóm phụ thuộc nhau có thể cần một nhịp xử lý phụ thuộc riêng, chỉ tập trung vào quyết định vượt phạm vi một nhóm, không biến thành báo cáo lần lượt toàn bộ công việc.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Discovery chỉ diễn ra khi delivery “rảnh” | Ý tưởng ít được kiểm tra, nhóm làm theo yêu cầu đến trước | Bảo vệ thời gian học hỏi và chọn bất định quan trọng nhất |
| Chỉ PM đi nghiên cứu rồi bàn giao kết luận | Thiết kế và kỹ thuật thiếu ngữ cảnh, giả định khó bị thách thức | Mời đúng vai trò cùng tham gia những hoạt động học hỏi trọng yếu |
| Họp delivery chỉ để báo cáo cho quản lý | Việc chờ và phụ thuộc không được giải quyết | Chuyển trọng tâm sang luồng việc, tắc nghẽn và quyết định hỗ trợ |
| Tính năng ra mắt xong là đóng hồ sơ | Không biết khoản đầu tư có tạo giá trị không | Gắn chủ sở hữu và điều kiện đánh giá ngay trước phát hành |
| Đọc số liệu quá sớm để kịp lịch | Kết luận dựa trên đoàn hệ chưa đủ cửa sổ hoặc dữ liệu lỗi | Ghi rõ trạng thái sẵn sàng của dữ liệu, chỉ chốt khi phù hợp |
| Chỉ đưa tin tốt vào đánh giá | Lộ trình không được sửa dù bằng chứng yếu | Tách quan sát, diễn giải và quyết định; lưu cả bằng chứng trái chiều |
| Mọi quyết định phải chờ một hội đồng | Nhịp làm việc chậm, trách nhiệm bị đẩy ra ngoài nhóm | Phân quyền trong giới hạn rõ, chỉ chuyển cấp phần vượt quyền |
| Đổi quy trình liên tục | Nhóm mất thời gian thích nghi, khó biết thay đổi nào hữu ích | Thử thay đổi có phạm vi và có thời điểm xem lại |

Đừng dùng số lượng cuộc họp, số thử nghiệm hoặc tốc độ hoàn tất công việc làm mục tiêu duy nhất. Khi một chỉ số quy trình trở thành áp lực thành tích, nhóm có thể tối ưu con số bằng cách chia nhỏ việc không cần thiết, chọn kiểm tra quá dễ hoặc tránh vấn đề khó. Luôn đối chiếu với chất lượng sản phẩm, hiểu biết mới và giá trị cho người dùng.

## Bài thực hành

Các tình huống dưới đây độc lập, số liệu đều giả định. Giải lần lượt từ tính toán cơ bản đến ngoại lệ và thiết kế tổng hợp; không cộng dồn đoàn hệ hay nguồn lực giữa các bài.

### Bài 1. Tính chi phí một nhịp vận hành

**Đầu vào:** một chu kỳ đúng bốn tuần; PM, thiết kế và trưởng kỹ thuật đều dự discovery 45 phút mỗi tuần, xem delivery 30 phút mỗi tuần, đánh giá kết quả 45 phút mỗi hai tuần và cải tiến 45 phút một lần trong chu kỳ. Chưa tính nghiên cứu, chuẩn bị, cập nhật không đồng bộ hay phiên phát hành phát sinh.

**Đầu ra:** lập bảng số phiên và tổng phút theo loại; tính tổng giờ mỗi vai trò và tổng giờ-người của ba người. Chỉ ra hai việc nên cập nhật không đồng bộ, đồng thời nêu khi nào cần chuyển sang trao đổi trực tiếp để không bỏ mất quyết định.

### Bài 2. Đọc kết quả khi dữ liệu chưa đủ tuổi

**Đầu vào:** phiên đánh giá thứ Hai có hai nhóm tài khoản mới cùng định nghĩa đủ điều kiện. Nhóm A gồm 800 tài khoản đã đủ 7 ngày, 360 đã tạo dự án trong cửa sổ đó. Nhóm B gồm 400 tài khoản mới đủ 3 ngày, 160 đã tạo dự án. Nền lịch sử cùng định nghĩa là 40%; chưa có thử nghiệm đối chứng. Giả định không có độ trễ xử lý dữ liệu sau khi hết cửa sổ.

**Đầu ra:** tính chỉ số 7 ngày có thể báo cáo ngay; giải thích vì sao không dùng 520/1.200 để kết luận; ghi mốc sớm nhất đọc nhóm B, hai phép kiểm tra dữ liệu và một bản ghi quyết định ngắn có chủ sở hữu, giới hạn suy luận và điều kiện xem lại. Không được tự thêm chuyển đổi tương lai cho nhóm B.

### Bài 3. Xử lý sự cố ngoài lịch

**Đầu vào:** chiều thứ Năm xác nhận sáu trường hợp mất dữ liệu dự án sau phát hành; phiên đánh giá định kỳ là thứ Hai. Hợp đồng quy định một trường hợp mất dữ liệu xác nhận đã đủ để trưởng kỹ thuật tắt lựa chọn mới; kỹ sư trực là người thay thế. Bảng delivery có bốn hạng mục đang làm, đúng giới hạn bốn; xử lý sự cố cần mở một hạng mục khẩn mới. PM muốn đợi thứ Hai vì chỉ số kích hoạt đang tốt.

**Đầu ra:** viết trình tự xử lý, quyền chốt, cách nhận việc khẩn mà không âm thầm vượt giới hạn, điều kiện khôi phục và nội dung tối thiểu của bản ghi sau sự cố. Phân biệt việc phải làm ngay với việc đưa vào phiên cải tiến.

### Bài 4. Chọn kiểm chứng trước khi cam kết delivery

**Đầu vào:** nhóm có mười ghi chú phỏng vấn được phép sử dụng: sáu người lo không rõ dữ liệu nào được thu, bốn người không tìm thấy nút bắt đầu. Một bên liên quan muốn xây bảng điều khiển mới, ước tính năm ngày kỹ thuật; nhóm chỉ có hai ngày cho discovery trước quyết định phân bổ tiếp theo. Chưa có bằng chứng bảng điều khiển giải quyết hai vấn đề đã ghi nhận.

**Đầu ra:** tách hai quan sát khỏi hai giả thuyết; chọn một bất định ưu tiên và giải thích giới hạn của mẫu phỏng vấn; lập kế hoạch kiểm chứng vừa hai ngày có đầu vào, người làm, dấu hiệu sẽ đổi quyết định, quyền chốt và nhánh quay lại tìm hiểu. Không tự viết kết quả kiểm chứng khi chưa thực hiện.

### Bài 5. Thiết kế nhịp tích hợp dưới giới hạn thời gian

**Đầu vào:** một nhóm khác có PM, thiết kế và trưởng kỹ thuật, muốn tăng tỷ lệ hoàn tất cài đặt trong 14 ngày từ 35% lên mục tiêu 42% trong sáu tuần. Đoàn hệ nền đã đủ cửa sổ có 350/1.000 tài khoản hoàn tất. Sự kiện đo luồng mới chỉ sẵn sàng cuối tuần 1, nhóm chưa được phép phát hành thay đổi này trước khi kiểm tra đo lường đạt. Quyết định thường bị bỏ sót là có nên đầu tư tiếp sau lần phát hành. Ngân sách đồng bộ cố định tối đa sáu giờ mỗi người trong bốn tuần; thời gian ứng phó sự cố là phát sinh phải ghi riêng. Không bắt buộc dùng Scrum, sprint hay công cụ cụ thể.

**Đầu ra:** nộp một hợp đồng vận hành và lịch bốn tuần gồm sáu phần:

1. Ghi mục tiêu đã cho và quyết định thường bị bỏ sót; chỉ rõ người chịu trách nhiệm nối chúng với lộ trình.
2. Thiết kế một nhịp discovery, một nhịp delivery và một nhịp đánh giá kết quả. Với mỗi nhịp, ghi mục đích, chủ trì, quyền chốt, người tham gia, đầu vào, tần suất, đầu ra và ngoại lệ.
3. Nêu cách một vấn đề đi từ discovery sang delivery và điều kiện nào buộc nhóm quay lại tìm hiểu.
4. Định nghĩa chỉ số kết quả với tử số, mẫu số và cửa sổ 14 ngày; chọn một chỉ số bảo vệ. Giải thích khi nào dữ liệu đủ điều kiện để đọc.
5. Lập lịch bốn tuần, tính thời gian đồng bộ theo từng vai trò trong giới hạn sáu giờ và chỉ ra việc gì xử lý không đồng bộ. Cho biết cách thay cuộc họp thiếu bằng chứng mà vẫn giữ quyền quyết định.
6. Viết bản ghi quyết định sau phát hành theo các trường đã biết, để kết quả chưa có ở trạng thái “chưa đủ dữ liệu”, kèm người phụ trách và điều kiện xem lại; không điền số liệu thành công giả định.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–5 sau khi tự giải</summary>

**Bài 1.**

| Loại phiên | Số phiên trong bốn tuần | Tổng phút mỗi người |
|---|---:|---:|
| Discovery | 4 | 180 |
| Delivery | 4 | 120 |
| Đánh giá kết quả | 2 | 90 |
| Cải tiến | 1 | 45 |
| Tổng | 11 | 435 |

435 phút = 7 giờ 15 phút cho mỗi vai trò; ba người dùng 1.305 phút-người = **21 giờ 45 phút-người**. Đây chưa phải toàn bộ chi phí vận hành vì đầu vào đã loại thời gian chuẩn bị và phát sinh. Trạng thái công việc và bản tóm tắt kết quả có thể cập nhật không đồng bộ; chuyển sang trao đổi trực tiếp khi tắc nghẽn cần phối hợp hoặc có bất đồng ảnh hưởng quyết định. Không bỏ phiên quyết định chỉ vì đã gửi một báo cáo.

**Bài 2.** Chỉ nhóm A đủ cửa sổ: 360/800 = **45%**, cao hơn nền năm điểm phần trăm. 520/1.200 trộn tài khoản có bảy ngày cơ hội với tài khoản mới có ba ngày nên không phải tỷ lệ kích hoạt 7 ngày có thể so sánh. Nhóm B sớm nhất đọc vào thứ Sáu, sau bốn ngày nữa, nếu tất cả tài khoản đã đủ cửa sổ và kiểm tra dữ liệu đạt; chưa thể biết tử số cuối cùng của B.

Hai phép kiểm tra: đối soát thời điểm đăng ký và mốc thành công để loại sự kiện nằm ngoài cửa sổ; kiểm tra mã tài khoản duy nhất cùng quy tắc loại nội bộ/thử nghiệm để tránh đếm trùng hoặc đổi mẫu số. Bản ghi mẫu: “PM giữ phạm vi hiện tại, chưa tuyên bố tác động nhân quả từ mức 45% trước–sau. Người phân tích chốt đoàn hệ B vào thứ Sáu sau kiểm tra và xem khác biệt nguồn đăng ký. PM xem lại khi có báo cáo này; sự cố bảo vệ vẫn xử lý ngay.” Chưa có dữ kiện bảo vệ nên không được mặc định chúng đều đạt.

**Bài 3.** Báo người trực và trưởng kỹ thuật, kích hoạt quyền tắt ngay; nếu trưởng kỹ thuật vắng thì kỹ sư trực hành động theo ủy quyền. Sáu trường hợp vượt điều kiện “một trường hợp xác nhận”, không cần đợi thứ Hai hoặc dùng chỉ số kích hoạt để phủ quyết quyền an toàn. Ghi phạm vi ảnh hưởng, lưu bằng chứng cần thiết và hạn chế thông tin nhận diện theo quyền truy cập.

PM và trưởng kỹ thuật ghi quyết định ngoại lệ khẩn: tạm cho WIP tổng bằng năm khi nhận hạng mục sự cố, không kéo thêm việc thường và quay lại giới hạn bốn khi việc khẩn hoàn tất. Có thể chuyển người từ một việc thường sang xử lý sự cố, nhưng việc thường bị tạm dừng vẫn thuộc WIP, phải hiện trên bảng với lý do, chủ sở hữu và kỳ vọng cập nhật; không đổi trạng thái để làm giảm số đếm giả tạo. Ngoại lệ sức chứa phải minh bạch, không trì hoãn hành động ngăn mất dữ liệu chỉ để giữ con số bốn. Khôi phục chỉ sau khi nguyên nhân đã được xử lý, kiểm thử tình huống gây lỗi đạt, phạm vi dữ liệu bị ảnh hưởng được kiểm tra và trưởng kỹ thuật xác nhận đủ an toàn. PM ghi người xử lý, thời điểm tắt/khôi phục, tác động, việc hoãn và quyết định tiếp theo. Sau ổn định, phiên cải tiến xem vì sao phòng ngừa/giám sát chưa phát hiện sớm và giao hành động; không trì hoãn hành động ngăn thiệt hại để chờ buổi này.

**Bài 4.** Hai quan sát là “6/10 người phỏng vấn lo về dữ liệu” và “4/10 người không tìm thấy nút bắt đầu”; chúng mô tả mẫu đã gặp, không phải tỷ lệ toàn bộ thị trường. Hai giả thuyết có thể là “giải thích rõ mục đích thu dữ liệu giúp người đang lo hoàn tất bước đó” và “đặt nút bắt đầu dễ nhận thấy giúp người đang lạc hướng tiếp tục”. Chưa có quan sát nào chứng minh phải xây bảng điều khiển.

Một lựa chọn hợp lý là kiểm tra rào cản về dữ liệu trước vì nó ảnh hưởng cả niềm tin và điều kiện tham gia, đồng thời kiểm tra được bằng mẫu thử nhỏ. Ngày 1, PM và thiết kế rà bằng chứng, tách vấn đề khỏi diễn giải, cùng kỹ thuật xác nhận mô tả đúng việc thu dữ liệu và tạo mẫu giải thích ngắn. Ngày 2, thiết kế thử với một số người đã đồng ý tham gia, chẳng hạn ba người có mối lo tương tự; kỹ thuật quan sát phiên liên quan, PM ghi bằng chứng thuận và nghịch. Đây là kế hoạch đề xuất, chưa phải kết quả.

Trước phiên thử, ghi dấu hiệu đổi quyết định: người tham gia có diễn đạt đúng dữ liệu và mục đích, còn vướng mắc nào cản trở tiếp tục, có phát hiện sai khác giữa lời giải thích và xử lý thực tế không. Nếu còn hiểu nhầm hoặc chưa rõ việc thu dữ liệu có phù hợp hay không thì quay lại tìm hiểu, không chuyển bản giải thích sang delivery chỉ vì hết hai ngày. Nếu bằng chứng hỗ trợ một lát cắt nhỏ và các ràng buộc được xử lý, PM có thể chốt thử giới hạn sau khi kỹ thuật xác nhận khả thi và có kế hoạch đo. Ba phiên thử không ước lượng tác động quần thể và chưa đủ để cam kết bảng điều khiển năm ngày.

**Bài 5.** Một phương án đạt giới hạn là dùng lịch sau cho cả ba vai trò:

| Nhịp | Lịch bốn tuần | Tổng phút mỗi người |
|---|---|---:|
| Discovery | 45 phút mỗi tuần | 180 |
| Delivery | 30 phút vào tuần 1 và 3; cập nhật luồng không đồng bộ hằng ngày làm việc | 60 |
| Đánh giá kết quả | 45 phút vào tuần 2 và 4 | 90 |
| Cải tiến | 30 phút tuần 4 | 30 |
| Tổng | Giữ việc phát sinh ngoài lịch trong sổ theo dõi riêng | 360 |

360 phút = **6 giờ mỗi người**, tổng 18 giờ-người. Phiên tuần 2 có thể chốt “chưa đủ dữ liệu, giữ phạm vi” và kiểm tra tiến độ đo lường, không buộc kết luận tỷ lệ 14 ngày. Nếu không có quyết định mới, gửi bản cập nhật thay phiên đó; sáu giờ là trần, không phải chỉ tiêu phải dùng hết. Theo dõi riêng thời gian chuẩn bị và phát sinh để không nhầm lịch đạt trần với tổng tải thực tế đã phù hợp.

Hợp đồng tối thiểu đã điền:

| Nhịp | Mục đích, người giữ và quyền chốt | Đầu vào | Đầu ra và ngoại lệ |
|---|---|---|---|
| Discovery, ba vai trò cùng tham gia theo lịch trên | PM giữ hồ sơ và chốt thử trong phạm vi; thiết kế dẫn kiểm chứng, kỹ thuật xác nhận ràng buộc | Mục tiêu 35% → 42%, bằng chứng vướng mắc cài đặt, giả định rủi ro | Chọn một kiểm tra nhỏ, người làm và tiêu chí đổi quyết định; quay lại tìm hiểu nếu vấn đề hoặc phép đo chưa rõ |
| Delivery, cùng ba vai trò | Trưởng kỹ thuật giữ luồng và chốt an toàn, PM chốt thứ tự ưu tiên | Lát cắt có cơ sở, phụ thuộc sự kiện đo cuối tuần 1, điều kiện chất lượng | Việc được kéo trong sức chứa, người gỡ tắc, kế hoạch phát hành; không phát hành trước khi đo lường đạt; sự cố được xử lý ngay bởi người trực kỹ thuật theo ủy quyền |
| Đánh giá, cùng ba vai trò | PM giữ quyết định đầu tư và cập nhật lộ trình | Đoàn hệ tiếp cận thay đổi, đủ 14 ngày, dữ liệu đã đối soát, chỉ số bảo vệ | Tiếp tục/sửa/dừng hoặc chờ có điều kiện; phát hiện mất dữ liệu chuyển ngay người trực, không đợi kỳ tiếp theo |

Mẫu số là các tài khoản đủ điều kiện trong đoàn hệ đăng ký đã định nghĩa; tử số là tài khoản trong đoàn hệ hoàn tất cài đặt trong 14 ngày kể từ đăng ký, mỗi tài khoản một lần. Dữ liệu đủ đọc khi toàn bộ đoàn hệ đủ 14 ngày và đối soát đạt, không phải ngay khi sự kiện đo được tạo cuối tuần 1. Chọn chỉ số bảo vệ là lỗi cài đặt trên tổng lượt thử, kèm quy tắc tắt ngay khi có mất dữ liệu xác nhận; cần thống nhất thêm ngưỡng lỗi phù hợp trước phát hành, không tự lấy 42% làm ngưỡng bảo vệ.

Nếu phát hành ở đầu tuần 2, chỉ đoàn hệ có đủ thời gian quan sát vào tuần 4 mới được đưa vào đánh giá; tài khoản gia nhập muộn hơn tiếp tục chờ. Bản ghi phù hợp khi chưa có dữ liệu là: “PM chưa chốt đầu tư mở rộng; kết quả luồng mới chưa đủ cửa sổ. Trưởng kỹ thuật kiểm tra sự kiện và phạm vi phát hành; PM tổng hợp báo cáo cho phiên tuần 4, chỉ kết luận trên đoàn hệ đã đủ 14 ngày và có dữ liệu bảo vệ. Nếu chưa đạt thì ghi phần thiếu, người xử lý và mốc theo ngày hoàn tất cửa sổ.”

Một thiết kế thuyết phục giữ cùng mục tiêu xuyên suốt ba luồng, không chỉ có ba cuộc họp mang tên khác nhau. Thử bỏ một cuộc họp: nếu không mất quyết định hay cơ chế phối hợp cần thiết nào, có thể chưa cần cuộc họp đó; nếu mất, phải chỉ rõ điều nó bảo vệ và cách thay thế. Điều này giữ nhịp phục vụ giá trị thay vì phục vụ lịch họp.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao số cuộc phỏng vấn không đủ để kết luận discovery đã tạo giá trị?
2. “Hoàn tất kỹ thuật”, “đã phát hành” và “đủ điều kiện đánh giá” khác nhau ở bằng chứng nào?
3. Nếu kết quả quan trọng chỉ xuất hiện sau 30 ngày, có nên bỏ toàn bộ nhịp kiểm tra hằng tuần không? Vì sao?
4. Vì sao chỉ PM nghiên cứu rồi bàn giao kết luận có thể làm chậm cả discovery lẫn delivery?
5. Tăng từ 40% lên 46% là tăng bao nhiêu điểm phần trăm, bao nhiêu phần trăm tương đối; có đủ để khẳng định nguyên nhân là tính năng mới không?
6. Khi nào thay một phiên họp bằng cập nhật không đồng bộ là hợp lý và cần giữ lại điều kiện gì?

### Đáp án gợi ý tự kiểm tra

<details>
<summary>Mở đáp án Câu 1–6 sau khi tự trả lời</summary>

1. Phỏng vấn là hoạt động, còn giá trị cần thể hiện ở bất định đã giảm và quyết định đã đổi hoặc được củng cố bằng chứng. Nhiều phiên lặp lại cùng ý mà không kiểm tra giả định quan trọng có thể không giúp chọn đầu tư tốt hơn.
2. Hoàn tất kỹ thuật cần bằng chứng đạt chất lượng đã thống nhất; đã phát hành cần biết ai thật sự được tiếp cận thay đổi và khi nào; đủ đánh giá cần thêm cửa sổ quan sát và dữ liệu đáng tin. Đạt mốc trước không tự động đạt mốc sau.
3. Không. Nhịp tuần vẫn giúp kiểm tra sự cố, dữ liệu, phụ thuộc hoặc chỉ báo sớm đã được phân biệt rõ; kết quả 30 ngày chỉ kết luận trên đoàn hệ đã đủ tuổi. Tần suất điều phối khác thời gian cần để quan sát giá trị.
4. Thiết kế và kỹ thuật mất ngữ cảnh quan sát, khó thách thức giả định và phát hiện ràng buộc sớm, nên dễ hiểu sai hoặc làm lại. Cùng tham gia hoạt động học hỏi quan trọng giúp giải quyết đánh đổi trước khi cam kết, không có nghĩa mọi người phải dự mọi cuộc phỏng vấn.
5. Sáu điểm phần trăm; tăng tương đối là 6/40 = 15%. Chỉ biết hai tỷ lệ chưa xác định tác động nhân quả, độ chắc chắn hay tác dụng phụ; cần thiết kế đánh giá phù hợp và kiểm tra những thay đổi đồng thời.
6. Hợp lý khi không có bất đồng cần thảo luận, quyết định trong phạm vi đã phân quyền có thể chốt qua tài liệu và không mất cơ hội phối hợp. Vẫn phải giữ đầu vào, người có quyền chốt, hạn phản hồi, nơi lưu quyết định và kênh chuyển sang đồng bộ hoặc xử lý khẩn nếu có rủi ro.

</details>

## Checklist nghiệm thu

- [ ] Mỗi nhịp discovery, delivery và đánh giá đều nêu một quyết định cụ thể, không chỉ có tên cuộc họp.
- [ ] Hợp đồng từng nhịp có đầu vào, chủ trì, quyền chốt, người tham gia, tần suất, đầu ra và ngoại lệ.
- [ ] Có thể truy từ một hạng mục đang làm tới vấn đề người dùng, giả thuyết, mục tiêu và hồ sơ đánh giá tương ứng.
- [ ] Quyền dừng hoặc thu hồi được giao cho người cụ thể, có người thay thế khi vắng và không phải chờ phiên định kỳ.
- [ ] Mỗi chỉ số kết quả ghi rõ tử số, mẫu số, đoàn hệ, cửa sổ đo, nguồn và điều kiện loại trừ đã thống nhất.
- [ ] Các đoàn hệ chưa đủ tuổi được gắn trạng thái chờ, có người phụ trách và mốc đọc lại, không trộn để kết luận cùng chỉ số.
- [ ] Chỉ số bảo vệ có cách đo, điều kiện kích hoạt hành động và người nhận cảnh báo trước khi phát hành.
- [ ] Hồ sơ phân biệt kiểm thử đạt, sẵn sàng phát hành, đã tiếp cận người dùng và đủ điều kiện đánh giá.
- [ ] Lịch đồng bộ đã tính theo từng vai trò và giờ-người; thời gian chuẩn bị, nghiên cứu và sự cố được theo dõi riêng.
- [ ] Yêu cầu khẩn ghi rõ việc bị tạm dừng, tác động đến cam kết và chính sách ngoại lệ WIP có điều kiện kết thúc; việc tạm dừng vẫn được tính trong WIP.
- [ ] Bản ghi sau phát hành tách quan sát khỏi kết luận nhân quả, chốt hành động cùng chủ sở hữu và điều kiện xem lại.
- [ ] Hồ sơ nghiên cứu chia sẻ đúng quyền, bỏ thông tin nhận diện không cần thiết và nhịp vận hành có ngày đánh giá để giữ, sửa hoặc bỏ.

## Tài liệu tham khảo

- [The Scrum Guide, tài liệu chính thức của Ken Schwaber và Jeff Sutherland](https://scrumguides.org/scrum-guide.html): tra các phần về tính minh bạch, kiểm tra, thích nghi, Sprint Review và Sprint Retrospective để phân biệt đánh giá kết quả với cải tiến cách làm.
- [The Kanban Guide, trang tài liệu chính thức](https://kanbanguides.org/): tra định nghĩa luồng công việc, kiểm soát WIP và các thước đo luồng để thiết kế nhịp delivery dựa trên tắc nghẽn thay vì báo cáo phần trăm hoàn thành.
- [Scrum.org, nhà phát hành Evidence-Based Management Guide](https://www.scrum.org/): tìm tài liệu “Evidence-Based Management Guide”, tra cách nối mục tiêu, giá trị, giả thuyết và học hỏi bằng bằng chứng; dùng để thiết kế câu hỏi cho nhịp đánh giá kết quả.

Các nguồn trên là tài liệu gốc để đối chiếu từng khía cạnh, không phải yêu cầu mọi nhóm phải áp dụng Scrum hoặc toàn bộ Kanban. Lịch, vai trò và ngưỡng trong sản phẩm mẫu vẫn là thiết kế minh họa cần điều chỉnh theo bối cảnh nhóm.
