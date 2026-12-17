# Lựa chọn cách tiếp cận dự báo, thích ứng hoặc kết hợp

BA không cần chọn một cách làm chỉ vì tổ chức vừa mua công cụ quản lý công việc mới hoặc một nhóm khác đang dùng cách đó. Cần xem phần nào đã hiểu rõ, phần nào còn bất định, người dùng có thể phản hồi đến đâu và sai quyết định sẽ gây hậu quả gì. Một cách tiếp cận phù hợp giúp nhóm thu thập đủ bằng chứng trước những cam kết quan trọng, đồng thời tránh phân tích quá sớm những chi tiết còn có thể thay đổi.

Trong module **BUSINESS_ANALYSIS**, việc lựa chọn cách tiếp cận ảnh hưởng trực tiếp đến khảo sát, mô hình BPMN, quy tắc DMN, Fit–Gap, đặc tả, nghiệm thu và đánh giá giá trị. Công việc đối soát SQL, lựa chọn nhà cung cấp hoặc phân định trách nhiệm API cũng cần được tổ chức theo mức độ hiểu biết và rủi ro của từng phần việc.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Giải thích khác biệt cơ bản giữa dự báo, thích ứng và kết hợp.
- Phân biệt sự ổn định của quy tắc với sự chưa rõ của cách triển khai.
- Lựa chọn cách tổ chức công việc BA dựa trên bằng chứng và điều kiện thực hiện.
- Đề xuất cách kết hợp có ranh giới, người quyết định và điểm kiểm tra rõ ràng.
- Nhận diện lúc cần đánh giá lại cách tiếp cận.

## 2. Ba cách tiếp cận khác nhau ở đâu?

