# Phát hiện tác động ngoài dự kiến và nhóm chịu ảnh hưởng khác nhau

Một giải pháp có thể làm số trung bình tốt hơn nhưng khiến một nhóm nhỏ chờ lâu hơn, chuyển việc sửa sai sang đội hỗ trợ hoặc làm một số người không thể hoàn thành công việc. Nó cũng có thể tạo lợi ích chưa được dự báo, chẳng hạn giảm nhu cầu hỏi lại ở một điểm giao nhận. Đánh giá giải pháp cần nhìn **ai được lợi, ai chịu thêm chi phí hoặc trở ngại, điều gì xuất hiện ngoài kỳ vọng và bằng chứng cho phép kết luận tới đâu**.

Trong Business Analysis, việc này nối mục tiêu thay đổi với quy trình, quy tắc, dữ liệu, trách nhiệm giữa các hệ và trải nghiệm thực tế. BA không chỉ kiểm tra giải pháp có tạo đầu ra đã đặc tả; còn cần tìm những hệ quả ở bước trước, bước sau và nhóm chưa được nhìn thấy trong báo cáo chính.

Các mã, bảng số, kết quả và cơ chế bổ sung trong bài là **giả lập để học**. Chưa có thao tác kiểm thử phần mềm thật được thực hiện. Dữ kiện chưa cung cấp mục tiêu định lượng, SLA, mức tác động được chấp nhận, thời hạn quan sát, danh mục chứng từ hoặc thẩm quyền quyết định. Không tự bổ sung các giá trị đó thành chính sách.

## 1. Kết quả học tập

Sau bài này, người học có thể:

- Phân biệt kết quả mong muốn, hệ quả đã dự báo và tác động được phát hiện ngoài dự kiến.
- Tìm nhóm bị ảnh hưởng trực tiếp, gián tiếp và cả người chưa sử dụng được giải pháp.
- Thiết kế phân nhóm có căn cứ, mẫu số và mức xác minh rõ.
- Phát hiện số tổng tốt lên nhưng một nhóm hoặc một công việc khác xấu đi.
- Kết hợp dữ liệu định lượng, quan sát công việc và phản hồi để điều tra cơ chế.
- Tách khác biệt kết quả giữa nhóm khỏi khác biệt tác động do giải pháp gây ra.
- Đề xuất cách giảm tác động, kiểm chứng lại và theo dõi phần chưa biết.
- Báo cáo lợi ích và gánh nặng mà không dùng một điểm tổng che vi phạm nghiệp vụ.

## 2. Xác định điều gì là “ngoài dự kiến”

### 2.1. Kỳ vọng phải có dấu vết

Trước khi gọi một kết quả là ngoài dự kiến, cần biết dự kiến ban đầu gồm gì:

- Nhu cầu và kết quả chính muốn đạt.
- Cơ chế được kỳ vọng tạo kết quả.
- Nhóm dự kiến hưởng lợi hoặc chịu thay đổi.
- Tác dụng phụ/rủi ro đã nhận diện.
- Giả định về dữ liệu, quyền, tải và phối hợp.
- Chỉ số, nguồn và giới hạn đánh giá.

Nếu không có hồ sơ ban đầu, vẫn có thể ghi “phát hiện mới so với thông tin hiện có”; chưa nên viết chắc chắn rằng không ai từng dự báo. Không sửa lại hồ sơ kỳ vọng để tạo ấn tượng một tác động bất lợi luôn nằm trong kế hoạch.

### 2.2. Mong muốn, dự kiến và có lợi là ba thuộc tính khác nhau

| Trường hợp | Cách hiểu | Ví dụ giả lập |
|---|---|---|
| Mong muốn, đã dự kiến | Kết quả giải pháp hướng tới | Người nhận bắt đầu công việc sớm hơn |
| Không mong muốn, đã dự kiến như rủi ro | Tác dụng phụ đã được đặt câu hỏi từ trước | Có thể tăng tải ở một nhóm nhận việc |
| Không mong muốn, mới phát hiện | Hệ quả chưa được mô tả trong hồ sơ kỳ vọng đang xét | Một đường sử dụng không còn tiếp tục được công việc |
| Có lợi, mới phát hiện | Lợi ích chưa nằm trong dự báo | Giảm nhu cầu đối chiếu thủ công ở một điểm nối |
| Chưa xác định có lợi hay bất lợi | Cần biết mục đích và người chịu tác động | Số lượt liên hệ hỗ trợ tăng |

Số lượt hỗ trợ tăng có thể phản ánh nhiều khó khăn hơn, nhưng cũng có thể do kênh hỗ trợ dễ tiếp cận hoặc ghi nhận đầy đủ hơn. Cần kiểm tra nội dung, phạm vi và cơ chế.

