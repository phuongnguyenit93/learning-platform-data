# Tư duy hệ thống, tư duy phản biện và ra quyết định dựa trên bằng chứng

Một quy trình chạy nhanh hơn ở một bước chưa chắc đã tốt hơn đối với toàn bộ tổ chức. Một biểu đồ giảm sau khi triển khai cũng chưa đủ chứng minh chính thay đổi đó tạo ra kết quả. BA cần nhìn được các phần liên quan, kiểm tra lập luận và lựa chọn hành động phù hợp với bằng chứng hiện có.

Trong module BUSINESS_ANALYSIS, ba năng lực này hỗ trợ từ khảo sát nhu cầu đến mô hình hóa BPMN, diễn đạt quy tắc DMN, đối soát SQL, lựa chọn phương án và đánh giá giá trị sau thay đổi. Chúng giúp BA trả lời ba câu hỏi nối tiếp: **hệ thống đang vận hành ra sao, điều ta tin có cơ sở đến đâu, và nên làm gì tiếp theo?**

Sau bài học, bạn có thể:

- Xác định ranh giới hệ thống và nhận ra tác động ngoài bước đang được cải tiến.
- Phân biệt dữ kiện, giả thuyết, suy luận và quyết định.
- Kiểm tra chất lượng bằng chứng, định nghĩa chỉ số và những cách giải thích khác.
- Đề xuất quyết định có điều kiện, cách kiểm chứng và thời điểm xem xét lại.

## 1. Ba năng lực bổ sung cho nhau

| Năng lực | Trọng tâm | Câu hỏi BA nên đặt |
|---|---|---|
| Tư duy hệ thống | Các thành phần, quan hệ, ranh giới, luồng và tác động theo thời gian | Nếu thay đổi bước này, công việc hoặc rủi ro sẽ chuyển sang đâu? |
| Tư duy phản biện | Độ chặt chẽ của phát biểu, giả định, nguồn và cách suy luận | Điều gì hỗ trợ kết luận này; bằng chứng nào có thể khiến ta đổi ý? |
| Ra quyết định dựa trên bằng chứng | Kết hợp dữ liệu đáng tin, bối cảnh, mục tiêu và đánh đổi để chọn hành động | Với mức chắc chắn hiện tại, lựa chọn nào hợp lý và cần kiểm chứng thêm gì? |

Tư duy phản biện không đồng nghĩa luôn phản đối. Tư duy hệ thống không đòi hỏi mô hình mọi thứ trong tổ chức. Ra quyết định dựa trên bằng chứng cũng không có nghĩa chờ đến khi biết chắc hoàn toàn. Mục tiêu là lập luận rõ và hành động phù hợp với mức độ hiểu biết.

## 2. Tư duy hệ thống: nhìn luồng giá trị và quan hệ

### 2.1. Xác định hệ thống theo câu hỏi cần giải quyết

Giả sử tổ chức muốn cải thiện quy trình phiếu đề nghị chi. Nếu câu hỏi là “vì sao người duyệt xử lý chậm”, ranh giới ban đầu có thể nằm ở khâu giao và duyệt. Nhưng nếu mục tiêu là rút ngắn hành trình của người đề nghị, phải xem cả tiếp nhận, sửa dữ liệu, bổ sung chứng từ và giao lại.

Các thành phần cần nhận diện gồm:

- **Con người và vai trò:** người đề nghị, người kiểm tra, trưởng bộ phận, giám đốc, chủ quy trình.
- **Thông tin:** số tiền, chứng từ, mã phiếu, trạng thái, thời điểm giao và bắt đầu xử lý.
- **Quy tắc:** điều kiện hợp lệ, điều kiện đủ chứng từ và phân cấp thẩm quyền.
- **Công cụ:** biểu mẫu, hệ thống quản lý phiếu, thông báo và nhật ký.
- **Các luồng:** công việc, thông tin phản hồi và dữ liệu phục vụ đo lường.