**Dự báo – predictive:** nhấn mạnh việc xác định công việc và lập kế hoạch từ sớm, rồi theo dõi so với kế hoạch. **Thích ứng – adaptive:** ưu tiên kết quả theo từng phần nhỏ, thu nhận phản hồi và dùng thông tin mới để điều chỉnh phần việc tiếp theo. **Kết hợp – hybrid:** sử dụng hai cách trên cho những phần hoặc những sáng kiến phù hợp. IIBA trình bày cả ba như các lựa chọn tùy bối cảnh tạo giá trị. [Nguồn: IIBA – Approaches to Your Work](https://www.iiba.org/knowledgehub/the-business-analysis-standard/4-implementing-business-analysis/4-2-approaches-to-your-work/).

PMI cũng đối chiếu dự báo với yêu cầu rõ và ổn định, thích ứng với yêu cầu có nhiều bất định hoặc biến động, và kết hợp với bối cảnh có mức độ chắc chắn khác nhau. [Nguồn: PMI – What Is Project Management](https://www.pmi.org/pt-br/pmiheadless/home/about/what-is-project-management).

Các tên gọi này mô tả cách tổ chức việc học, lập kế hoạch và thực hiện. Chỉ riêng tên gọi chưa cho biết một nhóm đã xác định đúng quy tắc, có đủ bằng chứng nghiệm thu hay đo đúng giá trị chưa.

### 2.1. Phân biệt bốn việc thường bị gộp chung

| Việc cần quyết định | Ví dụ trong công việc BA |
|---|---|
| Lập kế hoạch chi tiết đến đâu? | Làm rõ toàn bộ các nhánh định tuyến ngay hay làm rõ phần giao diện theo từng vòng? |
| Nhận phản hồi khi nào? | Cho người dùng xem mẫu trước khi xây dựng, rồi dùng thử trong môi trường kiểm soát. |
| Bàn giao theo phần nào? | Hoàn thiện phản hồi lỗi nhập tiền trước, sau đó bổ sung màn hình hàng chờ. |
| Đưa vào vận hành khi nào? | Chỉ phát hành khi điều kiện tiếp nhận, chọn cấp và dữ liệu đo đã được kiểm chứng. |

Một nhóm có thể làm việc theo nhiều vòng nhưng chỉ phát hành một lần. Một phần tăng thêm có thể được hoàn thành để kiểm tra mà chưa đủ điều kiện đưa vào vận hành. Không suy cách tiếp cận chỉ từ số lần phát hành hoặc từ việc có họp hằng ngày.

## 3. Nhìn cách tiếp cận qua những câu hỏi BA phải trả lời

Thay vì hỏi “phương pháp nào tốt nhất?”, hãy xem những quyết định cụ thể đang chờ thông tin.

### 3.1. Điều gì đã biết, điều gì còn là giả định?

Trong phiếu chi, ngưỡng cấp duyệt đã được cung cấp rõ. Tuy nhiên, cách người dùng nhận thông báo thiếu chứng từ, cách hiển thị hàng chờ hoặc khả năng ghi nhận thời điểm bắt đầu xử lý có thể chưa rõ.

Nếu gộp tất cả thành “yêu cầu đã rõ”, nhóm có thể thiết kế chi tiết màn hình quá sớm. Nếu gộp thành “mọi thứ đều chưa rõ”, nhóm có thể trì hoãn cả việc kiểm chứng quy tắc đã biết.

### 3.2. Cần học được gì trước khi cam kết?

Một vòng phân tích hoặc thử nghiệm nên có câu hỏi quan sát được, chẳng hạn:

- Người gửi có hiểu thông báo thiếu chứng từ để bổ sung đúng không?
- Người duyệt có phân biệt được phiếu đang chờ với phiếu chưa đủ điều kiện không?
- Hệ thống có ghi được sự kiện bắt đầu xử lý mà không dựa vào thao tác mở màn hình không?
- Hai hệ thống có cùng hiểu một mã sự kiện giao hàng là duy nhất trong phạm vi nào không?

“Làm bản thử để xem có ổn không” khó kiểm chứng hơn một câu hỏi cụ thể cùng cách thu bằng chứng.

### 3.3. Sai quyết định có dễ sửa không?

Đổi nhãn một trường có thể dễ hoàn tác. Ghi nhận trùng một lần hoàn tiền hoặc cập nhật sai trạng thái giao hàng có thể cần đối soát và khôi phục dữ liệu. Khi hậu quả lớn, cần làm rõ điều kiện, trách nhiệm và bằng chứng trước khi mở rộng sử dụng.

Điều này không tự động buộc mọi phần việc đi theo dự báo. Có thể thử nghiệm sớm trong môi trường kiểm soát để giảm bất định, trong khi vẫn giữ điều kiện phát hành chặt chẽ.

## 4. Tổ chức công việc BA theo từng cách tiếp cận

Các mô tả sau là gợi ý thực hành cho module; không phải quy trình bắt buộc áp dụng nguyên mẫu.

### 4.1. Khi phần việc có đủ căn cứ để lập kế hoạch sớm

BA có thể:

1. Xác nhận phạm vi và nguồn quy tắc.
2. Mô hình hóa các nhánh đã biết, ngoại lệ và dữ liệu liên quan.
3. Xác định người có quyền xác nhận và các điểm cần quyết định.
4. Liên kết yêu cầu với ca nghiệm thu và dữ liệu đo.
5. Đánh giá tác động nếu có đề nghị thay đổi thông tin đã chốt.

Với phiếu chi, đây là cách hợp lý để làm rõ thứ tự kiểm tra số tiền, chứng từ và ngưỡng cấp duyệt. Cần vẫn kiểm tra giả định về dữ liệu và cách vận hành; “đã lập kế hoạch” không có nghĩa hiện trạng đã đúng với mọi điều nhóm tưởng tượng.

### 4.2. Khi cần phản hồi để biết phương án có phù hợp

BA có thể:

1. Nêu kết quả mong muốn và câu hỏi chưa được giải quyết.
2. Chọn một phần nhỏ để mô hình hóa hoặc dùng thử.
3. Xác định trước ai phản hồi và bằng chứng cần thu.
4. Xem kết quả rồi cập nhật nội dung, thứ tự ưu tiên hoặc giả định.
5. Lưu quyết định để các vòng sau không quay lại tranh luận từ đầu.

Ví dụ, hai cách trình bày hướng dẫn bổ sung chứng từ có thể được thử bằng nguyên mẫu. Mỗi phương án cần được đánh giá theo việc người dùng hiểu và hoàn thành nhiệm vụ, không chỉ theo sở thích về hình thức.

Một vòng phản hồi không được tự ý bỏ qua kiểm tra số tiền hoặc thay ngưỡng cấp duyệt. Cái đang được thử là cách đáp ứng nhu cầu trong phạm vi quy tắc có hiệu lực.

### 4.3. Khi kết hợp hai cách

Một phương án kết hợp cần chỉ ra:

- Phần nào dùng kế hoạch và xác nhận sớm; phần nào cần nhiều vòng học hỏi.
- Thông tin nào được phép điều chỉnh ở mỗi vòng.
- Ai được quyết định và điều gì phải đánh giá tác động trước khi đổi.
- Các phần bàn giao cho nhau theo đầu vào, đầu ra và điều kiện nào.
- Khi nào đủ bằng chứng để phát hành hoặc mở rộng phạm vi.

Ví dụ: xác nhận sớm quy tắc định tuyến và hợp đồng dữ liệu; làm mẫu nhiều vòng cho giao diện hàng chờ; chỉ đưa vào vận hành sau khi kiểm chứng cả luồng đúng, luồng thiếu điều kiện và cách ghi chỉ số. Cách kết hợp như vậy có lý do cụ thể. Chỉ thêm vài buổi phản hồi vào một kế hoạch cũ chưa đủ để chứng minh việc kết hợp có hiệu quả.

## 5. Ma trận câu hỏi để lựa chọn

Bảng dưới đây là công cụ thảo luận do bài học đề xuất. Nó giúp tìm thông tin và đánh đổi, không tạo ra điểm số tự động chọn phương pháp.

| Câu hỏi cần kiểm tra | Bằng chứng cần tìm | Hệ quả với cách tổ chức BA |
|---|---|---|
| Quy tắc và phạm vi đã được xác nhận đến đâu? | Nguồn quy tắc, người xác nhận, danh sách câu hỏi mở. | Phần đã rõ có thể phân tích và kiểm chứng sớm; phần chưa rõ cần kế hoạch tìm hiểu. |
| Người dùng có thể phản hồi thực chất không? | Người tham gia, thời gian, khả năng dùng thử, quyền quyết định. | Thiết kế nhịp phản hồi khả thi thay vì giả định mọi người luôn sẵn sàng. |
| Có thể chia nhỏ mà vẫn giữ đúng nghiệp vụ không? | Phụ thuộc dữ liệu, bước kiểm soát và ranh giới quy trình. | Chọn phần thử nghiệm có thể quan sát; tránh phát hành một nửa quy tắc. |
| Hậu quả của sai sót là gì? | Loại giao dịch, khả năng khôi phục, ảnh hưởng đến người dùng và dữ liệu. | Chọn môi trường thử, điều kiện chấp nhận và giới hạn sử dụng phù hợp. |
| Có phụ thuộc bên ngoài không? | Hợp đồng thông tin, lịch tích hợp, đầu mối và điều kiện của đối tác. | Phối hợp điểm chốt và dữ liệu thử giữa các bên. |
| Dữ liệu có hỗ trợ đánh giá không? | Nhật ký, mã định danh, dấu thời gian và nguồn đối soát. | Bổ sung cách quan sát trước khi cam kết kết quả đo. |
| Chi phí đổi quyết định ở bước sau ra sao? | Nội dung phải sửa, người phải tham gia, dữ liệu bị ảnh hưởng. | Đưa việc học hoặc xác nhận quan trọng về trước cam kết khó sửa. |

Nếu câu trả lời chưa có bằng chứng, đó là đầu việc phân tích cần làm. Không nên biến sự thiếu thông tin thành một con số chắc chắn giả tạo trong bảng chấm điểm.

## 6. Tình huống chính: cải tiến tiếp nhận và chọn cấp duyệt phiếu chi

### 6.1. Dữ kiện bắt buộc

Áp dụng đúng thứ tự:

1. **Kiểm tra số tiền là số nguyên dương**, theo đơn vị đồng.
2. Nếu hợp lệ nhưng thiếu chứng từ, **trả lại để bổ sung trước khi chọn cấp duyệt**.
3. Nếu hợp lệ và đủ chứng từ: **trưởng bộ phận** duyệt dưới 20.000.000 đồng; **giám đốc** duyệt từ 20.000.000 đồng.
4. Đo **thời gian chờ** và **tỷ lệ sai cấp**.

Dữ kiện này cho biết quy tắc định tuyến; chưa cho biết danh mục chứng từ, quyền xác nhận đủ chứng từ, giao diện hoặc khả năng ghi nhận mọi sự kiện cần đo.

### 6.2. Tách phần chắc chắn và phần cần tìm hiểu

| Nội dung | Tình trạng trong dữ liệu được giao | Cách xử lý đề xuất |
|---|---|---|
| Số tiền phải là số nguyên dương | Đã rõ. | Đặc tả và chuẩn bị ca kiểm chứng ngay. |
| Thiếu chứng từ phải trả lại trước định tuyến | Đã rõ. | Thể hiện trong luồng và kiểm tra chưa tạo hàng chờ duyệt. |
| Ngưỡng 20 triệu đồng | Đã rõ. | Kiểm tra dưới mốc và đúng mốc. |
| Tiêu chí chứng từ đầy đủ | Chưa được mô tả chi tiết. | Khảo sát, xác định người xác nhận và làm rõ trước tự động hóa phần này. |
| Cách hiển thị thông báo và hàng chờ | Chưa được mô tả. | Làm mẫu có nhiệm vụ và lấy phản hồi người dùng. |
| Dữ liệu thời gian chờ, cấp duyệt thực tế | Chưa biết khả năng ghi nhận. | Kiểm tra nguồn dữ liệu và bổ sung yêu cầu quan sát nếu cần. |

### 6.3. Một kế hoạch kết hợp có thể xem xét

**Bước 1 – Khảo sát có mục tiêu:** xác nhận hiện trạng, danh mục chứng từ, bên liên quan và nguồn dữ liệu. Phân biệt thông tin đã biết, giả định và vấn đề cần quyết định.

**Bước 2 – Chốt phần quy tắc đủ rõ:** diễn đạt luồng kiểm tra và chọn cấp; lập ca nghiệm thu số tiền không nguyên, số tiền không dương, thiếu chứng từ, dưới mốc và đúng mốc. Ghi người có quyền xác nhận.

**Bước 3 – Thử cách tương tác:** dùng nguyên mẫu để xem người gửi có bổ sung đúng và người duyệt có hiểu trạng thái không. Phản hồi về giao diện được xem xét trong các vòng; phản hồi đòi sửa chính sách được đưa qua đánh giá tác động và đúng người quyết định.

**Bước 4 – Kiểm chứng tích hợp và dữ liệu:** kiểm tra định tuyến, trạng thái, dấu thời gian và cách đối chiếu. Chưa cho phép luồng vận hành chỉ kiểm tra ngưỡng mà bỏ qua bước số tiền hoặc chứng từ.

**Bước 5 – Đưa vào dùng có quan sát:** theo dõi dữ liệu, phản hồi và tình huống ngoại lệ; so sánh kết quả với đường cơ sở theo cùng định nghĩa. Đề xuất thay đổi tiếp theo dựa trên bằng chứng.

Đây là một phương án, chưa phải quyết định duy nhất cho mọi tổ chức. Nếu giao diện đã được dùng ổn định và phạm vi chỉ sửa lỗi định tuyến rõ ràng, có thể không cần nhiều vòng nguyên mẫu. Nếu tiêu chí chứng từ còn mâu thuẫn nghiêm trọng, cần xử lý bất định đó trước khi hứa lịch tự động hóa đầy đủ.

## 7. Chia nhỏ để học, không chia sai quy tắc

Một phần công việc nhỏ chỉ hữu ích nếu mục đích và giới hạn của nó rõ.

| Đề xuất chia nhỏ | Đánh giá |
|---|---|
| Thử mẫu thông báo với phiếu thiếu chứng từ trong môi trường học tập. | Có thể giúp đánh giá cách người dùng hiểu và bổ sung. Chưa tạo giao dịch thật. |
| Viết bảng quyết định và kiểm thử các mốc trước khi xây giao diện hoàn chỉnh. | Có thể phát hiện mâu thuẫn logic sớm. |
| Phát hành định tuyến theo số tiền trước, bổ sung kiểm tra chứng từ sau. | Chưa đáp ứng quy tắc được giao; phiếu thiếu chứng từ có thể bị chọn cấp sai thời điểm. |
| Đo tổng thời gian từ gửi lần đầu đến quyết định rồi gọi đó là thời gian chờ duyệt. | Sai ý nghĩa nếu khoảng đó gồm bổ sung và thời gian xử lý. Cần tên gọi và định nghĩa phù hợp. |
| Tự giảm mốc giám đốc để thử xem quy trình có nhanh hơn. | Là thay quy tắc nghiệp vụ, cần quyền quyết định và đánh giá tác động; không phải thay đổi giao diện thông thường. |

Thử nghiệm kỹ thuật hoặc nguyên mẫu có thể chưa có đủ hành vi của giải pháp cuối. Cần ghi rõ giới hạn và tránh dùng kết quả đó như bằng chứng đã đáp ứng đầy đủ để vận hành.

## 8. Đo kết quả để đánh giá cách làm

Cách tiếp cận chỉ có ích nếu giúp nhóm đưa ra quyết định và tạo kết quả phù hợp. Với phiếu chi, có thể thỏa thuận:

```text
Thời gian chờ duyệt của một lượt
= Thời điểm bắt đầu xử lý duyệt − Thời điểm vào hàng chờ duyệt

Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp ở lần định tuyến đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Cần chốt tính theo giờ liên tục hay giờ làm việc và cách báo cáo phiếu còn chờ. Phiếu chưa hợp lệ hoặc thiếu chứng từ mà vẫn vào hàng chờ là vi phạm điều kiện tiếp nhận, cần theo dõi riêng. Nếu không có sự kiện bắt đầu xử lý, chưa được tính chính xác chỉ số chờ theo định nghĩa trên.

Ngoài kết quả nghiệp vụ, nhóm có thể xem chất lượng cách làm: câu hỏi quan trọng được giải quyết trước hay sau khi xây dựng; giả định nào bị bác bỏ khi dùng thử; bao nhiêu quyết định phải mở lại vì thiếu người tham gia. Các quan sát này giúp điều chỉnh hoạt động BA. Không nên dùng số buổi họp hoặc số trang đặc tả làm bằng chứng duy nhất về hiệu quả.

IIBA cũng nhấn mạnh việc theo dõi hiệu quả công việc BA và xác định cơ hội cải thiện cho các cách tiếp cận khác nhau. [Nguồn: IIBA – Business Analysis Planning and Monitoring Task Cards](https://production.iiba.org/contentassets/5ce9ef21a3a74fe6a0022db85ad70e34/all-task-cards-business-analysis-planning-and-monitoring.pdf).

## 9. Liên hệ những bài thực hành khác trong module

### 9.1. Hoàn tiền và yêu cầu gửi trùng

Đơn hàng 900.000 đồng có hai lần hoàn 300.000 đồng và 200.000 đồng; yêu cầu thứ hai được gửi trùng. Trước khi triển khai, cần làm rõ cách nhận diện bản gửi lại của cùng yêu cầu và kết quả chỉ ghi nhận một lần cho mỗi lần hoàn hợp lệ.

Nếu hai lần hoàn hợp lệ đều hoàn tất và bản trùng không tạo giao dịch mới, tổng hoàn là 500.000 đồng, số tiền còn lại 400.000 đồng. Có thể thử nghiệm nhiều phương án kỹ thuật, nhưng kết quả nghiệp vụ này không phải nội dung được phép thay đổi tùy vòng thử.

### 9.2. Fit–Gap và lựa chọn nhà cung cấp

Bài Fit–Gap so sánh **hai phương án CRM**. Có thể nhận thêm bằng chứng qua trình diễn và thử tình huống để cập nhật cách đánh giá phần đáp ứng và phần thiếu.

Bài lựa chọn nhà cung cấp dùng **ba hồ sơ độc lập** với bài Fit–Gap. Quy tắc là loại bên chưa chứng minh đủ điều kiện trước khi chấm điểm. Vòng bổ sung bằng chứng phải có cơ chế được thống nhất; không dùng nhãn “thích ứng” để đưa một bên chưa đủ điều kiện vào xếp hạng rồi bù bằng điểm ở tiêu chí khác.

### 9.3. API giao hàng

Với sự kiện đến sai thứ tự, gửi trùng hoặc thất lạc, cần đối soát theo mã vận đơn và mã sự kiện. Có thể dùng dữ liệu giả lập và các vòng thử để khám phá cách xử lý đến muộn hoặc khôi phục thiếu. Trước khi vận hành, phải thống nhất trách nhiệm, dữ liệu kỳ vọng và kết quả hợp lệ. Chỉ chạy thử vài lần theo thứ tự thuận chưa đủ để chứng minh xử lý đúng các bất thường.

Những tình huống trên là các bài độc lập. Không cộng gộp giao dịch hoàn tiền với phiếu chi hoặc lấy kết quả hai CRM làm kết quả của ba hồ sơ nhà cung cấp.

## 10. Bài thực hành: đề xuất cách tiếp cận có căn cứ

### 10.1. Đề bài

Áp dụng đúng quy tắc phiếu chi ở mục 6. Các điều kiện bổ sung sau là giả định riêng của bài tập này:

- Chủ quy trình có thể tham gia một buổi xác nhận mỗi tuần.
- Người lập phiếu chưa hiểu thống nhất thông báo trả lại hiện tại.
- Nhóm có môi trường thử, nhưng chưa có sự kiện bắt đầu xử lý duyệt trong dữ liệu.
- Phần tích hợp và nhóm phát triển khác cần được thông báo khi hợp đồng dữ liệu thay đổi.
- Chưa có dữ liệu đủ để đặt mục tiêu giảm thời gian chờ theo một tỷ lệ cụ thể.

Có bốn phiếu để kiểm tra logic:

| Mã phiếu | Số tiền (đồng) | Chứng từ |
|---|---:|---|
| C01 | 0 | Đủ |
| C02 | 25.000.000 | Thiếu |
| C03 | 19.999.999 | Đủ |
| C04 | 20.000.000 | Đủ |

Yêu cầu:

1. Đề xuất dự báo, thích ứng hoặc kết hợp; nêu ít nhất ba căn cứ cụ thể từ dữ kiện.
2. Chọn hai nội dung cần xác nhận sớm và hai nội dung có thể làm rõ qua vòng phản hồi.
3. Viết mục tiêu của một vòng thử: câu hỏi, người tham gia, bằng chứng và quyết định sau thử.
4. Nêu kết quả bốn phiếu và giải thích vì sao cách tiếp cận không làm thay đổi kết quả đó.
5. Đặt hai điều kiện để cân nhắc lại cách tiếp cận hoặc kế hoạch.

### 10.2. Tự đối chiếu

**Một đề xuất hợp lý là kết hợp:** xác nhận sớm quy tắc và trách nhiệm thay đổi hợp đồng dữ liệu; làm rõ thông báo và cách thao tác bằng nguyên mẫu; đánh giá khả năng bổ sung sự kiện đo trước khi đưa ra cam kết chỉ số. Lịch xác nhận mỗi tuần là ràng buộc cần phản ánh trong nhịp làm việc, không phải bằng chứng người có quyền luôn sẵn sàng phản hồi ngay.

Hai nội dung cần xác nhận sớm có thể là thứ tự điều kiện của phiếu và quyền quyết định thay đổi dữ liệu. Hai nội dung cần phản hồi có thể là cách trình bày thông báo và thao tác bổ sung. Tiêu chí đủ chứng từ cũng cần được khảo sát nếu chưa rõ; không tự coi đó là chi tiết giao diện.

Vòng thử tham khảo: “Kiểm tra người gửi có xác định được việc cần bổ sung từ thông báo không. Đại diện người lập phiếu thực hiện nhiệm vụ trên nguyên mẫu với tình huống thiếu chứng từ; BA quan sát thao tác và ghi những điểm hiểu sai. Chủ quy trình và người kiểm tra chứng từ đối chiếu cách hiểu với quy tắc. Sau thử, quyết định sửa thông báo hoặc chuyển sang kiểm tra luồng gửi lại.” Vòng này chưa chứng minh hệ thống thật đã ghi dữ liệu hoặc định tuyến đúng.

| Mã phiếu | Kết quả bắt buộc |
|---|---|
| C01 | Số tiền không hợp lệ; chưa chọn cấp duyệt. |
| C02 | Trả lại bổ sung chứng từ; chưa chọn cấp duyệt. |
| C03 | Chuyển trưởng bộ phận. |
| C04 | Chuyển giám đốc. |

Cách tổ chức công việc có thể thay đổi theo phản hồi; quy tắc có hiệu lực vẫn phải được đáp ứng. Đề nghị thay chính sách phải được xử lý như một quyết định nghiệp vụ với người có thẩm quyền.

Hai điều kiện cân nhắc lại có thể là: người có quyền xác nhận không còn tham gia được theo lịch, khiến các vòng học bị chặn; hoặc phát hiện thiếu dữ liệu nền tảng khiến chưa thể đo và phải điều chỉnh phạm vi ghi nhận sự kiện. Cũng cần đánh giá lại nếu phần tưởng đã rõ phát sinh nhiều mâu thuẫn nghiệp vụ.

## 11. Ghi một quyết định lựa chọn đủ để người khác hiểu

Một bản ghi ngắn có thể gồm:

```text
Phạm vi áp dụng:
Cách tiếp cận đề xuất:
Những điều đã biết và bằng chứng:
Những điều chưa rõ cần tìm hiểu:
Phần cần xác nhận sớm:
Phần tổ chức phản hồi theo vòng:
Người tham gia và quyền quyết định:
Điều kiện kiểm chứng trước vận hành:
Dữ liệu theo dõi kết quả:
Khi nào đánh giá lại:
```

Không cần biến việc lựa chọn thành một tài liệu dài nếu thay đổi nhỏ. Tuy nhiên, người đọc cần hiểu lý do, giới hạn và điều kiện của quyết định. Trong hồ sơ năng lực BA, bản ghi này cùng ví dụ phản hồi làm thay đổi phân tích sẽ cho thấy bạn biết lựa chọn cách làm dựa trên bối cảnh và điều chỉnh bằng bằng chứng.