Hướng dẫn Test and Learn của GOV.UK lưu ý việc thử và học có thể làm lộ nhu cầu tăng ở dịch vụ liên quan, tác động tới một số nhóm hoặc cách làm vòng ngoài dự kiến. Bài tham khảo cách mở rộng câu hỏi như vậy; không áp quy trình quyết định của Chính phủ Anh vào tình huống này. [GOV.UK — Test and Learn](https://www.gov.uk/government/publications/the-magenta-book/test-and-learn-html).

### 2.3. Phát hiện sau thay đổi chưa chứng minh do thay đổi

Cần tách ba phát biểu:

1. “Đã quan sát kết quả X sau thời điểm chuyển đổi.”
2. “Có cơ chế và bằng chứng cho thấy thay đổi góp phần tạo X trong phạm vi đã kiểm tra.”
3. “Đã ước lượng được tác động của thay đổi lên X so với điều sẽ xảy ra nếu không thay đổi.”

Chúng cần mức bằng chứng khác nhau. Dữ liệu mới tốt hơn có thể làm lộ một vấn đề đã có từ trước. Mùa vụ, cơ cấu hoặc một thay đổi đồng thời cũng có thể giải thích kết quả.

Chưa xác định nguyên nhân không ngăn việc ghi nhận và xử lý một hành vi đang trái quy tắc theo trách nhiệm thực tế. Nhưng báo cáo phải giữ riêng quan sát và kết luận nguyên nhân.

### 2.4. Tác động có thể xuất hiện ngoài màn hình chính

Có thể tìm theo các hướng:

| Hướng tìm | Câu hỏi |
|---|---|
| Bước trước | Người gửi có phải nhập lại, bổ sung hoặc liên hệ nhiều hơn? |
| Bước sau | Đội nhận có thêm việc sửa, chuyển lại hoặc đối soát? |
| Điểm nối | Một hệ báo thành công nhưng bên nhận chưa có dữ liệu/tác động? |
| Nguồn lực dùng chung | Nhóm được ưu tiên có làm việc khác phải chờ? |
| Người không dùng | Có ai không tiếp cận được quyền, dữ liệu hoặc kênh mới? |
| Thời gian | Lợi ích ban đầu có mất đi; gánh nặng có chỉ lộ ở kỳ sau? |
| Hành vi thích nghi | Người dùng có làm hình thức để chỉ số đẹp hoặc tạo đường vòng? |

Đây là câu hỏi điều tra, không phải khẳng định mọi dự án có các vấn đề này. Cần lần theo quy trình và phụ thuộc đã xác minh.

## 3. Lập bản đồ người hưởng lợi và người chịu thêm việc

### 3.1. Bắt đầu từ công việc, không chỉ danh sách người dùng hệ thống

Một danh sách đăng nhập bỏ sót người chưa được cấp quyền, người gửi qua kênh khác và đội chịu gánh nặng sau kết quả. Có thể lập ma trận:

| Nhóm theo công việc | Lợi ích dự kiến | Gánh nặng có thể chuyển tới | Bằng chứng cần tìm |
|---|---|---|---|
| Người gửi | Biết kết quả/việc cần làm rõ hơn | Nhập lại, bổ sung lặp hoặc phải nhờ hỗ trợ | Quan sát hành trình, hồ sơ bổ sung, phản hồi |
| Người nhận xử lý | Công việc tới đúng nơi và bắt đầu được | Tải tăng, chuyển nhầm, nhiều cảnh báo | Nguồn phân công, hàng đợi, lịch sử |
| Bộ phận hỗ trợ | Tra cứu dễ hơn | Xử lý ngoại lệ hoặc sửa dữ liệu nhiều hơn | Hồ sơ hỗ trợ và thời gian công việc có căn cứ |
| Bên gửi/nhận tích hợp | Dữ liệu nhất quán hơn | Thử lại, đối soát hoặc lỗi một phần | Khóa, lịch sử truyền và tác động |
| Người dùng báo cáo | Có số liệu tốt hơn | Phải nối thủ công hoặc mất lịch sử | Lineage, mức bao phủ và cách dùng chỉ số |
| Nhóm chưa tiếp cận | Có thể hưởng lợi khi được hỗ trợ phù hợp | Bị bỏ ngoài phép đo hoặc công việc không tiếp tục | Tập kỳ vọng, quyền/kênh và nguyên nhân không tham gia |

Tên nhóm cụ thể, trách nhiệm và quyền cần xác định theo tổ chức. BA không tự gán một nhóm là nguyên nhân chỉ vì họ chịu tác động.

### 3.2. Vẽ đường chuyển lợi ích và gánh nặng

Một sơ đồ câu hỏi mẫu:

```text
Thay đổi cách tiếp nhận
        |
        +--> Người gửi: ít thao tác hơn?
        |
        +--> Người nhận: đủ dữ kiện để xử lý?
        |
        +--> Hỗ trợ: có thêm đối soát/sửa lại?
        |
        +--> Hệ tích hợp: có thêm thử lại/tác động trùng?
        |
        +--> Báo cáo: còn thấy đối tượng chưa xử lý?
```

Mỗi dấu hỏi cần dữ kiện. Nếu một bước nhanh hơn vì dời kiểm tra sang đội sau, cần đo toàn công việc liên quan, không chỉ thời gian ở bước được tối ưu.

Sơ đồ BPMN/To-Be có thể giúp xác định điểm giao nhận và nhánh ngoại lệ. Đánh giá phải đối chiếu công việc thực tế: một nhánh bổ sung thủ công có thể chưa được vẽ mà vẫn đang tồn tại.

### 3.3. Lợi ích và tác hại không nhất thiết cùng đơn vị

Giảm phút chờ, thêm lần sửa, sai cấp và khó tiếp cận không tự đổi về cùng một điểm. Đặc biệt, giảm chờ không làm hành vi trái quy tắc trở thành được phép.

Nếu cần quy đổi chi phí hoặc so lựa chọn, phải có nguồn đơn giá, khối lượng, phạm vi giá trị, cách tránh đếm đôi và trách nhiệm quyết định. Bài chưa có dữ kiện để quy thời gian chờ thành tiền.

Không lấy “đa số tốt lên” làm căn cứ duy nhất bỏ tác động lên nhóm nhỏ. Cần biết mức tác động, khả năng tiếp tục công việc, quy tắc và cách xử lý phù hợp.

## 4. Chọn nhóm để có thể nhìn thấy khác biệt

### 4.1. Phân nhóm phải có mục đích và định nghĩa

Có thể xem nhóm theo:

- Nhánh nghiệp vụ có căn cứ.
- Đường tiếp nhận hoặc kênh đã xác định.
- Phần đã/chưa chuyển đổi.
- Đặc điểm công việc đầu vào.
- Người mới/cũ theo định nghĩa có trước khi đánh giá, nếu phù hợp câu hỏi.
- Nhu cầu hỗ trợ hoặc khả năng tiếp cận được xác nhận theo mục đích nghiên cứu.

Không thu hay suy thuộc tính cá nhân chỉ để tạo nhiều lát cắt. Nếu cần loại dữ kiện đó, phải có mục đích, nguồn và cách sử dụng phù hợp cơ chế thực tế. Trong bài, ví dụ chính dùng nhánh tiền và trạng thái chứng từ, không suy thêm đặc điểm con người.

Mỗi nhóm cần nói rõ ai/cái gì thuộc nhóm, thời điểm xác định, khả năng chồng lấn và nhóm chưa xác định. Nếu các nhóm chồng lấn, không cộng tổng nhóm thành tổng đối tượng duy nhất.

### 4.2. Ưu tiên đặc điểm phù hợp thời điểm, tránh chọn theo kết quả

Khi phân tích nhánh quy tắc, dùng **tiền tại phiên bản đầu vào có căn cứ**, không dùng cấp đã giao. Giao sai có thể đưa một phiếu vào nhóm kết quả khác.

Những nhóm “đã hoàn tất”, “đã đăng nhập”, “bấm nhiều” hoặc “đã liên hệ hỗ trợ” có thể bị chính giải pháp tác động. Chúng có ích để mô tả một trạng thái, nhưng so chỉ trên các nhóm đó có thể loại người không tiếp tục được công việc.

Microsoft nhấn mạnh việc chọn lát cắt phù hợp và cẩn trọng với nhóm có thành viên thay đổi do can thiệp trong bối cảnh thử nghiệm. Bài dùng ý này để nhắc ghi rõ thời điểm và cách phân nhóm; chưa khẳng định các dữ liệu quan sát trong bài là thử nghiệm. [Microsoft Research — Patterns of Trustworthy Experimentation: During-Experiment Stage](https://www.microsoft.com/en-us/research/articles/patterns-of-trustworthy-experimentation-during-experiment-stage/).

### 4.3. Nhóm ít phiếu vẫn cần được nhìn thấy

Tỷ lệ trong nhóm nhỏ dao động mạnh; 1/2 và 50/100 cùng 50% nhưng khác lượng bằng chứng. Cần giữ số quan sát, mức xác minh và cách lấy tập.

Không chia vô hạn đến khi tìm được một nhóm có số xấu rồi gọi phát hiện chắc chắn. Nên xác định các nhóm quan trọng theo giả thuyết trước; lát cắt mới phát hiện cần ghi là thăm dò và kiểm chứng bằng dữ liệu phù hợp.

Nếu cần suy rộng hoặc kết luận khác biệt tác động, cần đánh giá độ bất định và thiết kế phân tích phù hợp. Không gắn “có ý nghĩa thống kê” chỉ vì hai tỷ lệ khác nhau.

### 4.4. Khác biệt giữa nhóm chưa tự là bất công hoặc nhân quả

Hai nhóm có công việc, nhu cầu và quy tắc khác nhau có thể có mức kết quả khác nhau. Cần hiểu cái gì phải giống, cái gì khác theo căn cứ và nhóm nào đang bị cản trở không phù hợp.

Trong ví dụ phê duyệt, dưới 20 triệu và từ 20 triệu có cấp đúng khác nhau theo nguồn. Không “cân bằng” bằng cách đưa tất cả tới cùng cấp. Nhưng phiếu ở mỗi nhánh vẫn phải đúng quy tắc, và kết quả chung không được che một nhánh có nhiều lỗi hơn.

Không quy khó khăn của một nhóm cho năng lực hay hành vi cá nhân khi chưa có chứng cứ về quyền, dữ liệu, tải, thiết kế và điều kiện thực hiện.

## 5. Ví dụ chính: số chung tốt hơn nhưng một nhánh xấu đi

### 5.1. Căn cứ nghiệp vụ phải giữ nguyên

Dữ kiện học tập được cung cấp:

1. **Trước tiên kiểm tra tiền là số nguyên dương.**
2. Tiền hợp lệ nhưng thiếu chứng từ: **trả lại bổ sung trước chọn cấp duyệt**.
3. Tiền hợp lệ và đủ chứng từ:
   - Dưới **20.000.000 VND**: trưởng bộ phận.
   - Từ **20.000.000 VND**, gồm đúng ngưỡng: giám đốc.
4. Đo **thời gian chờ** và **tỷ lệ sai cấp**.

Chưa có danh mục chứng từ, ánh xạ cá nhân nhận việc, SLA hoặc mức sai được phép. Không tự đổi ngưỡng, bỏ tiền đề hoặc suy ra quy tắc cũ để giải thích khác biệt.

### 5.2. Định nghĩa đo để đọc cùng nhau

**Sai cấp lần đầu:**
- Mẫu số: phiếu tiền nguyên dương, đã xác nhận đủ chứng từ và có cấp giao đầu thực tế đã xác minh.
- Tử số: phiếu trong mẫu số có cấp giao đầu khác cấp đúng theo nguồn.
- Giữ sai cấp đầu dù sau đó chuyển đúng.
- Vi phạm tiền/chứng từ báo riêng.
- Phần đủ điều kiện nghiệp vụ nhưng chưa biết cấp đầu được báo cùng mức xác minh.
- Mẫu số 0 không phải tỷ lệ sai 0%.

**Chờ hoàn tất:**

```text
Người nhận đầu bắt đầu xử lý − Phân công lần đầu
```

Phạm vi minh họa là phiếu đã xác nhận tiền nguyên dương và đủ chứng từ. Trung bình chỉ tính trên khoảng có hai mốc phù hợp:
- Xác nhận chưa bắt đầu tại mốc chốt: báo tuổi chờ mở riêng.
- Chưa xác minh bắt đầu hay chưa: báo chưa xác định.
- Thiếu mốc giao: chưa đủ dữ kiện.
- Không dùng thời điểm sao chép thay thời điểm nghiệp vụ.

“Hoàn tất” là khoảng chờ đã có mốc kết thúc, chưa có nghĩa phiếu đã duyệt xong. Không đổi sang mốc người đúng cấp bắt đầu sau chuyển lại mà vẫn giữ tên phép đo cũ.

### 5.3. Kỳ vọng và phạm vi của bộ số

**Giả định riêng:** hồ sơ thay đổi mong giảm chờ và giữ xử lý đúng quy tắc. Hồ sơ chưa mô tả việc nhánh từ 20 triệu có thể chờ lâu và sai cấp nhiều hơn. Các bảng sau mô phỏng hai tập độc lập trước/sau, dùng cùng định nghĩa.

Trong **bộ số tổng hợp này**:
- Mỗi kỳ có 100 phiếu nghiệp vụ duy nhất.
- Tất cả tiền nguyên dương và đã xác nhận đủ chứng từ.
- Cấp giao đầu đều được xác minh.
- Tất cả khoảng chờ đều hoàn tất và có mốc phù hợp.
- Các nhóm được xác định theo tiền tại đầu vào áp dụng cho lần giao.
- Không có phiếu mở/chưa biết trong bộ số này; việc đó là giả định của bài tập, không phải kết luận về nguồn thật.

Nhóm D là dưới 20 triệu; nhóm T là từ 20 triệu, gồm bằng ngưỡng. Không phân nhóm theo cấp đã giao vì chính giao sai có thể làm đổi nhóm.

### 5.4. Bảng chờ theo nhóm

| Nhánh đầu vào | Trước: số phiếu | Trước: chờ trung bình | Sau: số phiếu | Sau: chờ trung bình |
|---|---:|---:|---:|---:|
| D — dưới 20 triệu | 80 | 20 phút | 80 | 8 phút |
| T — từ 20 triệu | 20 | 12 phút | 20 | 20 phút |

Trung bình chung có trọng số:

```text
Trước = (80 × 20 + 20 × 12)/100 = 18,4 phút
Sau   = (80 × 8  + 20 × 20)/100 = 10,4 phút
```

Số chung giảm **8 phút**, nhưng:
- Nhóm D giảm **12 phút**.
- Nhóm T tăng **8 phút**.
- Cơ cấu D/T giữ nguyên 80%/20% trong ví dụ; vì vậy, cơ cấu thay đổi không giải thích hướng khác nhau ở bảng này.
- Chưa biết vì sao hai nhóm có diễn biến khác nhau.

Không viết “mọi phiếu nhanh hơn” hoặc “không có tác dụng phụ vì trung bình giảm”. Nhóm T chỉ chiếm 20% số phiếu trong tập nhưng có khó khăn cần nhìn riêng.

### 5.5. Bảng sai cấp cùng phạm vi mẫu

| Nhánh | Trước: sai / mẫu số | Trước: tỷ lệ | Sau: sai / mẫu số | Sau: tỷ lệ |
|---|---:|---:|---:|---:|
| D | 4/80 | 5% | 1/80 | 1,25% |
| T | 1/20 | 5% | 3/20 | 15% |
| Chung | 5/100 | 5% | 4/100 | 4% |

Tỷ lệ chung giảm **1 điểm phần trăm**. Nhóm T lại tăng **10 điểm phần trăm**. Trong kỳ sau, nhóm T có 3 trong 4 phiếu sai đã quan sát; đó là mô tả tập, không tự là ước lượng nguyên nhân hoặc rủi ro tương lai.

Một số chung tốt lên không cho phép bỏ ba phiếu T giao sai. Quy tắc từ 20 triệu vẫn là giám đốc khi đủ điều kiện. Không tạo mức “sai được phép” từ bảng này.

### 5.6. Kết luận đúng phạm vi

Có thể viết:

> Trong hai tập giả lập cùng định nghĩa và cơ cấu, chờ trung bình chung giảm từ 18,4 xuống 10,4 phút, tỷ lệ sai cấp đầu từ 5% xuống 4%. Nhánh từ 20 triệu có chờ tăng 12 lên 20 phút và sai cấp tăng 1/20 lên 3/20, nên số chung che một diễn biến bất lợi ở nhánh này. Đây là tín hiệu cần điều tra và tiếp nhận các phiếu sai; chưa đủ bằng chứng quy tác động khác nhau cho giải pháp hoặc kết luận có ý nghĩa thống kê. Chưa có mục tiêu/SLA hay mức tác động được chấp nhận để gắn nhãn hiệu quả toàn giải pháp đã đạt.

Vì chưa có thiết kế đánh giá và dữ liệu bối cảnh, gọi đây là **khác biệt diễn biến quan sát** hoặc **tín hiệu tác động ngoài dự kiến cần xác minh**. Không khẳng định đã đo tác động nhân quả khác nhau giữa hai nhóm.

### 5.7. Nhóm T là điểm bắt đầu điều tra, không phải nguyên nhân

Có thể lập các câu hỏi:

| Giả thuyết cần kiểm tra | Bằng chứng cần tìm | Điều không được tự suy |
|---|---|---|
| Nhánh T dùng cấu hình/đường phân công khác | Bộ đang dùng, đường gọi và phân công thật | Mọi phiếu T đi qua cùng lỗi |
| Quyền hoặc khả năng tiếp cận công việc khác | Nguồn quyền/hiển thị trước bắt đầu | Người nhận cố tình chậm |
| Tải/khả năng tiếp nhận đổi | Dữ kiện tải, phân công và bối cảnh phù hợp | Vì cấp giám đốc nên đương nhiên phải chờ |
| Mốc thời gian được ghi khác ở T | Định nghĩa, nguồn và mức bao phủ | Dữ liệu sai chỉ vì số không thuận lợi |
| Một thay đổi khác cùng xảy ra | Nhật ký thay đổi và phạm vi ảnh hưởng | Sau triển khai tức là do triển khai |

Đúng 20 triệu là ca ranh giới cần bảo vệ. Không mặc định mọi vấn đề trong nhóm T chỉ nằm tại đúng ngưỡng; cần xem phân bố và đường sử dụng theo dữ kiện.

## 6. Không để phần khó đo biến mất khỏi đánh giá

### 6.1. Bộ dữ liệu chi tiết độc lập

Bảng sau **độc lập với 100 phiếu ở mỗi kỳ phía trên**; không cộng dồn. Nó dùng để học cách giữ mức bao phủ. Cùng ngày/cùng quy ước, mốc chốt **10:00**; mỗi dòng là một phiếu duy nhất.

| Phiếu | Tiền VND | Chứng từ | Cấp giao đầu | Giao đầu | Người nhận đầu bắt đầu |
|---|---:|---|---|---|---|
| P01 | 19.999.999 | Đủ | Trưởng bộ phận, đã xác minh | 09:00 | 09:06 |
| P02 | 20.000.000 | Đủ | Trưởng bộ phận, đã xác minh | 09:10 | 09:14 |
| P03 | 30.000.000 | Đủ | Giám đốc, đã xác minh | 09:20 | Xác nhận chưa bắt đầu tại 10:00 |
| P04 | 5.000.000 | Đủ | Trưởng bộ phận, đã xác minh | 09:30 | Chưa xác minh |
| P05 | 25.000.000 | Thiếu | Giám đốc, đã xác minh | 09:15 | 09:18 |
| P06 | 0 | Đủ | Trưởng bộ phận, đã xác minh | 09:05 | 09:09 |
| P07 | 18.000.000 | Đủ | Chưa xác minh | Chưa xác minh | Chưa xác minh |

Các trạng thái đủ/thiếu được giả định có căn cứ trong bài. Chưa có dữ kiện về nhóm chứng từ chưa xác định ngoài bảng.

### 6.2. Tính và giữ phần ngoài công thức

- Đủ điều kiện nghiệp vụ: P01–P04/P07 → **5 phiếu**.
- Cấp đầu xác minh: P01–P04 → **4/5 = 80%**.
- P02 sai cấp đầu → **1/4 = 25%** trên phần đủ bằng chứng.
- P07 chưa biết cấp đầu, không tự coi đúng.
- Chờ hoàn tất: P01 **6 phút**, P02 **4 phút** → trung bình **5 phút trên 2 phiếu**.
- P03 đang mở **40 phút**.
- P04/P07 chưa đủ dữ kiện chờ.
- P05 vi phạm chứng từ, P06 vi phạm tiền, báo riêng.

Nếu chỉ công bố “chờ trung bình 5 phút”, người đọc không thấy phần đang mở/chưa biết. Nếu loại P02 vì sau đó được chuyển đúng, báo cáo mất chính tác động cần phát hiện.

Không gọi mọi phần thiếu mốc là đang mở. Người dùng đã bắt đầu nhưng nguồn chưa ghi/nhận được cũng là một khả năng. Cần mức bao phủ và bằng chứng trạng thái.

### 6.3. Khác biệt dữ liệu thiếu có thể làm khác biệt nhóm giả

Giả sử trong một phân tích khác, nguồn của kênh X giữ đủ lịch sử còn kênh Y chỉ giữ trạng thái cuối. Tỷ lệ sai cấp của Y có thể thấp hơn do sai đã bị sửa không còn được thấy. Chưa đủ để nói Y tốt hơn.

Cần báo theo nhóm:
- Số đối tượng kỳ vọng/đã nhận.
- Số đủ điều kiện nghiệp vụ.
- Số xác minh cấp đầu.
- Số có chờ hoàn tất, mở và chưa biết.
- Những dữ kiện thiếu/xung đột và nguồn tiếp nhận.

Không gán dữ kiện thiếu là 0 để các nhóm “so được”. Nếu chưa thể đo cùng nghĩa, ghi giới hạn và bổ sung nguồn.

### 6.4. Tốc độ ở người nhận đầu chưa bao phủ hậu quả chuyển lại

Giả sử riêng P02 có:
- Giao đầu 09:10.
- Người sai cấp bắt đầu 09:14.
- Giao lại 09:20.
- Người đúng cấp bắt đầu 09:27.

Ba khoảng là **4 phút**, **17 phút** và **7 phút**:
- 4: giao đầu tới người nhận đầu bắt đầu.
- 17: giao đầu tới đúng cấp bắt đầu.
- 7: giao lại tới đúng cấp bắt đầu.

Nếu chỉ đo 4 phút, hệ quả chuyển lại chưa được bao phủ. Có thể đề xuất thêm phép đo 17/7 theo câu hỏi, giữ tên, nguồn và mẫu số rõ. Không sửa ngầm chỉ số chờ ban đầu.

## 7. Thiết kế hệ thống phát hiện trước và sau thay đổi

### 7.1. Dùng chỉ số kết quả cùng chỉ số cân bằng

IHI đề xuất đọc số đo kết quả, quá trình và cân bằng để biết cải thiện một phần có tạo vấn đề ở phần khác hay không. Bài áp dụng bằng cách giữ thêm các dấu hiệu chất lượng và việc tồn khi theo dõi tốc độ. [IHI — Establishing Measures](https://www.ihi.org/library/model-for-improvement/establishing-measures).

Một bộ theo dõi mẫu:

| Câu hỏi | Dữ kiện/chỉ số xem xét |
|---|---|
| Công việc nhanh hơn ở đâu? | Chờ theo cùng định nghĩa, từng nhóm, số khoảng hoàn tất |
| Chất lượng có bị đổi lấy tốc độ? | Sai cấp đầu, vi phạm tiền/chứng từ |
| Có nhóm bị bỏ lại? | Tập đang mở, tuổi mở, không tiếp cận được và chưa biết |
| Gánh nặng đi đâu? | Chuyển lại, sửa dữ liệu, liên hệ hỗ trợ, thao tác bổ sung có nguồn |
| Có tác động trùng/thiếu? | Đối soát đối tượng và tác động qua điểm nối |
| Có thể tin kết luận tới đâu? | Mức bao phủ, khóa, phiên bản và chất lượng ghi nhận |

Không cần thu mọi dữ liệu “cho chắc”. Chọn theo đường tác động và quyết định. Các chỉ số chưa có nguồn cần được ghi là chưa đo, không tự diễn đạt thành đã kiểm soát.

### 7.2. Chừa chỗ cho tác động chưa có chỉ số từ đầu

Có thể kết hợp:
- Quan sát người dùng hoàn thành công việc và ngoại lệ.
- Hồ sơ sự cố, yêu cầu hỗ trợ và câu hỏi lặp.
- Phản hồi từ người gửi, người nhận, đội sau và bên tích hợp.
- Đối soát dữ liệu/hành vi tại các điểm nối.
- Theo dõi nhóm bỏ dở hoặc chưa tiếp cận được theo định nghĩa.
- Phiên xem xét phát hiện mới và cập nhật giả thuyết.

Phản hồi mở giúp thấy việc mà dashboard chưa đo. Nhưng số người phàn nàn không tự là tỷ lệ người bị ảnh hưởng: khả năng biết kênh, muốn phản hồi và được ghi nhận có thể khác giữa nhóm.

Cần cho người được hỏi mô tả điều đã xảy ra trước khi đưa danh sách nguyên nhân dự kiến. Không chỉ hỏi “giải pháp có nhanh hơn không?” nếu cần biết việc sửa lại, quyền hoặc gánh nặng ở bước sau.

### 7.3. Hỏi cả người thành công, người gặp khó và người chưa dùng

Nếu chỉ phỏng vấn người đã hoàn thành trên kênh mới, sẽ bỏ người bị cản trước đó. Nếu chỉ đọc sự cố, sẽ không thấy những công việc bình thường hoặc lợi ích mới.

Cần có cách chọn phù hợp câu hỏi, ghi nhóm nào chưa tiếp cận và lý do chưa có thông tin. Không gọi các phản hồi thuận tiện là đại diện toàn bộ.

Với một tín hiệu nghiêm trọng có căn cứ, có thể ghi phát hiện và điều phối xử lý theo cơ chế thực tế dù chưa ước lượng được tần suất. Không cần đợi một tỷ lệ tổng để thừa nhận một phiếu đã giao sai.

### 7.4. Theo dõi theo thời gian và điểm xuất hiện

Tác động có thể:
- Xuất hiện ngay tại tiếp nhận.
- Lộ khi xử lý ngoại lệ hoặc truyền lại.
- Tích lũy thành hàng đợi sau một thời gian.
- Chỉ xuất hiện ở một chu kỳ nghiệp vụ có nguồn.
- Thay đổi khi người dùng quen hoặc tạo cách làm vòng.

Một lợi ích ở tuần đầu chưa tự bền vững; một khó khăn học sử dụng ban đầu cũng chưa tự sẽ biến mất. Cần dữ kiện theo thời gian, bối cảnh và hành động đã làm.

Bài không đặt số ngày quan sát hoặc chu kỳ báo cáo. Nhịp xem cần phù hợp công việc, mức tác động và khả năng có dữ liệu để hành động.

## 8. Kiểm chứng tín hiệu và hiểu vì sao các nhóm khác nhau

### 8.1. Hồ sơ phát hiện không đặt nguyên nhân vào tên

Có thể ghi theo mẫu:

```text
Mã/phạm vi phát hiện:
Kỳ vọng hoặc nội dung hồ sơ ban đầu:
Nhóm/công việc liên quan và cách xác định:
Quan sát, nguồn và mức bao phủ:
Lợi ích/trở ngại đã xác minh:
Phần ngoài dự kiến theo hồ sơ nào:
Giả thuyết cơ chế và giải thích khác:
Bằng chứng cần thêm / bằng chứng làm yếu:
Tác động hiện tại và phần chưa biết:
Người tiếp nhận, hành động và cách đánh giá lại:
```

Thay “nhóm T không hợp tác”, ghi “nhánh T có chờ trung bình cao hơn trong tập; chưa có bằng chứng về quyền, khả năng tiếp cận, tải và đường phân công để giải thích”. Thay “hệ mới làm tăng sửa dữ liệu”, ghi số việc sửa đã xác minh, mốc và nguồn trước khi nêu giả thuyết.

Không cần chờ đủ nguyên nhân để ghi tác động có thật. Nhưng không đưa nhãn nguyên nhân chưa kiểm chứng vào báo cáo như sự kiện.

### 8.2. Tìm cơ chế giữa thay đổi và hệ quả

Ví dụ **giả định để điều tra**, chưa phải kiến trúc thật:

```text
Thay đổi định tuyến hoặc cách tiếp cận công việc
              |
              +--> Đầu ra chọn cấp / ánh xạ / cấp giao đầu
              |                       |
              |                       v
              |                  Chuyển lại / việc sửa
              |
              +--> Công việc hiển thị, quyền và khả năng nhận
                                      |
                                      v
                               Mốc bắt đầu xử lý
```

Mỗi mũi tên cần căn cứ. Đầu ra chọn giám đốc không tự là phân công giám đốc thật. Cấp giao sai có thể làm thêm việc chuyển lại nhưng người nhận đầu vẫn bắt đầu nhanh; chỉ số chờ đầu có thể không tăng.

Khi nghi hệ quả ở đội hỗ trợ, cần nối yêu cầu hỗ trợ với công việc và nguồn phù hợp, tránh đếm cùng một phiếu được nhiều người báo thành nhiều tác động độc lập.

### 8.3. So các trường hợp có và không có dấu hiệu

Có thể chọn các ca tương đương theo mục đích để hỏi:
- Cùng nhánh/đường nhưng ca nào không gặp vấn đề, khác điều kiện gì?
- Cùng đầu vào nhưng bộ/cấu hình hoặc kênh nào khác?
- Một nhóm cùng kết quả nhưng có mức nguồn lực hoặc hỗ trợ khác không?
- Khó khăn xuất hiện trước hay sau thay đổi?
- Cách ghi nhận có đổi đúng lúc phát hiện không?

Không chỉ thu ca phù hợp với giả thuyết. Nếu có bằng chứng trái dự đoán, giữ trong hồ sơ và xem lại cách giải thích.

Một ca tái hiện có kiểm soát có thể làm rõ cơ chế trong phạm vi đã kiểm tra. Nó chưa ước lượng mức tác động toàn nhóm. Không tự thao tác giao dịch thật để tạo tác dụng phụ cho việc kiểm chứng.

### 8.4. Kết quả khác giữa nhóm khác tác động khác do giải pháp

Hai nhóm có chờ sau triển khai lần lượt 8 và 20 phút chưa chứng minh giải pháp giúp nhóm đầu và hại nhóm sau. Nhóm sau có thể vốn chờ lâu hơn hoặc chịu thay đổi khác.

Ngay cả bảng trước/sau theo nhóm ở mục 5 cũng chưa tách được:
- Xu hướng sẵn có của từng nhóm.
- Tải và khả năng tiếp nhận.
- Chọn nhóm triển khai.
- Mùa vụ hoặc sự kiện đồng thời.
- Khác biệt nguồn và mức theo dõi.
- Tác động lan truyền giữa nhóm.

Để kết luận tác động nhân quả khác nhau, cần thiết kế đánh giá và phân tích phù hợp, có câu hỏi so **mức tác động giữa các nhóm**, thay vì chỉ nói một nhóm có thay đổi “đáng chú ý” còn nhóm kia không. Hai kết luận riêng của hai nhóm không tự thay phép đánh giá chênh lệch giữa chúng.

Bài không tính kiểm định, khoảng tin cậy hoặc cỡ mẫu từ các bảng minh họa. Những kết luận cần suy rộng phải được hỗ trợ bởi chuyên môn và dữ liệu phù hợp.

### 8.5. Đừng điều chỉnh mất chính hệ quả cần đánh giá

Nếu giải pháp khiến người dùng chuyển sang kênh mới, cơ cấu kênh sau thay đổi là một phần kết quả. Chỉ phân tích những người đã chọn kênh đó có thể bỏ nhóm không tiếp cận được.

Nếu giải pháp làm tăng tiếp nhận một loại công việc mới, điều chỉnh cơ cấu để trả lời “cùng loại công việc thì sao?” có thể hữu ích. Nhưng còn phải báo tác động thực tế của toàn bộ khối lượng mới.

Tách rõ:
- Trải nghiệm/kết quả thật của các nhóm đang có.
- So trong cơ cấu cố định, nếu câu hỏi cần.
- Tác động tổng hoặc tác động có điều kiện đang muốn đánh giá.

Không dùng số chuẩn hóa để xóa gánh nặng thực tế. Cũng không dùng sự tăng tổng công việc để kết luận năng lực xử lý từng loại đã kém nếu chưa phân tích tương ứng.

### 8.6. Kiểm tra lợi ích ngoài dự kiến với cùng mức cẩn trọng

Ví dụ người dùng nói ít phải hỏi lại vì thấy rõ phiếu đang ở đâu. Có thể là lợi ích mới cần đo:
- Giữ nội dung, nhóm và thời điểm phản hồi.
- Xem hồ sơ liên hệ/quan sát công việc theo cùng phạm vi.
- Kiểm tra liệu việc hỏi có chuyển sang kênh không được ghi nhận.
- Xác định cơ chế nào có thể tạo lợi ích.
- Xem nhóm nào chưa có lợi ích tương tự.

Một vài lời khen giúp tạo giả thuyết, chưa tự là phần trăm tiết kiệm. Không nhân một nhận xét thuận lợi với toàn bộ người dùng để đưa vào lợi ích đã hiện thực hóa.

Nếu lợi ích được củng cố, có thể cập nhật hồ sơ giá trị theo cơ chế thực tế, giữ nguồn và giả định. Đừng bỏ lợi ích có thật chỉ vì nó không nằm trong KPI ban đầu.

## 9. Xử lý phát hiện và theo dõi hành động

### 9.1. Đánh giá ưu tiên theo tác động và mức hiểu biết

Có thể xem:
- Công việc nào bị dừng, sai hoặc phát sinh tác động trùng.
- Phạm vi đã xác minh và phần có thể lan rộng.
- Mức độ nghiêm trọng, khả năng sửa/thu hồi và tính cấp bách theo nguồn thực tế.
- Nhóm nào chưa có cách tiếp tục công việc được phép.
- Dữ liệu hoặc tác động có còn tiếp diễn không.
- Mức bằng chứng và điều cần xác minh trước hành động.
- Khả năng biện pháp xử lý tạo tác dụng phụ khác.

Tần suất nhỏ không tự là ít quan trọng; nhiều báo cáo cũng có thể cùng một sự cố. Bài không tạo mức P1/P2, SLA phản hồi hoặc ngưỡng tự động dừng.

Khi có hành vi trái quy tắc đã xác minh, ghi nhận và điều phối xử lý theo trách nhiệm. Không trì hoãn ghi vấn đề chỉ vì chưa biết toàn bộ tác động nhân quả.

### 9.2. Chọn hành động tương ứng câu hỏi

| Phát hiện/giới hạn | Việc cần xem xét |
|---|---|
| Đã xác minh giao sai cấp | Xử lý đối tượng chịu ảnh hưởng theo quyền; điều tra cơ chế và phạm vi liên quan |
| Chưa biết phần dữ liệu của một nhóm | Bổ sung nguồn, giữ chưa biết và giới hạn kết luận |
| Có dấu hiệu gánh nặng chuyển sang hỗ trợ | Xác minh công việc, nguồn thời gian/tần suất và cơ chế chuyển gánh nặng |
| Nhóm không tiếp cận được | Làm rõ quyền, kênh, dữ liệu và cách tiếp tục công việc phù hợp |
| Giả thuyết tác dụng phụ chưa đủ chứng cứ | Thu dữ liệu có mục đích, kiểm tra ca tương phản và giải thích khác |
| Lợi ích mới được ủng hộ | Định nghĩa, xác minh và cập nhật hồ sơ giá trị nếu phù hợp |

Hành động có thể là điều tra, giảm tác động, sửa cơ chế, thay thiết kế hoặc thay mô hình hỗ trợ. Chưa có bằng chứng thì không tự chọn “đào tạo thêm” hay “thay hệ thống” làm đáp án chung.

### 9.3. Biện pháp khắc phục phải bảo vệ nhóm khác

Ví dụ nếu nhánh T có lỗi ánh xạ đã được kiểm chứng, sửa ánh xạ cần bảo vệ nhánh D và các đường sử dụng liên quan. Nếu tăng ưu tiên cho T, cần biết có ảnh hưởng thời gian/công việc của D hoặc nhóm khác không.

Nếu thêm kiểm tra chứng từ, giữ tiền phải nguyên dương được kiểm tra trước. Nếu đơn giản hóa giao diện, không bỏ dữ kiện cần cho người nhận xử lý đúng. Nếu dùng hỗ trợ thủ công, cần tính công việc và trách nhiệm tiếp tục, không chỉ chuyển khó khăn ra khỏi màn hình.

Bài không tự cho phép đổi thứ tự ưu tiên, sửa dữ liệu thật hoặc triển khai biện pháp. Cần quyết định và quyền theo cơ chế thực tế.

### 9.4. Viết hành động có cách đánh giá lại

Mẫu rút gọn:

```text
Phát hiện và phạm vi:
Nhóm/công việc chịu ảnh hưởng:
Bằng chứng và phần chưa biết:
Cơ chế/giả thuyết đang xử lý:
Hành động đề xuất, người nhận và phụ thuộc:
Điều kiện/quyền cần có:
Ca hoặc dữ liệu kiểm chứng:
Chỉ số chất lượng/tác dụng phụ theo nhóm:
Điều kiện đánh giá lại hoặc mở rộng điều tra:
```

Không chỉ viết “cải thiện trải nghiệm nhóm T”. Có thể đề xuất xác minh đường phân công, quyền và mốc bắt đầu của tập T theo cùng định nghĩa; sau đó xử lý cơ chế đã có căn cứ và theo dõi kết quả nhóm T/D.

Thời hạn, ngưỡng và tên người cần được xác lập trong công việc thật. Không tự đưa một hạn tùy ý vào bài học.

### 9.5. Theo dõi sau hành động không chỉ kiểm tra KPI chung

Cần xem:
- Ca gốc/đối tượng đã chịu ảnh hưởng được xử lý tới đâu.
- Cơ chế lỗi hoặc trở ngại còn tái hiện trong phạm vi nào.
- Kết quả từng nhóm và mức bao phủ có thay đổi không.
- Tác dụng phụ có chuyển sang nơi khác không.
- Có phần người dùng hoặc công việc mới được đưa vào quan sát không.
- Giả thuyết nguyên nhân được củng cố hoặc cần sửa thế nào.

Đã thực hiện một thay đổi khác với đã xác nhận nó có ích. Một ca đạt khác với toàn bộ nhóm đã tốt lên. Nếu nhiều hành động cùng xảy ra, không gán mọi cải thiện cho một hành động riêng.

## 10. Báo cáo tác động để người đọc thấy cả phân bố

### 10.1. Bảng phát hiện nên nối kết quả với nhóm

| Mục | Nội dung |
|---|---|
| Thay đổi/kỳ vọng | Mục tiêu, cơ chế và nhóm dự kiến |
| Phát hiện | Lợi ích, trở ngại, chuyển gánh nặng hoặc khác biệt quan sát |
| Nhóm/phạm vi | Cách xác định, số đối tượng và phần chưa xác định |
| Dữ liệu | Định nghĩa, nguồn, kỳ/mốc, số quan sát và mức bao phủ |
| Kết quả chung/theo nhóm | Không chỉ giữ một mức tổng |
| Căn cứ ngoài dự kiến | Hồ sơ kỳ vọng đang dùng; nếu thiếu thì ghi rõ |
| Cơ chế và giải thích khác | Bằng chứng ủng hộ, phản bác và phần chưa biết |
| Tác động hiện tại | Công việc, người/bên liên quan và dữ kiện đã xác minh |
| Kiến nghị | Hành động, người tiếp nhận và cách đánh giá lại theo cơ chế thực tế |
| Giới hạn | Điều chưa suy rộng, chưa quy nguyên nhân hoặc chưa đo |

Một báo cáo có thể dùng biểu đồ nhóm nếu giúp đọc, nhưng phải giữ mẫu số và trạng thái thiếu. Không ẩn nhóm ít đối tượng vào nhãn “khác” nếu chính nhóm đó đang có vấn đề cần xem xét.

### 10.2. Mẫu đoạn kết luận cho bộ số 100 phiếu

> Số chung trong hai tập giả lập cho thấy chờ và sai cấp đầu thấp hơn, nhưng nhánh từ 20 triệu có diễn biến bất lợi ở cả hai chỉ số. Cơ cấu hai nhánh giữ nguyên trong tập nên thay tỷ trọng không giải thích chênh lệch này; nguyên nhân còn cần kiểm tra ở đường thực hiện, điều kiện tiếp nhận, nguồn lực và bối cảnh. Những phiếu sai đã quan sát cần được tiếp nhận xử lý theo trách nhiệm, trong khi việc quy tác động khác nhau cho giải pháp vẫn cần bằng chứng bổ sung. Không có căn cứ từ bảng để nói mọi nhóm được lợi hoặc toàn bộ giá trị giải pháp đã đạt.

Đoạn này không thay bảng chi tiết. Nó cũng không khẳng định nhóm T có đặc điểm con người nào ngoài nhánh đầu vào được nêu.

### 10.3. Ghi cả điều không biết

Ví dụ:
- Chưa có nguồn cho công việc sửa lại ở hỗ trợ.
- Chưa liên hệ được nhóm không tiếp tục trên kênh mới.
- Chưa có dữ liệu ở một chu kỳ nghiệp vụ.
- Chưa xác minh được phần cấp giao đầu của một đường.
- Chưa có thiết kế so sánh để quy nguyên nhân.

Điều chưa đo không phải không có tác động. Nhưng cũng không tự là bằng chứng tác động xấu. Ghi đúng trạng thái để người đọc chọn việc cần làm rõ.

### 10.4. Giữ hồ sơ cập nhật

Khi thêm nhóm hoặc chỉ số sau phát hiện, ghi:
- Vì sao bổ sung.
- Định nghĩa và nguồn mới.
- Đó là giả thuyết thăm dò hay phần được thiết kế trước.
- Có tính lại dữ liệu cũ được không.
- Kết luận trước cần thay đổi phần nào.
- Ai nhận theo dõi và cập nhật theo cơ chế thực tế.

Không đổi mẫu số âm thầm để số xấu biến mất. Không viết lại hồ sơ kỳ vọng để biến mọi tác động thành đã biết trước.

## 11. Ví dụ bổ sung: số việc giảm nhưng gánh nặng tăng

### 11.1. Đếm hồ sơ chưa đủ để biết công việc nhẹ hơn

**Tập số giả lập độc lập**, không thuộc các bảng phê duyệt ở trên. Giả sử hai kỳ có cùng độ dài, phạm vi dịch vụ và định nghĩa việc hỗ trợ. Mỗi việc hỗ trợ được đếm duy nhất; mọi khoảng **thời gian thao tác chủ động** trong bảng đã được ghi nhận đủ, không phải thời gian chờ. Bảng không bao phủ các loại công việc khác ngoài phạm vi đã nêu.

| Kỳ | Số việc hỗ trợ | Thao tác chủ động trung bình mỗi việc | Tổng thời gian thao tác |
|---|---:|---:|---:|
| Trước | 80 | 3 phút | 240 phút |
| Sau | 40 | 8 phút | 320 phút |

Số việc giảm **50%**, nhưng tổng thao tác trong tập tăng **80 phút**, tương đương khoảng **33,3%** so 240 phút.

Có thể có ít việc hỏi đơn giản hơn nhưng các việc còn lại đòi hỏi đối soát nhiều hơn; đó là một giả thuyết cần phân loại nội dung và bằng chứng. Bảng chưa chứng minh giải pháp gây tăng gánh nặng hoặc đội hỗ trợ làm kém hiệu quả.

Nếu KPI chỉ là số việc, nó có thể bỏ mức độ phức tạp và thời gian. Nếu chỉ đo trung bình mỗi việc, lại không thấy số lượng. Cần đọc cùng khối lượng, công việc, mức bao phủ và điều kiện thực hiện.

### 11.2. Không nhầm thời gian thao tác với thời gian chờ

Ví dụ này có dữ kiện thao tác chủ động theo giả định nên mới cộng được tổng thao tác. Không lấy thời gian chờ của phiếu phê duyệt nhân với số phiếu để gọi là lao động phải bỏ ra.

Nếu muốn quy thành tiền hoặc năng lực tiết kiệm, còn cần nguồn đơn giá, cách hiện thực hóa và các công việc liên quan. Bài chưa có các dữ kiện đó.

Một gánh nặng chưa được quy tiền vẫn có thể cần xem xét. Không loại phản hồi về việc sửa lại vì “không có ROI”.

## 12. Các tình huống độc lập cần bảo vệ khi tìm tác dụng phụ

### 12.1. Hoàn tiền: khử trùng có thể gộp nhầm yêu cầu mới

Dữ kiện riêng:
- Đơn **900.000 đồng**.
- Hai yêu cầu hoàn nghiệp vụ riêng **300.000** và **200.000 đồng**.
- Yêu cầu thứ hai truyền hai lần.

Kết quả cần giữ: tổng hoàn duy nhất **500.000 đồng**, còn **400.000 đồng**. Lần truyền lại không tạo khoản thứ ba.

Nếu cải thiện chống tác động trùng, cần xem cả:
- Truyền lặp của cùng yêu cầu không tạo tác động mới.
- Hai yêu cầu mới riêng vẫn được xử lý riêng.
- Yêu cầu đang dở không bị bỏ sót vì đã thấy định danh ở một bước trước.
- Trạng thái chưa xác minh tác động không bị tự coi thất bại rồi thử lại.
- Báo cáo không đếm lần truyền/bản sao thành yêu cầu mới.

Một ca hoàn tổng đúng chưa chứng minh cơ chế nhận diện không làm hại các yêu cầu mới khác. Đặc biệt, không dùng số tiền như khóa duy nhất: hai yêu cầu mới có thể cùng giá trị. SUM(DISTINCT số tiền) có thể cho 500.000 trong mẫu nhưng vẫn sai cách nhận diện.

Dữ kiện chưa cho khóa kỹ thuật hoặc hợp đồng thử lại hoàn tiền. Cần làm rõ, không mượn mã vận đơn/mã sự kiện của giao hàng. Ba dòng log truyền chưa chứng minh ba tác động thật, và một màn hình tổng đúng chưa tự đối soát mọi tác động ở bên khác.

Các nhóm phân tích có thể theo điều kiện nhận diện/phạm vi đã xác nhận, không tự phân người dùng thành “tốt/xấu” từ việc họ thử lại.

### 12.2. Giao hàng: giữ lịch sử khi cải thiện trạng thái hiện tại

Dữ kiện riêng: sự kiện API có thể **sai thứ tự, gửi trùng hoặc thất lạc**; đối soát theo **mã vận đơn + mã sự kiện**.

Một cách sửa hiển thị trạng thái có thể làm mất lịch sử, gộp nhầm vận đơn hoặc bỏ sự kiện tới muộn nếu thiết kế không phù hợp. Đây là nguy cơ cần kiểm tra, không phải kết luận mọi cách sửa đều gây ra.

Cần tách:
- Lần tiếp nhận kỹ thuật.
- Sự kiện duy nhất theo khóa ghép.
- Nội dung và tác động đã áp dụng.
- Lịch sử nhận/áp dụng.
- Trạng thái hiện tại tính theo quy tắc đã xác nhận.
- Phần chưa đối soát hoặc chưa đủ dữ kiện.

**Ví dụ độc lập:** nguồn đã xác nhận ba khóa (VA, E1), (VA, E2), (VB, E1). Đích nhận hai bản cùng nội dung của (VA, E1) và một bản (VB, E1); phạm vi chuyển tại mốc đang xét phải bao phủ cả ba.

Đích có **2 khóa duy nhất**, thiếu **(VA, E2)**. Không gộp hai vận đơn chỉ vì cùng E1. Ba lần nhận không phải ba sự kiện duy nhất.

Chưa có nghĩa thứ tự của E1/E2 hoặc quy tắc trạng thái, nên chưa suy trạng thái cuối. Không lấy bản tới sau làm đúng chỉ vì nhận sau. Không phủ nhận sự kiện ở nguồn vì chưa có ở đích. Cùng khóa khác nội dung, nếu xuất hiện, cần căn cứ xử lý riêng.

Nếu phân tích theo bên gửi hoặc đường nhận, cần mức bao phủ và định nghĩa tương đương; không gọi một nhóm tốt hơn chỉ vì dữ liệu của nhóm đó thiếu hơn. Bài không tự thêm trạng thái, số thứ tự, SLA hoặc cơ chế phát lại.

### 12.3. Hai CRM: theo dõi người chưa tiếp cận, không chỉ người đăng nhập

Fit-Gap so sánh **hai phương án CRM**. Dữ kiện chưa có quyết định chọn hoặc dữ liệu vận hành, nên không tự tuyên bố một phương án đã triển khai hay nhóm nào hưởng lợi.

Nếu một phương án được dùng trong giả định học tập, các câu hỏi có thể là:
- Công việc nào nhanh hơn và ai chưa thực hiện được?
- Người không đăng nhập có thiếu quyền/dữ liệu, không có công việc hay đang dùng kênh khác?
- Người mới và người đã quen có khác bối cảnh/hỗ trợ không?
- Đội sau có phải nhập lại hoặc đối soát nhiều hơn?
- Một trường thông tin bị đơn giản hóa có làm mất dữ kiện cần cho công việc khác?

Điểm Fit-Gap cao không tự chứng minh lợi ích vận hành. Số đăng nhập nhiều không tự có lợi, số ít không tự có hại. Cần nguồn, định nghĩa và giả thuyết cụ thể.

Không thu thêm đặc điểm cá nhân chỉ để có nhiều nhóm; lựa chọn dữ liệu phải phục vụ câu hỏi và theo cơ chế thực tế.

### 12.4. Ba hồ sơ nhà cung cấp: đừng gọi kiểm soát đúng là tác hại cần bỏ

Bài nhà cung cấp có **ba hồ sơ độc lập với hai CRM**. Bên **chưa chứng minh đủ điều kiện phải bị loại trước chấm điểm** trong phạm vi đang xét.

Nếu người dùng báo một hồ sơ không chấm được, cần kiểm tra điều kiện và căn cứ. Với hồ sơ chưa chứng minh đủ, việc chặn vào chấm có thể đúng quy tắc. Không gọi đó là tác dụng phụ cần giải quyết bằng cách cho chấm.

Vẫn có thể điều tra xem:
- Người nộp có biết bằng chứng cần làm rõ không, theo nguồn thực tế?
- Trạng thái “chưa chứng minh” có bị ánh xạ nhầm thành “đủ” không?
- Hồ sơ đã đủ có bị chặn sai không?
- Kết quả sàng lọc và điểm/tiêu chí có giữ phiên bản không?
- Mục tiêu xử lý nhanh có ép người thực hiện bỏ bước sàng lọc không?

Không tự bịa điều kiện, danh mục tài liệu hoặc chính sách bổ sung. Nếu có cơ chế bổ sung, xác minh hoàn tất trước chấm theo phạm vi được xác nhận. Điểm cao không bù điều kiện bắt buộc.

Ba hồ sơ không phải ba CRM, và không cộng thành năm lựa chọn chung với bài Fit-Gap.

## 13. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách làm phù hợp |
|---|---|---|
| Chỉ xem KPI tổng | Che nhóm nhỏ hoặc gánh nặng ở bước sau | Xem nhóm, công việc và mức bao phủ |
| Chỉ hỏi người đã dùng thành công | Bỏ người bị cản trước khi dùng | Có cách tìm người chưa tiếp cận/bỏ dở |
| Gọi mọi phát hiện sau triển khai là tác động do triển khai | Vượt bằng chứng thời gian | Tách quan sát, cơ chế và đánh giá nhân quả |
| Phân nhóm theo cấp đã giao để đo nhánh quy tắc | Sai cấp có thể đổi nhóm | Dùng tiền đầu vào có căn cứ khi phù hợp |
| Loại phiếu khó/thiếu dữ liệu khỏi mọi thông tin | Nhóm bị ảnh hưởng biến mất | Báo phần mở, chưa biết và nguồn cần bổ sung |
| Gán thiếu mốc bằng 0 | Tạo cải thiện giả | Giữ trạng thái chưa xác minh |
| Coi nhiều phàn nàn là tỷ lệ tác động | Người báo không đại diện toàn tập | Giữ đơn vị báo cáo và đối tượng duy nhất |
| Chia nhiều lát cắt rồi chỉ giữ số xấu/tốt | Dễ chọn dao động tình cờ | Ghi phân tích thăm dò và kiểm chứng phù hợp |
| Số việc giảm thì nói gánh nặng giảm | Bỏ độ phức tạp/thời gian | Xem khối lượng cùng nội dung và thao tác |
| Gộp lợi ích và vi phạm vào một điểm | Tốc độ có thể che quy tắc | Giữ điều kiện bắt buộc và các kết quả riêng |
| Chỉ chú ý tác động bất lợi | Bỏ lợi ích mới có thật | Kiểm chứng cả hai theo cùng mức cẩn trọng |
| Sửa cho một nhóm mà không xem nhóm khác | Chuyển khó khăn sang nơi khác | Kiểm chứng theo đường tác động và theo dõi lại |
| Gọi kiểm soát đúng là lỗi vì cản hoàn thành | Có thể bỏ điều kiện bắt buộc | Đối chiếu nguồn trước khi đổi hành vi |
| Thay hồ sơ kỳ vọng sau khi thấy kết quả | Không biết điều gì thật sự mới | Giữ phiên bản và lý do cập nhật |

## 14. Bài tập thực hành

Các tình huống dưới đây là giả lập. Không cộng dồn các bảng độc lập. Hãy làm trước khi xem mục 15.

### Bài 1. Đọc kết quả tổng và theo nhóm

Dùng bộ số 100 phiếu mỗi kỳ ở mục 5. Tất cả đủ điều kiện nghiệp vụ, cấp đầu và khoảng chờ hoàn tất đã xác minh:

| Nhánh | Trước: n | Trước: chờ | Trước: sai | Sau: n | Sau: chờ | Sau: sai |
|---|---:|---:|---:|---:|---:|---:|
| D — dưới 20 triệu | 80 | 20 phút | 4 | 80 | 8 phút | 1 |
| T — từ 20 triệu | 20 | 12 phút | 1 | 20 | 20 phút | 3 |

Hãy:
1. Tính chờ chung và tỷ lệ sai chung trước/sau.
2. Tính thay đổi mỗi nhóm, với tỷ lệ dùng điểm phần trăm.
3. Viết kết luận không che nhóm T.
4. Cơ cấu thay đổi có giải thích được bảng này không?
5. Nêu ba giả thuyết cần kiểm tra trước khi quy khác biệt tác động cho giải pháp.
6. Có được chuyển phiếu đúng 20 triệu sang nhóm D vì đã giao trưởng bộ phận không?

### Bài 2. Nhóm ngoài công thức vẫn cần xuất hiện

Dùng P01–P07 ở mục 6. Không có thêm dữ kiện:
1. Tính sai cấp trên phần đủ bằng chứng và mức xác minh cấp đầu.
2. Tính chờ hoàn tất, tuổi mở và số chưa đủ dữ kiện.
3. Phân loại P05/P06.
4. Nêu vì sao số 5 phút không đại diện cho mọi phiếu trong tập.
5. Nếu một báo cáo xóa P02 vì đã chuyển đúng, tác động nào bị che?
6. Nêu ba khoảng của P02 khi dùng các mốc ở mục 6.4.

### Bài 3. Số việc và gánh nặng

Dùng tập hỗ trợ độc lập:
- Trước: 80 việc duy nhất, 3 phút thao tác chủ động trung bình.
- Sau: 40 việc duy nhất, 8 phút thao tác chủ động trung bình.
- Cùng độ dài kỳ, phạm vi, định nghĩa và mọi thời gian trong bảng đủ dữ kiện.

Hãy:
1. Tính phần trăm giảm số việc, tổng thao tác mỗi kỳ và phần trăm thay đổi tổng.
2. Viết kết luận mô tả.
3. Nêu hai giả thuyết cần kiểm tra.
4. Vì sao chưa thể đổi các phút đó thành tiền hoặc gọi giải pháp là nguyên nhân?
5. Có được dùng thời gian chờ phê duyệt thay thời gian thao tác để suy cùng kết quả không?

### Bài 4. Thiết kế cách tìm tác động chưa có trong dashboard

Giả định một thay đổi được kỳ vọng giúp người dùng gửi công việc nhanh hơn. Báo cáo chỉ đếm các lượt đã gửi thành công trên kênh mới. Nhóm có:
- Một số phản hồi rằng đội sau phải nhập lại dữ liệu.
- Một số người chưa dùng kênh mới, chưa rõ lý do.
- Một lời khen rằng dễ biết công việc đang ở đâu.
- Chưa có dữ liệu tác vụ nhập lại, tập người đủ điều kiện tiếp cận hoặc cơ chế tạo lợi ích.

Hãy:
1. Lập ba phát hiện/câu hỏi, gồm trở ngại, nhóm chưa thấy và lợi ích mới.
2. Nêu nguồn định lượng và định tính cần tìm.
3. Phân biệt điều đã quan sát với kết luận nguyên nhân.
4. Nêu cách tránh chỉ hỏi người dùng thành công.
5. Chọn một hành động điều tra có phạm vi và bằng chứng đánh giá lại, không tự đặt quyền hoặc hạn.

### Bài 5. Bốn tình huống độc lập

**a. Hoàn tiền:** đơn 900.000 đồng, hai yêu cầu riêng 300.000 và 200.000; yêu cầu thứ hai truyền hai lần. Nhóm đề xuất khử trùng theo số tiền để không tạo tác động lặp. Nêu kết quả cần giữ và tác dụng phụ phải kiểm tra.

**b. Giao hàng:** nguồn có (VA, E1), (VA, E2), (VB, E1); đích nhận hai bản cùng nội dung của (VA, E1) và một bản (VB, E1), phải bao phủ cả ba. Nêu quan sát theo khóa, điều chưa biết về nguyên nhân/trạng thái và nguy cơ khi chỉ giữ bản nhận cuối.

**c. CRM:** Fit-Gap có hai phương án, chưa có quyết định chọn. Người phân tích chỉ muốn khảo sát người đã đăng nhập một phương án. Nêu điều cần làm rõ trước đánh giá và nhóm có thể bị bỏ sót.

**d. Nhà cung cấp:** ba hồ sơ độc lập với CRM; C chưa chứng minh đủ điều kiện nên bị chặn chấm. Người dùng gọi đây là tác động bất lợi cần bỏ kiểm soát. Nêu cách xác minh và giới hạn hành động.

## 15. Gợi ý tự đối chiếu

### Bài 1

**Chờ chung:**

```text
Trước = (80 × 20 + 20 × 12)/100 = 18,4 phút
Sau = (80 × 8 + 20 × 20)/100 = 10,4 phút
Giảm quan sát = 8 phút
```

**Sai cấp:**
- Trước: **(4 + 1)/100 = 5%**.
- Sau: **(1 + 3)/100 = 4%**.
- Chung giảm **1 điểm phần trăm**.

**Theo nhóm:**
- D: chờ giảm **12 phút**; sai từ **4/80 = 5%** xuống **1/80 = 1,25%**, giảm **3,75 điểm phần trăm**.
- T: chờ tăng **8 phút**; sai từ **1/20 = 5%** lên **3/20 = 15%**, tăng **10 điểm phần trăm**.

Kết luận mẫu:

> Hai chỉ số chung trong tập thấp hơn sau thay đổi, nhưng nhánh từ 20 triệu có chờ và tỷ lệ sai cấp cao hơn. Cơ cấu hai nhánh không đổi, nên không giải thích được diễn biến khác nhau bằng việc thay tỷ trọng trong bảng này. Cần tiếp nhận các ca sai và điều tra điều kiện thực hiện của T; chưa đủ bằng chứng quy nguyên nhân hoặc tác động nhân quả khác nhau cho giải pháp.

Ba giả thuyết có thể xem là đường/cấu hình phân công khác, quyền/khả năng tiếp cận công việc khác và tải/nguồn lực hoặc thay đổi đồng thời. Cần nguồn cho từng giả thuyết, kiểm tra trường hợp tương phản và bằng chứng làm yếu.

Đúng 20 triệu thuộc T theo tiền đầu vào. Không chuyển sang D vì đã giao trưởng bộ phận; việc đó sẽ để chính lỗi quyết định nhóm và làm méo phép đánh giá.

### Bài 2

- Nhóm đủ điều kiện nghiệp vụ: P01–P04/P07 → **5**.
- Cấp đầu xác minh: P01–P04 → **4/5 = 80%**.
- P02 sai → **1/4 = 25%** trên phần đủ bằng chứng.
- P07 chưa biết cấp đầu, không tự coi đúng.
- Chờ hoàn tất: **6 và 4 phút**, trung bình **5 phút trên 2 phiếu**.
- P03 mở **40 phút** tại chốt.
- P04/P07 chưa đủ dữ kiện chờ.
- P05 vi phạm chứng từ; P06 vi phạm kiểm tra tiền, báo riêng.

Số 5 phút chỉ mô tả hai khoảng hoàn tất hợp lệ trong nhóm đủ điều kiện. Nó không mô tả chờ cuối của P03 hoặc các phiếu chưa biết mốc, cũng không nói công việc đã duyệt xong.

Xóa P02 sau chuyển đúng sẽ che sai cấp đầu, việc chuyển lại và khoảng tới đúng cấp. Cần giữ lịch sử, không biến hành động khắc phục thành bằng chứng ban đầu không có lỗi.

Ba khoảng P02:
- Giao đầu tới người nhận đầu bắt đầu: **09:14 − 09:10 = 4 phút**.
- Giao đầu tới đúng cấp bắt đầu: **09:27 − 09:10 = 17 phút**.
- Giao lại tới đúng cấp bắt đầu: **09:27 − 09:20 = 7 phút**.

Không thay các khoảng cho nhau mà giữ tên chỉ số cũ. Không có mục tiêu/SLA trong dữ kiện để gọi một khoảng đạt hay vi phạm SLA.

### Bài 3

```text
Số việc giảm: (80 − 40)/80 = 50%
Tổng trước: 80 × 3 = 240 phút
Tổng sau: 40 × 8 = 320 phút
Tăng tổng: 80 phút
Mức tăng tương đối: 80/240 ≈ 33,3%
```

Kết luận mô tả:

> Trong phạm vi đã cho, số việc hỗ trợ giảm một nửa nhưng tổng thao tác chủ động tăng từ 240 lên 320 phút. Vì mức thao tác mỗi việc cao hơn, không dùng riêng số việc để nói gánh nặng đã giảm.

Giả thuyết có thể là cơ cấu việc còn lại phức tạp hơn, có thêm nhập lại/đối soát, hoặc cách thực hiện/ghi nhận thay đổi. Cần nội dung công việc, nguồn thời gian và bối cảnh để phân biệt; không tự kết luận đội hỗ trợ kém hiệu quả.

Chưa có đơn giá, cách hiện thực hóa chi phí hoặc phạm vi các công việc khác để quy tiền. Chưa có thiết kế đánh giá và bằng chứng cơ chế để gán tăng thao tác cho giải pháp.

Thời gian chờ phê duyệt không phải thời gian thao tác chủ động. Không lấy người dùng chờ 20 phút làm đội hỗ trợ đã lao động 20 phút.

### Bài 4

Ba hướng phát hiện:

| Hướng | Điều đã có | Câu hỏi cần làm rõ |
|---|---|---|
| Chuyển gánh nặng | Có phản hồi đội sau nhập lại | Nhập gì, vì sao, bao nhiêu đối tượng/công việc, nguồn và thời gian? |
| Nhóm chưa thấy | Có người chưa dùng, chưa rõ lý do | Có đủ điều kiện, quyền, dữ liệu và công việc để dùng không; họ tiếp tục ở đâu? |
| Lợi ích mới | Một lời khen về khả năng biết trạng thái | Có giảm việc hỏi lại hoặc khó khăn thực tế; nhóm nào có/không có lợi ích? |

Nguồn có thể gồm quan sát hành trình, phỏng vấn các vai trò, tập đối tượng đủ điều kiện/kênh, quyền, hồ sơ hỗ trợ và dấu vết tác vụ nhập lại. Cần ghi cách chọn và mức bao phủ, tránh đếm báo cáo trùng thành nhiều đối tượng.

Phản hồi là dữ kiện rằng có người báo trải nghiệm đó; chưa tự xác minh phạm vi, tần suất hoặc nguyên nhân. Cần kiểm tra cùng đối tượng, thời điểm và điều kiện, cùng các giải thích khác.

Để tránh chỉ hỏi người thành công, xác định tập đủ điều kiện tiếp cận và tìm cả người bỏ dở/chưa dùng qua kênh được phép; kết hợp người dùng thông thường và đội trước/sau. Nếu chưa tiếp cận được một nhóm, giữ giới hạn đó trong báo cáo.

Hành động điều tra có thể là:

> Trong phạm vi một luồng đã xác định, chọn các trường hợp có phản hồi nhập lại và các trường hợp tương đương không có phản hồi; đối chiếu dữ kiện đầu vào, bước giao nhận và việc thực tế ở đội sau. Giao đầu mối phù hợp xác nhận nhận việc, dùng kết quả quan sát và hồ sơ tác vụ để đánh giá giả thuyết chuyển gánh nặng, đồng thời giữ số trường hợp chưa đủ bằng chứng.

Không tự đặt hạn, quyền truy cập hoặc chính sách chia sẻ dữ liệu. Việc thu dữ liệu theo cơ chế thực tế.

### Bài 5

**a. Hoàn tiền**

Hai yêu cầu riêng phải cho tổng duy nhất **500.000 đồng**, còn **400.000 đồng**. Yêu cầu thứ hai truyền lại không tạo khoản mới.

Khử trùng theo số tiền có thể gộp nhầm hai yêu cầu mới hợp lệ có cùng giá trị. Cần nhận diện ý định theo cơ chế có nguồn, kiểm tra tác động trùng và yêu cầu mới bị bỏ, trạng thái đang dở và nguồn đối chiếu tác động. Dữ kiện chưa cho khóa kỹ thuật/hợp đồng thử lại nên không tự điền.

**b. Giao hàng**

Đích có **2 khóa duy nhất**, thiếu **(VA, E2)** so phạm vi phải bao phủ. Hai bản (VA, E1) cùng nội dung là hai lần nhận cho một khóa, chưa tự là hai tác động.

Nguyên nhân thiếu chưa biết, cần kiểm tra nguồn gửi/nhận/áp dụng và biến đổi. Chưa có nghĩa thứ tự của E1/E2 hoặc quy tắc trạng thái nên chưa kết luận trạng thái cuối.

Chỉ giữ bản nhận cuối có thể mất lịch sử, gộp sai hoặc cho sự kiện nghiệp vụ cũ tới muộn ghi đè trạng thái không phù hợp. Đây là nguy cơ cần kiểm chứng theo quy tắc thực tế, không phải một dãy trạng thái được tự tạo trong bài.

**c. CRM**

Cần làm rõ có phương án nào đã được chọn/dùng, phạm vi công việc và mục tiêu đánh giá, người đủ điều kiện tiếp cận, nguồn quyền/dữ liệu và cách ghi đăng nhập.

Chỉ hỏi người đã đăng nhập có thể bỏ người chưa được cấp quyền, không có dữ liệu/công việc phù hợp, bỏ dở hoặc đang dùng kênh khác. Chưa có dữ kiện thì không gán nguyên nhân cho nhóm đó. Hai CRM là phương án Fit-Gap, không tự là hai nhóm thử nghiệm hoặc một hệ đã triển khai.

**d. Nhà cung cấp**

C chưa chứng minh đủ điều kiện nên bị loại trước chấm trong phạm vi đang xét là phù hợp nguồn. Không bỏ kiểm soát hoặc mở quyền chỉ vì người dùng muốn chấm đủ ba hồ sơ.

Cần xác minh hồ sơ/phiên bản và căn cứ điều kiện, giữ trạng thái chưa chứng minh, xem thông tin cần làm rõ có được trình bày đúng theo nguồn không. Nếu có cơ chế bổ sung, xác minh hoàn tất trước chấm theo phạm vi được xác nhận. Điểm cao không bù điều kiện.

Có thể ghi phản hồi người dùng và điều tra trải nghiệm, nhưng không chuyển phản hồi thành quyền thay quy tắc. Ba hồ sơ độc lập với hai CRM.

## 16. Checklist trước khi kết luận và hành động

- [ ] Hồ sơ kỳ vọng, nhóm dự kiến và rủi ro ban đầu truy được?
- [ ] “Ngoài dự kiến” gắn với hồ sơ cụ thể hoặc được ghi là phát hiện mới theo thông tin hiện có?
- [ ] Lợi ích, bất lợi và điều chưa rõ được phân biệt?
- [ ] Người gửi, người nhận, hỗ trợ, tích hợp và người dùng báo cáo được xem khi có liên quan?
- [ ] Người chưa dùng/bỏ dở/chưa tiếp cận được không bị bỏ khỏi câu hỏi?
- [ ] Nhóm được định nghĩa theo căn cứ và thời điểm phù hợp?
- [ ] Nhóm chồng lấn hoặc chưa xác định được báo rõ?
- [ ] Đúng 20 triệu nằm trong nhánh từ 20 triệu khi phân theo đầu vào?
- [ ] Cấp giao đầu và tiền/chứng từ đúng phiên bản được giữ?
- [ ] Số tổng được đọc cùng số từng nhóm, mẫu số và mức xác minh?
- [ ] Mẫu số 0 không bị gọi là 0% sai?
- [ ] Chờ hoàn tất, tuổi mở và chưa biết được tách?
- [ ] Nhóm thiếu dữ liệu không được tự coi là tốt hơn?
- [ ] Phản hồi được nối với quan sát/nguồn và cách chọn mẫu?
- [ ] Nhiều báo cáo cùng một việc không bị đếm thành nhiều tác động độc lập?
- [ ] Tần suất nhỏ không tự làm tác động mất ưu tiên?
- [ ] Phân tích thăm dò được ghi rõ và có cách kiểm chứng tiếp?
- [ ] Khác biệt kết quả giữa nhóm chưa bị gọi ngay là khác biệt tác động nhân quả?
- [ ] Cơ cấu, lịch, nguồn lực, lan truyền và thay đổi đo được xem xét khi liên quan?
- [ ] Công việc/chi phí chuyển sang bước khác được tìm hiểu?
- [ ] Thời gian chờ không bị quy thành thao tác hoặc tiền khi thiếu căn cứ?
- [ ] Vi phạm nghiệp vụ không bị bù bằng tốc độ hoặc điểm tổng?
- [ ] Lợi ích mới cũng được kiểm chứng, không chỉ tác động bất lợi?
- [ ] Hành động có phạm vi, người nhận, quyền và bằng chứng đánh giá lại theo cơ chế thực tế?
- [ ] Cách khắc phục cho một nhóm được theo dõi tác dụng phụ ở nhóm khác?
- [ ] Cập nhật nhóm/chỉ số/kỳ vọng giữ phiên bản và lý do?
- [ ] Báo cáo không tự trao quyền triển khai, sửa dữ liệu hoặc đổi quy tắc thật?

Checklist giúp chuẩn bị đánh giá; nó không tự xác lập mục tiêu, SLA, mức tác động được phép hoặc quyền quyết định của tổ chức.

## Tài liệu tham khảo

- [IHI — Establishing Measures](https://www.ihi.org/library/model-for-improvement/establishing-measures): tham khảo số đo kết quả, quá trình, cân bằng và việc xem dữ liệu theo nhóm.
- [GOV.UK — Test and Learn](https://www.gov.uk/government/publications/the-magenta-book/test-and-learn-html): tham khảo cách phát hiện hệ quả ngoài dự kiến và kiểm tra điều kiện ở các bối cảnh/nhóm khác nhau.
- [Microsoft Research — Patterns of Trustworthy Experimentation: During-Experiment Stage](https://www.microsoft.com/en-us/research/articles/patterns-of-trustworthy-experimentation-during-experiment-stage/): tham khảo việc chọn lát cắt và theo dõi nhiều khía cạnh trong bối cảnh thử nghiệm.
- Quy tắc tiền/chứng từ, dữ kiện hoàn tiền, hai CRM, ba hồ sơ nhà cung cấp và khóa đối soát giao hàng là dữ kiện học tập được cung cấp cho module. Các tập số, kỳ vọng, mã, cơ chế và gánh nặng minh họa bổ sung là giả lập; không phải kiểm thử, chính sách hoặc bằng chứng tác động của hệ thống thật.