Không phải tất cả vai trò kiểm tra hoặc công cụ trên đều đã tồn tại. Đây là danh sách gợi ý khảo sát; phải xác nhận tổ chức thực tế trước khi mô tả thành hiện trạng.

### 2.2. Dùng đúng quan hệ và thứ tự nghiệp vụ

Tình huống giả lập có các quy tắc bắt buộc:

1. Trước tiên, số tiền phải là **số nguyên dương**.
2. Nếu số tiền hợp lệ nhưng thiếu chứng từ, **trả lại để bổ sung trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ và đủ chứng từ, dưới **20.000.000 đồng**, thuộc trưởng bộ phận.
4. Phiếu hợp lệ và đủ chứng từ, từ **20.000.000 đồng**, thuộc giám đốc.
5. Theo dõi **thời gian chờ** và **tỷ lệ sai cấp**.

```text
Người đề nghị gửi phiếu
  → Kiểm tra số tiền
      Không phải số nguyên dương: chưa chuyển duyệt
      Hợp lệ: kiểm tra chứng từ
          Thiếu: trả lại bổ sung, chưa chọn cấp
          Đủ: chọn cấp theo ngưỡng tiền
              Dưới 20.000.000: trưởng bộ phận
              Từ 20.000.000: giám đốc
  → Giao xử lý và ghi nhận thời điểm
  → Theo dõi kết quả, đối chiếu và cải tiến
```

Bài chưa quy định chi tiết cách sửa và gửi lại sau khi dữ liệu số tiền bị báo lỗi. Đó là câu hỏi cần làm rõ, không làm thay đổi việc phiếu đó chưa đủ điều kiện chuyển duyệt.

Một phiếu 25.000.000 đồng thiếu chứng từ phải quay về bổ sung, không đi ngay tới giám đốc. Đúng 20.000.000 đồng và đủ chứng từ thì thuộc giám đốc. Các ví dụ này cho thấy quy tắc không chỉ là một ngưỡng số; còn có điều kiện tiên quyết và thứ tự áp dụng.

### 2.3. Nhận diện tối ưu cục bộ và tác động ngoài dự kiến

Nếu chỉ đo thời gian chờ tại cấp duyệt, một cách giảm số phiếu đi vào hàng chờ là trả lại nhiều phiếu hơn. Chỉ số tại cấp duyệt có thể tốt lên trong khi người đề nghị phải bổ sung nhiều lần và hành trình tổng thể dài hơn.

Điều này không có nghĩa mọi lần trả lại đều sai. Phiếu thiếu chứng từ cần được trả lại theo quy tắc. Câu hỏi hệ thống là: hồ sơ thiếu vì người đề nghị chưa được hướng dẫn rõ, danh mục chứng từ không nhất quán hay biểu mẫu chưa hỗ trợ đúng?

Một quan hệ cần kiểm chứng có thể là:

```text
Hướng dẫn chứng từ chưa rõ
  → Nhiều phiếu thiếu hồ sơ
  → Nhiều lượt trả lại và hỏi đáp
  → Tăng công việc của người đề nghị và người tiếp nhận
  → Có thể làm tăng thời gian toàn hành trình
```

Các mũi tên ở đây là giả thuyết về tác động, chưa phải kết luận nhân quả đã được chứng minh. BA cần quan sát quy trình, phỏng vấn và đối chiếu dữ liệu để kiểm tra.

Ngoài ra, thay đổi ở đầu vào có thể tạo hiệu ứng trễ. Hướng dẫn mới có thể làm giảm phiếu thiếu chứng từ sau một thời gian, trong khi hàng chờ hiện tại vẫn lớn do hồ sơ tồn. Không nên đánh giá toàn bộ hiệu quả chỉ bằng vài giờ đầu sau triển khai.

## 3. Tư duy phản biện: kiểm tra phát biểu và lập luận

### 3.1. Tách bốn loại nội dung

| Loại | Ví dụ | Cách xử lý |
|---|---|---|
| Dữ kiện quan sát | Trong tập đo có 20 phiếu đã giao và một phiếu sai cấp | Kiểm tra nguồn, cách đếm và khả năng tái lập |
| Giả thuyết | Giao sai cấp là nguyên nhân chính gây chờ | Nêu bằng chứng cần có để kiểm chứng hoặc bác bỏ |
| Suy luận | Nếu mọi điều kiện khác tương đương, giảm giao sai có thể giảm một phần chờ | Ghi rõ điều kiện và giới hạn của suy luận |
| Quyết định | Thử nghiệm giao cấp tự động ở một phạm vi đã thống nhất | Ghi người quyết định, lý do, phạm vi và kế hoạch đánh giá |

Một chuỗi lập luận thường sai ở bước chuyển từ dữ kiện sang kết luận. Ví dụ: “tỷ lệ sai cấp giảm, nên giải pháp đã giảm toàn bộ thời gian xử lý” bỏ qua nhiều khâu chưa được đo.

### 3.2. Hỏi về nguồn và ý nghĩa của bằng chứng

Trước một con số, hãy kiểm tra:

- Nguồn nào tạo dữ liệu, vào thời điểm nào và cho mục đích gì?
- Một dòng đại diện cho một phiếu, một lần giao hay một sự kiện?
- Các mã định danh có đủ để loại bản ghi gửi trùng không?
- Trạng thái đã hoàn tất và đang chờ được phân biệt thế nào?
- Tập đo có thiếu nhóm nào hoặc chỉ chọn các trường hợp dễ xử lý không?
- Định nghĩa chỉ số có thay đổi giữa hai kỳ không?
- Người khác có thể tái lập kết quả từ cùng nguồn và cùng quy tắc không?

Một bản xuất dữ liệu nhiều dòng không tự động đáng tin hơn lời kể của người dùng. Dữ liệu có thể thiếu sự kiện hoặc dùng sai định nghĩa; lời kể có thể giúp tìm hiện tượng nhưng chưa đại diện cho toàn bộ. Cần chọn và kết hợp nguồn phù hợp với câu hỏi.

### 3.3. Tìm cách giải thích khác

Nếu thời gian chờ giảm sau một thay đổi, ngoài tác động của giải pháp còn có thể có:

- Khối lượng hoặc độ phức tạp phiếu thay đổi.
- Thay đổi nhân sự, lịch làm việc hoặc số người duyệt.
- Các phiếu còn chờ chưa được đưa vào thống kê.
- Mốc bắt đầu đo bị chuyển sang thời điểm muộn hơn.
- Nhiều phiếu bị trả lại nên không đi vào mẫu số tại cấp duyệt.
- Một nhóm phiếu lớn hoàn tất sau ngày chốt dữ liệu.

Không cần coi tất cả khả năng này đều đúng. Hãy xác định khả năng nào hợp lý trong bối cảnh, dữ liệu nào có thể phân biệt chúng và ưu tiên kiểm tra khả năng có ảnh hưởng lớn đến quyết định.

### 3.4. Kiểm soát thiên lệch trong công việc BA

**Chỉ tìm bằng chứng ủng hộ phương án đã thích:** viết trước điều gì sẽ khiến nhóm đổi ý, rồi chủ động tìm trường hợp đó.

**Dựa quá nhiều vào một sự cố vừa xảy ra:** dùng sự cố làm điểm bắt đầu khảo sát, sau đó kiểm tra tần suất và mức độ trong tập rộng hơn.

**Tin ý kiến vì người nói có chức danh cao:** phân biệt quyền ra quyết định với chất lượng bằng chứng về hiện trạng.

**Chỉ dùng số trung bình:** xem thêm số lượng, phân bố, nhóm phiếu và các trường hợp chờ lâu khi dữ liệu cho phép.

**Đổi cách đo để đạt mục tiêu:** khóa định nghĩa chỉ số và báo rõ mọi thay đổi. Nếu chỉ số được cải thiện bằng cách thay mẫu số, người đọc cần biết để đánh giá đúng.

## 4. Ra quyết định dựa trên bằng chứng

### 4.1. Xác định quyết định trước khi thu thập thêm dữ liệu

“Cần phân tích dữ liệu” là một yêu cầu quá rộng. Một câu hỏi có thể hành động là:

> Có nên mở rộng cách giao cấp duyệt đang thử nghiệm, hay tiếp tục thử nghiệm có giới hạn và xử lý các điểm thiếu bằng chứng trước?

Cần làm rõ người có quyền quyết định, thời điểm phải quyết định, phạm vi tác động và kết quả mong muốn. Những điều này giúp chọn dữ liệu cần thu thập, thay vì tạo một báo cáo lớn nhưng không giải quyết lựa chọn cụ thể.

### 4.2. Xây dựng các phương án có ý nghĩa

Với tình huống phiếu chi, những hướng cần xem xét có thể gồm chuẩn hóa hướng dẫn và thao tác bằng công cụ hiện có, hoặc hỗ trợ kiểm tra và giao cấp bằng hệ thống. Cũng có thể thử nghiệm một phần trước khi mở rộng.

Các phương án phải được mô tả đủ để so sánh:

- Phần nào của vấn đề được xử lý và phần nào còn lại?
- Cần thay đổi quy trình, dữ liệu hoặc trách nhiệm gì?
- Có thể ghi nhận bằng chứng để nghiệm thu và đo kết quả không?
- Chi phí thực hiện, duy trì và chuyển đổi nào cần xác minh?
- Nếu kết quả không như mong đợi, có thể điều chỉnh ở phạm vi nào?

Không tự gán điểm số cho các phương án khi chưa có tiêu chí, trọng số và bằng chứng. Một ô “chưa biết” trung thực hữu ích hơn một con số tạo cảm giác chắc chắn giả.

### 4.3. Kết hợp bằng chứng với bối cảnh và đánh đổi

Một quyết định không chỉ dựa vào chỉ số. Cần xem khả năng vận hành, mức chấp nhận của các bên, nguồn lực và thời gian. Tuy nhiên, các điều kiện bối cảnh phải được nêu rõ thay vì dùng để che một lập luận thiếu chứng cứ.

Một đề xuất có thể được diễn đạt như sau:

> Dữ liệu ban đầu cho thấy tỷ lệ sai cấp và thời gian chờ tại cấp duyệt cùng giảm. Do chưa đo toàn hành trình và hai tập phiếu chưa được chứng minh tương đương, đề xuất tiếp tục thử nghiệm trong phạm vi đã thống nhất, bổ sung dữ liệu còn thiếu rồi xem xét mở rộng.

Đây là một quyết định có điều kiện, không phải khẳng định giải pháp đã được chứng minh thành công. Mức chắc chắn cần thiết phụ thuộc vào tác động của quyết định và khả năng điều chỉnh sau đó.

### 4.4. Ghi nhận lý do và điều kiện xem xét lại

Một bản ghi quyết định ngắn nên có:

| Nội dung | Điều cần ghi |
|---|---|
| Câu hỏi | Đang quyết định điều gì, trong phạm vi nào? |
| Phương án | Những lựa chọn thực tế đã được xem xét |
| Bằng chứng | Nguồn, kỳ đo, định nghĩa, số lượng và kết quả |
| Điều chưa biết | Giả định, dữ liệu thiếu và khả năng giải thích khác |
| Lựa chọn và lý do | Vì sao lựa chọn phù hợp với mục tiêu và bối cảnh hiện tại? |
| Người xác nhận | Ai có thẩm quyền và ai chịu trách nhiệm thực hiện? |
| Kiểm tra tiếp | Chỉ số, dữ liệu cần bổ sung và thời điểm đánh giá lại |

Không nhất thiết tạo một biểu mẫu phức tạp. Điều quan trọng là người đến sau hiểu vì sao nhóm đã lựa chọn như vậy và khi nào cần thay đổi quyết định.

## 5. Ví dụ độc lập: bằng chứng có thể sai ở ranh giới hệ thống

Tư duy hệ thống còn quan trọng khi đối soát API giao hàng. Ví dụ này độc lập với phiếu chi; không cộng số liệu của hai tình huống.

Giả sử một bản xuất từ hệ thống nguồn đến thời điểm chốt xác nhận ba sự kiện:

| Mã vận đơn | Mã sự kiện | Thời điểm nghiệp vụ tại nguồn |
|---|---|---|
| V01 | E01 | 09:00 |
| V01 | E02 | 10:00 |
| V02 | E09 | 10:10 |

Nhật ký nhận của hệ thống đích, đến cùng thời điểm chốt, có:

| Thứ tự nhận | Mã vận đơn | Mã sự kiện |
|---:|---|---|
| 1 | V01 | E02 |
| 2 | V01 | E02 |
| 3 | V01 | E01 |

Cả nguồn và đích đều có ba dòng, nhưng điều đó không chứng minh dữ liệu đầy đủ:

- Cặp `(V01, E02)` nhận hai lần, thể hiện gửi trùng theo khóa bài tập.
- E02 đến trước E01, nên thứ tự nhận không phải thứ tự xảy ra nghiệp vụ.
- Cặp `(V02, E09)` có ở nguồn nhưng chưa có ở đích tại thời điểm chốt.

Cần đối soát theo **cặp mã vận đơn, mã sự kiện**, không chỉ so tổng số dòng. Đồng thời, phải xác nhận hai nguồn cùng phạm vi, cùng thời điểm chốt và quy ước định danh.

Kết luận thận trọng là E09 **chưa được ghi nhận ở đích tại thời điểm quan sát**. Để kết luận đã thất lạc thay vì đến muộn, cần kiểm tra độ trễ cho phép, cơ chế thử lại và các nhật ký liên quan. Không dùng dữ liệu thiếu để khẳng định trạng thái nghiệp vụ của V02.

Ba năng lực cùng tham gia: tư duy hệ thống nhận diện ranh giới nguồn–đích; tư duy phản biện bác bỏ suy luận “bằng số dòng thì đủ dữ liệu”; quyết định dựa trên bằng chứng lựa chọn đối soát chi tiết và kiểm tra thử lại trước khi sửa trạng thái.

## 6. Thực hành: kết quả tốt lên có đủ để mở rộng thay đổi?

### Đề bài

Dùng đúng quy tắc phiếu chi ở phần 2. Một nhóm cung cấp hai tập dữ liệu quan sát A và B, trong đó B được thu thập sau khi áp dụng cách giao cấp mới. Đây là **dữ liệu giả lập để luyện phân tích**, không phải bằng chứng của một triển khai thực tế.

Trong mỗi tập, mỗi mã phiếu chỉ tính một lần. Các nhóm “sai số tiền”, “hợp lệ nhưng thiếu chứng từ” và “hợp lệ, đủ chứng từ” không giao nhau, được phân loại tại lần tiếp nhận đầu tiên. Phiếu thiếu chứng từ được trả lại, chưa chọn cấp. Những phiếu đủ điều kiện trong bảng đều đã được giao lần đầu và đã có thời điểm bắt đầu xử lý.

| Đại lượng | Tập A: trước | Tập B: sau |
|---|---:|---:|
| Tổng số phiếu tiếp nhận lần đầu | 30 | 40 |
| Số phiếu sai điều kiện số nguyên dương | 5 | 5 |
| Số phiếu có số tiền hợp lệ nhưng thiếu chứng từ | 5 | 15 |
| Số phiếu hợp lệ, đủ chứng từ và được giao lần đầu | 20 | 20 |
| Số phiếu trong nhóm đã giao có cấp giao lần đầu khác cấp chuẩn | 4 | 1 |
| Tổng thời gian chờ của các lượt giao đầu tiên đã nêu | 600 phút | 500 phút |

Trong bài tập:

- Thời gian chờ một lượt bằng thời điểm bắt đầu xử lý trừ thời điểm được giao, tính theo thời gian trôi qua.
- Thời gian chờ trung bình chỉ tính 20 lượt giao đầu tiên của mỗi tập, kể cả lượt giao sai cấp.
- Tỷ lệ sai cấp bằng số phiếu giao lần đầu sai cấp chia số phiếu đủ điều kiện đã giao lần đầu.
- Chưa có thời gian từ nộp phiếu đến hoàn tất toàn bộ hành trình, số lượt bổ sung hồ sơ, phân bố số tiền, thông tin bộ phận hoặc lịch nhân sự.
- Chưa có dữ liệu chứng minh các điều kiện khác giữa A và B là tương đương.

Hãy thực hiện:

1. Tính thời gian chờ trung bình và tỷ lệ sai cấp của mỗi tập.
2. Nêu mức thay đổi quan sát được; phân biệt điểm phần trăm với phần trăm thay đổi tương đối.
3. Viết ba kết luận được dữ liệu hỗ trợ và ba kết luận chưa đủ cơ sở.
4. Chỉ ra một nguy cơ tối ưu cục bộ.
5. Đề xuất quyết định tiếp theo cùng ít nhất ba bằng chứng cần bổ sung.
6. Kiểm tra bốn tình huống biên: số tiền 0; số tiền 19.999.999 đồng đủ chứng từ; số tiền 20.000.000 đồng đủ chứng từ; số tiền 25.000.000 đồng thiếu chứng từ.

### Tự đối chiếu: tính đúng chỉ số

```text
Tập A:
  Thời gian chờ trung bình = 600 / 20 = 30 phút
  Tỷ lệ sai cấp = 4 / 20 × 100% = 20%

Tập B:
  Thời gian chờ trung bình = 500 / 20 = 25 phút
  Tỷ lệ sai cấp = 1 / 20 × 100% = 5%
```

Thời gian chờ trung bình quan sát giảm 5 phút, tương đương khoảng **16,67%** so với mức 30 phút của A. Tỷ lệ sai cấp giảm từ 20% xuống 5%, tức giảm **15 điểm phần trăm**, tương đương giảm tương đối **75%** so với tỷ lệ của A.

Nên trình bày kèm số đếm 4/20 và 1/20. Phần trăm thay đổi lớn trong một tập nhỏ không tự bảo đảm rằng hiệu quả sẽ giữ nguyên khi mở rộng.

Những chỉ số trên chưa phản ánh chờ ở khâu sửa số tiền, bổ sung chứng từ hoặc thời gian chuyển lại sau khi giao sai cấp. Không đổi tên chúng thành “thời gian hoàn tất phiếu”.

### Tự đối chiếu: kết luận và giới hạn

Ba kết luận được hỗ trợ:

1. Trong các lượt giao đầu tiên đã đo, B có thời gian chờ trung bình thấp hơn A.
2. Trong hai tập, số phiếu giao lần đầu sai cấp lần lượt là 4 và 1, trên cùng mẫu số 20.
3. Số phiếu hợp lệ về số tiền nhưng thiếu chứng từ tại lần tiếp nhận đầu tiên tăng từ 5 lên 15; tổng số phiếu tiếp nhận cũng tăng từ 30 lên 40.

Ba kết luận chưa đủ cơ sở:

1. Cách giao cấp mới chắc chắn là nguyên nhân làm giảm thời gian chờ.
2. Toàn bộ hành trình xử lý phiếu đã nhanh hơn.
3. Nếu mở rộng, tỷ lệ sai cấp chắc chắn duy trì ở 5% cho mọi bộ phận.

Cũng chưa thể khẳng định thay đổi mới làm tăng phiếu thiếu chứng từ. Hai tập có thể khác nhau về người dùng, loại phiếu hoặc cách kiểm tra. Điểm khác biệt là dấu hiệu cần khảo sát, không tự chứng minh quan hệ nhân quả.

### Tự đối chiếu: tư duy hệ thống và hành động tiếp theo

Nguy cơ tối ưu cục bộ là chỉ nhìn nhóm đã đủ điều kiện vào hàng chờ, bỏ qua việc nhóm thiếu chứng từ chiếm tỷ trọng lớn hơn ở B. Dù kiểm tra chứng từ được làm đúng, thời gian người đề nghị phải bỏ ra có thể chưa giảm.

Một đề xuất hợp lý là tiếp tục thử nghiệm có giới hạn trong phạm vi đã được tổ chức chấp thuận, đồng thời hoàn thiện bằng chứng trước khi quyết định mở rộng. Cần bổ sung:

- Thời điểm nộp, trả lại, bổ sung, giao lại và kết thúc để đo toàn hành trình.
- Số lượt bổ sung và lý do thiếu chứng từ, kèm định nghĩa danh mục đủ hồ sơ.
- Cơ cấu phiếu theo ngưỡng tiền, bộ phận và mức độ phức tạp giữa hai tập.
- Khối lượng, nhân sự và lịch làm việc của người duyệt.
- Dữ liệu thời gian ở cấp đúng sau khi một phiếu đã bị giao sai.
- Nhật ký đủ để kiểm tra mã phiếu, bản ghi trùng, thời điểm và cách áp dụng quy tắc.

Nếu điều kiện cho phép, có thể thiết kế so sánh với nhóm hoặc giai đoạn tương đương hơn. Cách thiết kế phải phù hợp vận hành; không mặc định một phép so sánh trước–sau đã kiểm soát được mọi yếu tố.

Không nhất thiết chờ thu thập mọi dữ liệu có thể có. Hãy ưu tiên thông tin có khả năng làm thay đổi quyết định và thống nhất tiêu chí đánh giá trước khi đọc kết quả tiếp theo.

### Tự đối chiếu: các tình huống biên

| Tình huống | Kết quả |
|---|---|
| Số tiền 0 | Không hợp lệ; dừng ở bước kiểm tra số tiền, chưa chọn cấp |
| 19.999.999 đồng, đủ chứng từ | Hợp lệ; trưởng bộ phận |
| 20.000.000 đồng, đủ chứng từ | Hợp lệ; giám đốc |
| 25.000.000 đồng, thiếu chứng từ | Trả lại bổ sung trước khi chọn cấp |

Nếu một phương án cho kết quả tốt về tốc độ nhưng vi phạm các quy tắc này, BA phải nêu rõ sự vi phạm; không coi đó là đánh đổi đã được chấp thuận nếu chưa có quyết định thay đổi quy tắc hợp lệ.

## 7. Áp dụng vào công việc hằng ngày

Trước một đề xuất thay đổi, hãy viết ngắn gọn năm nội dung:

1. **Hệ thống:** phạm vi nào, ai tham gia, luồng nào và tác động có thể chuyển sang đâu?
2. **Phát biểu:** đâu là dữ kiện, đâu là giả thuyết, suy luận hoặc lựa chọn?
3. **Bằng chứng:** nguồn nào, đơn vị đếm nào, thiếu gì và có cách giải thích khác không?
4. **Quyết định:** phương án nào phù hợp với mục tiêu và mức chắc chắn hiện tại?
5. **Kiểm tra tiếp:** điều gì sẽ khiến nhóm duy trì, điều chỉnh hoặc dừng phương án?

Khi mô hình hóa BPMN, dùng tư duy hệ thống để giữ đúng trách nhiệm và các nhánh quay lại. Khi viết DMN hoặc tiêu chí nghiệm thu, dùng tư duy phản biện để kiểm tra điều kiện tiên quyết và trường hợp biên. Khi đối soát SQL hoặc đánh giá sau thay đổi, giữ nhất quán định danh, thời điểm và mẫu số. Ba năng lực này giúp các sản phẩm BA cùng phục vụ một quyết định có thể giải thích và kiểm chứng.