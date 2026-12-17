# Phân tích đánh đổi thiết kế từ góc nhìn nghiệp vụ

## 1. Mục tiêu: lựa chọn có lý do và biết điều kiện của lựa chọn

Một phương án tự động hóa có thể giảm thao tác thường lệ nhưng tăng công sức tích hợp, phụ thuộc nguồn dữ liệu và việc xử lý ngoại lệ. Một phương án có người xác minh có thể triển khai trong phạm vi nhỏ sớm hơn nhưng cần công suất, phân công và ghi vết. Không có tên gọi “tự động” hoặc “thủ công” nào tự chứng minh phương án tốt hơn cho mọi bối cảnh.

Phân tích đánh đổi thiết kế từ góc nhìn nghiệp vụ giúp trả lời: mỗi phương án hỗ trợ kết quả nào, tác động tới ai, phải bỏ ra gì, điều gì có thể không đạt và bằng chứng nào còn thiếu. BA cùng các chuyên môn làm rõ các mối liên hệ đó để người có quyền lựa chọn hiểu được căn cứ và giới hạn. Bài không thay người thiết kế quyết mọi chi tiết kỹ thuật hoặc biến điểm số thành quyền tự động ra quyết định.

Sau bài này, bạn có thể:

- xác định quyết định thiết kế, mục tiêu và phạm vi cần so sánh;
- phân biệt điều kiện bắt buộc với tiêu chí được phép đánh đổi;
- diễn đạt phương án đủ cụ thể để so cùng một hành trình/kết quả;
- nhìn công sức xây, vận hành, hỗ trợ, chuyển đổi và rủi ro còn lại;
- dùng bảng định tính, mô hình công sức và điểm có trọng số với giả định rõ;
- kiểm tra độ nhạy và chọn việc học khi bất định có thể đổi lựa chọn;
- lập khuyến nghị, điều kiện áp dụng, trách nhiệm và cách đo sau thay đổi;
- giữ quy tắc nghiệp vụ khi giảm phạm vi hoặc chọn một cách thực hiện khác.

**Quy ước:** các phương án, mã, đơn vị, công suất, thang điểm, con số và cơ chế bổ sung trong bài đều là **giả lập hoặc đề xuất học tập**. Bài không báo đã đánh giá một sản phẩm, khảo sát người dùng, kiểm thử hay triển khai thật. Dữ kiện bắt buộc của luồng phiếu nằm ở mục 4. Các ca hoàn tiền, Fit-Gap, nhà cung cấp và API giao hàng là độc lập, không gộp số liệu hoặc hồ sơ.

## 2. Đánh đổi thiết kế là gì?

### 2.1. Đánh đổi cần ít nhất một lợi ích và một hệ quả

Ví dụ **đề xuất**:

> “Chọn bước người xác minh cho phạm vi đầu giúp giảm công việc tích hợp ban đầu nếu đội được phân công sẵn. Đổi lại, mỗi phiếu cần thời gian xử lý của người đó, có thể hình thành hàng đợi và cần cách giữ kết quả/lịch sử. Cần xác nhận công suất và khả năng đối soát trước khi dùng.”

Phát biểu này nêu cơ chế, điều kiện và hệ quả; chưa khẳng định phương án thắng. Câu “thủ công đơn giản hơn” còn thiếu phạm vi: đơn giản cho người xây, người nộp hay vận hành? Câu “tự động sẽ nhanh” cũng chưa phân biệt tốc độ xử lý một bước với thời gian chờ cả hành trình.

Một đánh đổi không chỉ là so hai công nghệ. Có thể là:

- một màn hình nhập chung hay chia nhiều bước;
- kiểm tra theo thời điểm gửi hay chuẩn bị thông tin sớm hơn;
- phạm vi nhỏ trước hay mở nhiều đơn vị/kênh cùng lúc;
- đồng bộ hay bất đồng bộ đối với một phần tương tác;
- cấu hình một giải pháp sẵn có hay xây phần tùy chỉnh;
- người thực hiện, cơ chế tự động hoặc phối hợp cả hai;
- mức chi tiết báo cáo và lượng dữ liệu cần thu từ đầu.

Không mặc định mỗi lựa chọn có một hệ quả duy nhất. Cách chia bước có thể cải thiện hiểu biết nhưng thêm chuyển cảnh; tự động hóa có thể giảm một thao tác nhưng làm ngoại lệ khó hiểu hơn. Cần đi tới tác động đối với công việc thực tế.

### 2.2. Góc nhìn nghiệp vụ bổ sung cho góc nhìn kỹ thuật

| Câu hỏi kỹ thuật có thể nêu | Câu hỏi nghiệp vụ cần nối tới |
|---|---|
| Hợp đồng có trường nào? | dữ kiện đó đủ nghĩa để quyết định gì, ai chịu trách nhiệm nguồn? |
| Cơ chế xử lý có độ trễ bao nhiêu? | người dùng đang chờ việc gì, bao lâu thì ảnh hưởng nhiệm vụ, cách báo trạng thái ra sao? |
| Có thể dùng lại một thành phần không? | hành vi/quyền/dữ kiện có tương đương trong phạm vi mới không? |
| Cần bao nhiêu công sức tích hợp? | giá trị nào được mở, nguồn lực nào bị rút khỏi việc khác, công sức duy trì là gì? |
| Có thể khôi phục mã không? | tác vụ, thông báo, dữ liệu hoặc tiền đã tạo có được xử lý lại như thế nào? |
| Giải pháp chịu tải ra sao? | người xác minh/duyệt/hỗ trợ có tiếp nhận được lượng công việc, điều kiện đo là gì? |

BA không cần tự chọn cơ chế lưu trữ hoặc thuật toán khi không thuộc chuyên môn/quyền. Cần hiểu đủ hệ quả để hỏi đúng người và nối lại với yêu cầu, rủi ro, chi phí cùng kết quả. Người kỹ thuật cũng cần biết mục tiêu và điều kiện nghiệp vụ để không tối ưu một thành phần nhưng làm cả hành trình kém phù hợp.

### 2.3. Độ sâu phân tích theo hệ quả của quyết định

Một thay đổi nội dung có thể thử và sửa nhanh cần hồ sơ gọn. Một đổi nguồn dữ kiện hoặc dịch vụ có tác động tài chính, hồ sơ đang mở và nhiều bên cần phân tích sâu hơn. Không áp một bảng điểm lớn cho mọi lựa chọn hoặc chờ hết mọi bất định tương lai mới làm một việc học nhỏ.

NASA mô tả phân tích quyết định theo mục tiêu, tiêu chí, phương án và bất định, với mức nỗ lực tương xứng hệ quả. Nguồn này cũng phân biệt tiêu chí bắt buộc với tiêu chí tăng lợi ích. Bài tham khảo nguyên tắc so phương án và ghi giới hạn, không áp cơ chế quản trị NASA cho tình huống nội bộ. Xem [NASA — Decision Analysis](https://www.nasa.gov/reference/6-8-decision-analysis/).

## 3. Chốt quyết định và điều kiện trước khi so phương án

### 3.1. Câu hỏi quyết định cần đủ hẹp

Thay “nên tự động hóa không?”, dùng câu hỏi **giả lập**:

> “Với một loại phiếu tại A qua biểu mẫu trong đợt đầu, chọn cơ chế xác minh chứng từ nào để giữ điều kiện tiếp nhận, có người xử lý ngoại lệ và thu được dữ liệu đo, trong phạm vi nguồn lực được xác nhận?”

Cần ghi người/nhóm chịu tác động, phạm vi, thời kỳ so sánh, phần đã có và phần phải thêm. Chưa có nguồn lực hoặc hạn thật thì ghi chưa biết, không tự tạo hạn/budget để một phương án được lợi.

Mẫu thẻ **đề xuất**:

```text
decisionId, câu hỏi và bước được yêu cầu lựa chọn:
nhu cầu/mục tiêu, người dùng và căn cứ:
phạm vi loại hồ sơ, đơn vị, kênh và thời kỳ so sánh:
quy tắc/điều kiện bắt buộc và nguồn:
điều kiện hiện tại, phần đã có, phần cần làm mới:
các phương án đủ nghĩa và phần loại trừ:
tiêu chí, phép đo, giả định và bằng chứng cần:
người cung cấp thông tin, người quyết định theo quyền:
điểm xem lại và bước kiểm chứng sau lựa chọn:
```

### 3.2. Điều kiện bắt buộc đứng trước so lợi ích

Một phương án không đáp ứng điều kiện bắt buộc của phạm vi chưa được đưa vào tập có thể sử dụng chỉ vì giá rẻ hoặc triển khai nhanh. Phân biệt:

| Tình trạng | Cách diễn giải |
|---|---|
| Có bằng chứng đáp ứng trong phạm vi | có thể đưa vào so các tiêu chí còn lại, vẫn giữ giới hạn bằng chứng |
| Chưa có đủ bằng chứng | giữ bất định/công việc cần học; chưa coi đạt hoặc xếp hạng sử dụng như đã đạt |
| Không đáp ứng | loại khỏi tập dùng cho phạm vi hiện tại hoặc đổi phương án/phạm vi rồi đánh giá lại |
| Không áp dụng có căn cứ | ghi lý do theo phạm vi, không tự dùng làm cách né một nghĩa vụ vẫn cần |

“Chưa chứng minh” khác “đã biết không thể đáp ứng”. Nhưng cả hai đều chưa là căn cứ mở hành vi phụ thuộc vào điều kiện đó. Có thể cho phép nghiên cứu/thử trong phạm vi phù hợp; việc đó khác chọn mở luồng thật.

Không tự biến điều kiện bắt buộc thành một tiêu chí chất lượng có thể nhận điểm thấp rồi được giá/tiện ích bù. Đồng thời, yêu cầu được gọi là bắt buộc cần nguồn và phạm vi; không để mọi mong muốn đều trở thành điều kiện loại trừ chỉ vì một bên thích.

### 3.3. Các tiêu chí có thể đánh đổi cần nghĩa rõ

Các nhóm **đề xuất** gồm:

- giá trị tăng thêm: ai làm được gì, giảm thao tác/chờ hoặc hỗ trợ quyết định nào;
- thời gian và công sức trước khi dùng: xây, tích hợp, dữ liệu, kiểm tra, đào tạo và phụ thuộc;
- công sức trong sử dụng: người xử lý, hỗ trợ, đối soát, duy trì và ngoại lệ;
- khả năng thích ứng: thêm loại/đơn vị, đổi danh mục hoặc đổi bên cung cấp;
- trải nghiệm: hiểu trạng thái, sửa dữ liệu, quay lại, gửi lại và tiếp cận phù hợp;
- vận hành: quan sát, xử lý lỗi, công suất, người nhận và cách bàn giao;
- rủi ro còn lại, bất định và khả năng phát hiện/khắc phục;
- chuyển đổi/kết thúc: hồ sơ tồn, lịch sử, phụ thuộc và chi phí đổi phương án.

Không cộng hai tiêu chí chỉ là hai tên cho cùng một lợi ích. Ví dụ giảm công sức và tăng năng suất có thể cùng đến từ bỏ một thao tác; cần tách cơ chế/tập công việc hoặc tránh đếm hai lần. “Đơn giản” phải chỉ rõ đơn giản cho ai và trong phần nào.

## 4. Dữ kiện phiếu để giữ mọi phương án cùng chuẩn

### 4.1. Quy tắc được giao

Dùng đúng dữ kiện giả lập:

1. Kiểm tra số tiền là số nguyên dương theo đơn vị đồng trước tiên.
2. Tiền hợp lệ nhưng thiếu chứng từ thì trả lại bổ sung trước khi chọn cấp.
3. Với phiếu hợp lệ và đủ chứng từ: trưởng bộ phận duyệt dưới `20000000` đồng, giám đốc duyệt từ `20000000` đồng.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Đúng 20 triệu thuộc giám đốc. Không làm tròn phần lẻ để đi tiếp. Chọn cấp khác chọn cá nhân, phê duyệt xong hoặc thanh toán.

FULL nghĩa đã xác minh đủ theo danh mục áp dụng, không chỉ có tệp; MISSING nghĩa thiếu. Với UNKNOWN/rỗng/lỗi nguồn, bài **đề xuất** giữ để xác minh và chưa chọn cấp. Cách cụ thể cần xác nhận khi dùng thật vì dữ kiện gốc chưa quy định đầy đủ nhánh đó.

### 4.2. Kết quả chung của các phương án

Mọi phương án cho cùng phạm vi cần giữ:

| Dữ kiện | Kết quả theo nguồn hoặc đề xuất gắn nhãn |
|---|---|
| 0/FULL hoặc -100/MISSING | sai tiền trước, chưa có cấp |
| 12500000.50/FULL | tiền không nguyên đồng, không làm tròn, chưa cấp |
| 12000000/MISSING hoặc 20000000/MISSING | bổ sung, cấp rỗng, chưa tạo việc duyệt |
| 19999999/FULL | trưởng bộ phận |
| 20000000/FULL hoặc 20000001/FULL | giám đốc |
| có tệp nhưng chưa xác minh đủ | chưa tự là FULL, cần nguồn/cơ chế xác minh |
| 12000000/UNKNOWN | theo đề xuất giữ để xác minh, chưa cấp; chuẩn cụ thể cần xác nhận |

Bảng là expected dùng chung, chưa là báo cáo đã kiểm thử. Một phương án tự động chỉ đạt ca đã có tệp mà bỏ ca thiếu không được xem ngang với phương án giữ đầy đủ hành trình. Một phương án thủ công cần trách nhiệm/công suất/ghi vết; không tự đúng chỉ vì có người ở giữa.

Không đưa “bỏ chứng từ để nhanh” hoặc “mọi phiếu lớn đi thẳng” vào tập ứng viên dùng thật theo dữ kiện bài. Đó là thay điều kiện nghiệp vụ, không chỉ đánh đổi thiết kế trong cùng yêu cầu. Bài không cung cấp quyền thay chính sách đó.
## 5. Diễn đạt phương án đủ cụ thể để so

### 5.1. Ba ứng viên thiết kế cho bài phiếu

Các ứng viên dưới đây là **giả lập**, không phải kết quả đánh giá nhà cung cấp hoặc ba giải pháp đã chứng minh được. Chúng phục vụ một loại phiếu tại A qua biểu mẫu; API/đơn vị khác chỉ được xét khi phạm vi quyết định thực sự có chúng.

| Phương án | Cách thực hiện đề xuất | Điều cần có để dùng đúng |
|---|---|---|
| A — người xác minh | sau tiền đạt, người được phân công kiểm tra danh mục và ghi đủ/thiếu/chưa rõ; phiếu đủ mới chọn cấp | danh mục/phiên bản, phân công/quyền, công suất, trạng thái và ghi vết; không chỉ nói “làm tay” |
| B — kết hợp có ranh giới | cơ chế tự động xác minh được một tập trường hợp đã định nghĩa; phần chưa được nó xác nhận chuyển người xác minh | chứng minh đầu ra tự động đủ nghĩa trong tập đó; quy tắc chuyển/bàn giao, người/công suất, không mặc định phần còn lại là FULL |
| C — tự động từ hasAttachment | đề xuất dùng true như đủ cho mọi phiếu | chưa có căn cứ có tệp đồng nghĩa đủ; như đang mô tả thì chưa đáp ứng điều kiện, không đưa vào tập dùng thật |

Tên A/B/C là phương án thiết kế cho luồng phiếu, không là ba hồ sơ nhà cung cấp của bài lựa chọn riêng ở mục 11. C không được cho một điểm chất lượng thấp rồi để nhanh/rẻ bù. Có thể sửa C thành một phương án khác nếu nguồn bổ sung kết quả xác minh đủ nghĩa và các điều kiện vận hành; khi đó cần mô tả/đánh giá lại, không chỉ đổi nhãn từ chưa rõ thành đạt.

A/B cũng chưa tự đủ điều kiện từ tên. Trong mô hình tính công sức ở mục 7, bài **giả định phục vụ phép so** rằng chúng đều đã có đường thiết kế đáp ứng cùng điều kiện bắt buộc. Đây không phải bằng chứng kiểm thử thực; trước dùng thật vẫn cần xác nhận nguồn, quy trình và kết quả thực thi phù hợp.

### 5.2. Thẻ phương án

Mỗi phương án **đề xuất** nên nói rõ:

```text
optionId@version, phạm vi:
người dùng và kết quả/hành trình được hỗ trợ:
bước/người/hệ thống thực hiện, dữ kiện và nguồn:
điều kiện đúng/sai/chưa rõ, lỗi và hành động không được có:
phần dùng lại, phần phải xây/đổi và phụ thuộc:
nguồn lực xây, vận hành, hỗ trợ và duy trì:
hồ sơ chuyển tiếp, lịch sử, khả năng đổi/kết thúc phương án:
bằng chứng, giả định, điều chưa rõ và việc học còn cần:
```

So “tự động hoàn toàn” với “một người bấm xác nhận” mà không biết ai xử lý lỗi/giữ danh mục/đối soát sẽ giấu phần công việc của cả hai. Đưa các phần đó vào cùng ranh giới phân tích. Không ép mọi phương án dùng chung cấu trúc kỹ thuật, nhưng cần cùng nghĩa kết quả và phạm vi phục vụ.

### 5.3. Giữ lựa chọn không đổi hoặc giảm phạm vi

Giữ cơ chế hiện tại có thể là một phương án nếu nó đáp ứng điều kiện và nhu cầu trong phạm vi; cần xem vấn đề còn lại và chi phí không thay đổi. Nếu hiện đang có vi phạm thực, “giữ nguyên” không cho quyền để mặc tác động; cần xử lý phần ảnh hưởng theo trách nhiệm.

Có thể giảm phạm vi loại phiếu/đơn vị/kênh để tạo lát hoàn chỉnh nhỏ hơn, không giảm độ đúng của phiếu được nhận. Phần ngoài lát cần luồng và người chịu trách nhiệm, tránh hồ sơ mất hoặc có đường bỏ điều kiện. Đổi phạm vi quyết định phải được ghi; không làm phương án trông rẻ bằng cách âm thầm phục vụ ít hơn mà vẫn gọi cùng kết quả.

## 6. So tác động tới toàn hành trình

### 6.1. Bảng so định tính có điều kiện

Bảng dưới là **những giả thuyết cần kiểm tra**, không là đặc tính cố hữu của thủ công/tự động:

| Góc nhìn | A — người xác minh | B — kết hợp | Câu hỏi/bằng chứng cần |
|---|---|---|---|
| Trước sử dụng | có thể ít tích hợp hơn nếu có công cụ/người phù hợp | cần xây ranh giới tự động, bàn giao và đối soát | phần đã có, công sức kiểm tra/đào tạo, phụ thuộc nguồn |
| Thao tác thường lệ | người xử lý mọi phiếu trong phạm vi | người xử lý phần chưa được cơ chế tự động xác nhận | tần suất/lưu lượng/cơ cấu, thời gian thao tác và ngoại lệ |
| Chờ | phụ thuộc hàng đợi, lịch và công suất xác minh | có thể giảm một số thao tác, nhưng phần ngoại lệ vẫn có hàng đợi | đo từng đoạn, phân phối theo nhóm, người nhận và lượng tồn |
| Thay danh mục | cập nhật hướng dẫn và năng lực người thực hiện | cập nhật quy tắc/nguồn, ca và hướng dẫn cả hai đường | ai sở hữu, hiệu lực, thời gian kiểm tra và hồ sơ cũ |
| Truy vết | cần người ghi đủ, kiểm soát không ghi đè | cần nối kết quả tự động/thủ công và bản áp dụng | log/dữ kiện/lần nộp/tác vụ đủ đối soát, nguồn đáng tin |
| Lỗi/không chắc | con người cần đường hỏi/ngoại lệ | cần trạng thái lỗi nguồn, chưa rõ, chuyển người và tránh vòng lặp | ca, công suất ngoại lệ, quyền quyết định và phục hồi |
| Mở rộng | có thể tăng người hoặc đổi quy trình | có thể tăng tự động nhưng phát sinh nguồn/danh mục mới | khác biệt đơn vị/kênh, tải, kỹ năng và trách nhiệm |

Không lấy một đặc tính mong muốn làm kết quả đã đo. “B tự động được một nửa” phải có tập trường hợp, nguồn/định nghĩa đủ và bằng chứng tương ứng; không được chọn một nửa dễ rồi suy toàn bộ. “A linh hoạt” cần xem có kiểm soát được thay đổi/hướng dẫn/phiên bản hay phụ thuộc một cá nhân nhớ việc.

### 6.2. Tác động tới các bên có thể lệch nhau

Một phương án giúp người nộp gửi ít thao tác hơn nhưng yêu cầu vận hành ghép tài liệu và xử lý chênh lệch có thể chuyển công việc sang người khác. Ghi:

- ai được giảm công việc, ai nhận thêm;
- công việc đó xảy ra bao nhiêu, với dữ kiện/điều kiện nào;
- người nhận có quyền, thông tin và công suất không;
- tác động tới nhóm ít kinh nghiệm, kênh hoặc trường hợp ngoại lệ;
- cơ chế hỗ trợ/bàn giao và cách quan sát kết quả.

Nếu chỉ phỏng vấn bên đề nghị, có thể thiếu tác động ở bên tiếp nhận/nguồn dữ liệu. Mời các góc nhìn theo câu hỏi, không bắt mọi người tham gia mọi chi tiết. Giữ bất đồng về mục tiêu hoặc đánh đổi thay vì làm như cả tổ chức có một ưu tiên mặc định.

### 6.3. Cục bộ nhanh hơn chưa chắc cả quy trình nhanh hơn

Rút ngắn bước xác minh không tự làm người duyệt bắt đầu sớm nếu hàng đợi cấp duyệt thiếu người. Ngược lại, bước kiểm tra sớm đúng nghĩa có thể giảm việc trả vòng sau, nhưng phải có bằng chứng về cơ chế đó.

Mô tả riêng thời gian thao tác, thời gian chờ, độ trễ nguồn, khoảng ngoài giờ làm và thời gian đầu cuối theo mục đích. Không suy thời gian chờ từ ngày-người công sức, hoặc cộng trung bình các đoạn trên các tập không tương đương rồi gọi là thời gian mỗi phiếu.

Nếu muốn một thay đổi giao diện giúp bổ sung đúng hơn, prototype/thử nhiệm vụ có thể tạo bằng chứng về cách hiểu. Nó chưa chứng minh nguồn xác minh hoặc tác vụ thực thi. Nếu muốn biết công suất/tác động thật, cần thử vận hành/tích hợp và dữ liệu phù hợp phạm vi.

## 7. Mô hình công sức giả lập để nhìn theo quy mô

### 7.1. Chốt giả định và đơn vị

Mô hình sau **hoàn toàn giả lập**, chỉ tính một phần công sức nhân sự, không là báo giá, dự toán thật hoặc tổng chi phí sở hữu. Giả định cùng một loại phiếu, lưu lượng và cơ cấu ổn định, hai phương án vẫn giữ đầy đủ điều kiện bắt buộc. Tất cả số dưới đây phải được thay bằng dữ kiện nếu dùng cho quyết định thật.

| Đầu vào | A — người xác minh | B — kết hợp |
|---|---|---|
| Công sức chuẩn bị ban đầu | 20 giờ-người | 80 giờ-người |
| Công sức thường lệ | 6 phút người xác minh mỗi phiếu | cơ chế tự động xác minh đủ nghĩa cho 50% số phiếu trong tập được định nghĩa; 50% còn lại cần 6 phút người/phiếu |
| Công sức bổ sung cố định mỗi tháng | giả định đã nằm trong mức tính A cho phạm vi mô hình | 6 giờ-người theo dõi/đối soát thêm |
| Chi phí dịch vụ/hạ tầng bằng tiền | chưa cung cấp | chưa cung cấp |
| Ngoại lệ/chuyển đổi/duy trì khác | chưa lượng hóa ngoài phần đã nêu | chưa lượng hóa ngoài phần đã nêu |

Phần B tự động không có nghĩa dùng hasAttachment thay FULL. Nó là **giả định mô hình** rằng có cơ chế xác minh thật đủ nghĩa trên tập đó; cần bằng chứng riêng trước áp dụng. Tỷ lệ 50% chưa là dữ kiện thật. Nếu không chứng minh được điều kiện này, mô hình lợi ích của B không được dùng như đã đạt.

Các tác vụ/người duyệt khác được giả định tương đương và không đưa vào phép so. Nếu thiết kế làm chúng đổi, phải bổ sung trước khi kết luận tổng thể. Giờ-người đo công sức, không tự bằng số giờ lịch hoặc thời gian người dùng chờ.

### 7.2. Công thức và hai kịch bản

Gọi `N` là số phiếu mỗi tháng và `H` là số tháng, giả định N ổn định:

```text
6 phút = 0.1 giờ
Công sức A = 20 + 0.1 × N × H
Công sức B = 80 + (0.05 × N + 6) × H
```

Với `H=6` tháng **giả lập**:

| N mỗi tháng | A, giờ-người | B, giờ-người | Chênh lệch theo đúng mô hình |
|---:|---:|---:|---|
| 200 | 20 + 0.1×200×6 = 140 | 80 + (0.05×200+6)×6 = 176 | A ít hơn 36 |
| 320 | 212 | 212 | bằng nhau về phần công sức đang tính |
| 800 | 500 | 356 | B ít hơn 144 |

Điểm bằng nhau với H=6 là N=320 vì `20+0.6N = 116+0.3N`. Đây là điểm cân bằng của mô hình giờ-người, không là ngưỡng ngành, ngưỡng duyệt hoặc bằng chứng phương án đạt chất lượng. Với thời gian so khác, nó thay đổi; khi các giả định đổi, cần tính lại.

Kết luận phù hợp: “Trong phạm vi và các số giả định này, A cần ít công sức hơn ở kịch bản thấp, B ít hơn ở kịch bản cao.” Chưa được kết luận B rẻ hơn bằng tiền, hoàn thành sớm hơn, ít sai hơn hay giảm chờ bao nhiêu. Chưa có giá dịch vụ/hạ tầng, mức nhân sự, ngoại lệ, chi phí chuyển đổi hoặc dữ liệu chờ để nói các điều đó.

### 7.3. Kiểm tra độ nhạy của giả định

Một thay đổi **giả lập độc lập**: B chỉ tự xác minh được 20% số phiếu, 80% cần 6 phút. Công sức B khi H=6 trở thành:

```text
B = 80 + (0.08 × N + 6) × 6 = 116 + 0.48N
A = 20 + 0.6N
B − A = 96 − 0.12N
```

Khi N=800, A và B đều 500 giờ-người; lợi thế 144 giờ của B ở giả định 50% không còn. Điểm bằng nhau của mô hình này là N=800, chưa xét chi phí khác. Không cộng kịch bản 20% với kịch bản 50%; chúng là các trạng thái thay thế của cùng đầu vào.

Điều này cho biết một phép học có giá trị: tập nào thực sự được xác minh tự động đủ nghĩa, chiếm tỷ lệ nào và cần bao nhiêu công việc ngoại lệ/đối soát. Nếu chưa biết mà thứ tự thay đổi theo nó, cần thu bằng chứng trước quyết định lớn hoặc đưa khuyến nghị có điều kiện rõ. Không sửa đầu vào để giữ phương án yêu thích thắng.

### 7.4. Từ công sức sang khả năng vận hành

Ngay cả khi tổng giờ-người thấp, vẫn cần biết công việc đến lúc nào, ai có thể làm và hàng đợi/ngoại lệ tập trung ra sao. Một người có giờ trống ở thời điểm khác không tự giải quyết được đỉnh công việc hoặc quyền thiếu. Công suất và chất lượng không được suy chỉ từ tổng công sức sáu tháng.

Nếu cần quy đổi tiền, bổ sung mức chi phí theo nguồn/nhân sự/thời kỳ phù hợp và tách phí cố định/biến đổi, chi phí thay thế cơ hội, chuyển đổi, đào tạo, duy trì cùng điều không lượng hóa. Không lấy giờ-người trong ví dụ nhân một mức tùy ý rồi gọi là ngân sách được phê duyệt. Mô hình chỉ giúp thấy quan hệ, không thay dữ kiện và quyền quyết định.
## 8. Dùng ma trận và trọng số với giới hạn rõ

### 8.1. Một bảng so phải cho thấy căn cứ, không chỉ điểm

Mẫu **đề xuất**:

```text
tiêu chí và câu hỏi nghiệp vụ
điều kiện bắt buộc hay tiêu chí tăng lợi ích
đơn vị/thang/cách diễn giải và chiều tốt hơn
phương án@version, giá trị/nhận định
nguồn/bằng chứng, thời kỳ và phạm vi
giả định/mức chưa chắc, phần thiếu
ảnh hưởng tới lựa chọn và cách học thêm
```

Một ô “tốc độ: tốt” chưa cho biết tốc độ bước nào, đo trong điều kiện nào hoặc chỉ là dự đoán. Một ô “rủi ro: thấp” cần tình huống, hệ quả, biện pháp và căn cứ; không tự là xác suất số. “Chưa rõ” không nên mặc định thành 0 rồi kết luận phương án không có lợi ích, cũng không thành điểm trung bình để che dữ liệu thiếu.

Không nhất thiết phải chấm điểm khi các đánh đổi/kịch bản đã đủ để ra quyết định có căn cứ. Nếu dùng điểm, tiêu chí phải phục vụ quyết định và thang phải được hiểu nhất quán. Giữ dữ kiện gốc bên cạnh điểm quy đổi để người đọc có thể phản biện.

### 8.2. Ví dụ về ảnh hưởng của ưu tiên

Bảng sau **chỉ minh họa số học**, không là bảng đánh giá A/B thật. Giả lập nhóm đã quy đổi hai ưu tiên thành thang lợi ích 1–5, số lớn là phù hợp hơn theo quy ước nhóm. Điểm không là số ngày, mức giảm chờ, xác suất đúng hoặc tỷ lệ đạt. Cần quy tắc quy đổi/bằng chứng thực trước dùng cho một lựa chọn thật; ở đây các điểm là đầu vào được cho để luyện kiểm tra trọng số.

| Tiêu chí lợi ích quy ước | A | B |
|---|---:|---:|
| T1: phù hợp ưu tiên giảm công việc chuẩn bị ban đầu | 4 | 2 |
| T2: phù hợp ưu tiên giảm công sức thường lệ ở kịch bản lưu lượng cao | 2 | 4 |

Hai cấu hình trọng số **đề xuất giả lập độc lập**:

| Cấu hình ưu tiên | Điểm tổng A | Điểm tổng B | Kết quả trong mô hình |
|---|---:|---:|---|
| T1=70%, T2=30% | 4×0.7 + 2×0.3 = 3.4 | 2×0.7 + 4×0.3 = 2.6 | A cao hơn |
| T1=30%, T2=70% | 4×0.3 + 2×0.7 = 2.6 | 2×0.3 + 4×0.7 = 3.4 | B cao hơn |

Đảo trọng số đảo kết quả. Vì vậy, bảng điểm không tự xác định mục tiêu của tổ chức. Người có trách nhiệm cần thống nhất ưu tiên có căn cứ, xem các tiêu chí còn thiếu và độ nhạy của giả định. Không đổi trọng số sau khi thấy kết quả chỉ để một phương án thắng; nếu mục tiêu thay thật, ghi nguồn/lý do và tính lại minh bạch.

Phép cộng giả định thang lợi ích phù hợp cho mô hình tổng có trọng số. Nếu nhóm chỉ có thứ hạng “A tốt hơn B” mà chưa có cách quy đổi mức lợi ích, không tự suy khoảng cách số và độ chính xác của tổng. Nếu các tiêu chí trùng hoặc phụ thuộc mạnh, xem lại mô hình trước khi tin thứ tự.

### 8.3. Lựa chọn không trội hơn trên mọi mặt

A giảm công việc ban đầu trong ví dụ, B giảm công sức thường lệ khi đủ lưu lượng và giả định tự xác minh đúng. Nếu cả hai giữ điều kiện bắt buộc và mỗi bên hơn ở một mục tiêu, cần đánh đổi rõ. Không có một phép tính tự trả lời thay người quyết định ưu tiên nào quan trọng hơn trong bối cảnh.

Nếu một phương án có bằng chứng ít nhất ngang ở mọi tiêu chí liên quan và tốt hơn ở một số, có thể giảm đầu tư phân tích phương án kém hơn; vẫn kiểm tra tiêu chí/giới hạn bị bỏ sót. Khi còn bất định về đầu vào có thể đảo kết quả, chưa gọi là trội chắc chắn.

Không đưa C chưa chứng minh FULL vào bảng tổng như một lựa chọn dùng thật. Phân tích điều kiện trước, rồi mới so lợi ích của các ứng viên đủ trong phạm vi hoặc ghi rõ đây chỉ là lựa chọn cần học thêm. Giá rẻ/tốc độ không bù chứng từ thiếu trước cấp.

## 9. Rủi ro, khả năng chuyển đổi và giá trị của việc học

### 9.1. Rủi ro cần gắn kịch bản và trách nhiệm

Các rủi ro **đề xuất để kiểm tra**, không phải kết quả xảy ra thật:

| Kịch bản | Hệ quả nghiệp vụ có thể có | Câu hỏi/biện pháp cần xem |
|---|---|---|
| Người xác minh nghỉ/vượt công suất | hồ sơ chờ, người nộp gửi lại nhiều nơi | phân công/thay thế trong quyền, công suất, trạng thái và đối soát |
| Dịch vụ chỉ biết có tệp hoặc trả dữ kiện cũ | phiếu thiếu bị coi đủ và đi cấp | nguồn/phiên bản/nghĩa dữ kiện, ca phân biệt, nhánh chưa rõ |
| Ngoại lệ chuyển người nhưng không có người nhận | tác vụ treo dù phần tự động nhanh | đầu mối, quyền, công suất và điều kiện bàn giao |
| Gửi lại tạo tác vụ mới ngoài ý định | công việc trùng, lịch sử và số đo sai | hợp đồng định danh/kết quả, kiểm tra tác động và log |
| Thay danh mục nhưng chỉ một nhánh được cập nhật | người/tự động dùng hai chuẩn khác nhau | nguồn chính, hiệu lực, ca và hồ sơ chuyển tiếp |
| Chỉ giữ cấp hiện tại/mốc cuối | giấu sai lần đầu hoặc ca còn mở | lịch sử, định nghĩa, nguồn mốc và báo thiếu dữ liệu |

Biện pháp phải có nội dung, người nhận và cách kiểm chứng, không chỉ nhãn “sẽ kiểm soát”. Nếu một điều kiện bắt buộc chưa có đường đáp ứng, đó chưa là rủi ro được tự chấp nhận bằng một điểm thấp. Người có quyền xem các rủi ro còn lại trong giới hạn được phép; bài không cấp quyền bỏ quy tắc phiếu.

### 9.2. Đảo ngược code khác khôi phục công việc

Một phương án có thể dễ đổi cấu hình nhưng khó chuyển hồ sơ đang mở hoặc thu hồi tác vụ đã tạo. Đề xuất xem:

- dữ liệu, định danh, trạng thái và lịch sử có chuyển/tra cứu được không;
- ai tiếp nhận hồ sơ cũ, đang xác minh, trả bổ sung, chờ cấp và đã kết thúc;
- có phụ thuộc hợp đồng/nguồn/kỹ năng khiến đổi phương án tốn thêm gì;
- chạy lại là tính so sánh hay tạo tác động thật;
- khi lỗi, ai quyết định khoanh phần ảnh hưởng/khắc phục và có nguồn đối soát nào;
- kết thúc cơ chế cũ cần điều kiện nào, công việc tồn ai nhận.

Quay lại mã/cấu hình không tự thu hồi tác vụ, thông báo, dữ liệu hoặc tiền đã ghi. Không xóa lịch sử hay đặt lại cấp lần đầu/mốc chờ để báo cáo phù hợp phương án mới. Nếu dữ liệu thiếu có thể khôi phục từ nguồn đáng tin, ghi nguồn/cách làm; nếu không, giữ chưa rõ.

Khả năng chuyển đổi có thể là lý do chọn một lát nhỏ để học trước, nhưng không có nghĩa phải xây mọi hướng dự phòng ngay. Nêu việc tối thiểu cần để không mất nghĩa vụ của phạm vi và điều kiện phải xem lại.

### 9.3. Chọn phép học có thể thay quyết định

Câu hỏi nên ưu tiên khi câu trả lời ảnh hưởng lớn tới lựa chọn hoặc điều kiện dùng. Ví dụ:

- tập mà dịch vụ xác minh đủ nghĩa thực sự là tập nào, tỷ lệ/công sức ngoại lệ bao nhiêu;
- người xác minh có đủ công suất trong giờ cần xử lý hay chỉ trên tổng giờ tháng;
- người nộp hiểu cần bổ sung/chưa vào cấp và gửi lại đúng hồ sơ không;
- nguồn/mốc/log có đủ nghĩa để đo chờ/sai cấp và đối soát tác vụ không.

Cách học có thể là đọc hợp đồng cùng bên nguồn, thử một tập dữ liệu có chuẩn độc lập, quan sát thao tác, prototype, POC hoặc pilot đúng phạm vi. Chọn theo câu hỏi: prototype dễ dùng chưa chứng minh cơ chế xác minh; POC tích hợp đạt chưa chứng minh mọi nhóm tự vận hành được.

Giá trị của học thêm phải xem cả công sức/thời gian và tác động trì hoãn. Không nghiên cứu vô hạn mọi điều có thể xảy ra. Nêu câu hỏi, bằng chứng cần, phạm vi, người nhận và quyết định sau kết quả. Nếu học không thể đổi hành động hiện tại hoặc không trả đúng câu hỏi, xem lại có cần làm ngay không.

## 10. Khuyến nghị và vận hành quyết định thiết kế

### 10.1. Khuyến nghị có điều kiện rõ

Với mô hình giờ-người ở mục 7, chưa có đủ dữ kiện thật để khuyến nghị một phương án duy nhất cho tổ chức. Một **khuyến nghị học tập giả lập** phù hợp có thể là:

> “Nếu phạm vi đầu có lưu lượng thấp và chưa có bằng chứng về tập tự xác minh, xem A cho lát nhỏ với người/công suất/quyền/ghi vết được xác nhận, đồng thời học phần bất định có thể đổi lựa chọn B. Nếu dự báo lưu lượng cao được xác minh, B chứng minh kết quả đủ nghĩa trên tỷ lệ phù hợp và chi phí toàn vòng đời/năng lực được xác nhận, xem B theo phạm vi/bằng chứng đó. Chưa chọn C như đang mô tả vì có tệp chưa chứng minh đủ.”

Đây không là lệnh triển khai hoặc quyết định có quyền. Nó nêu điều kiện thay vì giả tạo dữ kiện. Nếu A cũng chưa có công suất hoặc ghi vết đáp ứng, không được coi A là phương án mặc nhiên hợp lệ. Có thể cần thử/thay phạm vi/lựa chọn khác trước dùng.

### 10.2. Hồ sơ quyết định vừa đủ

Mẫu **đề xuất**:

```text
decisionId, câu hỏi và phạm vi/bản:
nguồn nhu cầu/quy tắc và điều kiện bắt buộc:
phương án đã xem, trạng thái điều kiện và lý do loại/chưa rõ:
tiêu chí/thang/trọng số, dữ kiện gốc và nguồn:
mô hình/công thức, giả định, chi phí chưa tính và độ nhạy:
tác động tới người dùng, vận hành, dữ liệu, tích hợp và hồ sơ tồn:
bằng chứng còn cần, rủi ro còn lại và trách nhiệm:
khuyến nghị/lựa chọn, lý do, người quyết định và căn cứ quyền:
điều kiện, phạm vi/hiệu lực và bước được phép tiếp:
cách chuyển tiếp, đối soát, đo và sự kiện xem lại:
```

Một lựa chọn có thể chỉ cho phép thử một phần, chưa mở hồ sơ thật. “Chọn có điều kiện” phải nói điều kiện trước bước nào và ai/cơ chế nào xác nhận. Khi công việc thường lệ đã nằm trong quyền được giao và điều kiện đủ, tiếp tục trong quyền đó, không tự thêm cổng xin phép cho từng cập nhật.

Giám đốc duyệt phiếu từ 20 triệu trong tình huống không tự có nghĩa là người chọn mọi thiết kế hoặc đổi chính sách. BA cung cấp phân tích và khuyến nghị; người thiết kế/kiểm thử/vận hành cung cấp căn cứ của phần chuyên môn; quyền quyết định cần nguồn riêng.

### 10.3. Nối lựa chọn với yêu cầu, mô hình và ca

Dù chọn A hay B, giữ R-MONEY/R-DOC/R-LEVEL và mục tiêu đo. Cập nhật phần cơ chế: người/hệ thống xác minh, nguồn FULL, lỗi/chưa rõ, hợp đồng, định danh/lịch sử, mốc/tập báo cáo và hướng dẫn hỗ trợ. Ghi các phần giữ nguyên có căn cứ và các phần cần kiểm chứng bổ sung.

BPMN có thể biểu đạt luồng/trách nhiệm, bảng quyết định/DMN biểu đạt điều kiện, mô hình dữ liệu/hợp đồng biểu đạt nghĩa trường và ranh giới. Đúng ký pháp chưa chứng minh đúng nguồn/thực thi; các ca cần truy tới nghĩa vụ và quan sát đủ. Không chỉ sửa một slide chọn phương án rồi để bộ yêu cầu/ca dùng thiết kế cũ.

Với hồ sơ đang mở, chốt mốc chọn phiên bản, cách xử lý gửi lại, người nhận và lịch sử. Không mặc định mọi hồ sơ tự sang bản mới nhất tại lúc xử lý. Ngưỡng 20 triệu của bài không đổi; nếu chính sách thật thay, cần nguồn/quyền/hiệu lực và phân tích riêng.

### 10.4. Đo sau lựa chọn để xem giả định còn đúng không

Phép đo **đề xuất** cho hàng đợi cấp duyệt:

```text
Chờ đã kết thúc = bắt đầu xử lý tại cấp duyệt − vào hàng đợi cấp duyệt
Tuổi mở tại báo cáo = mốc báo cáo − vào hàng đợi cấp duyệt
```

Mốc vào hàng đợi cấp duyệt ở sau tiền/chứng từ đạt. Bắt đầu xử lý khác phê duyệt xong. Chờ tiếp nhận/xác minh/bổ sung cần mốc/chỉ số riêng nếu muốn xem tác động của A/B; không gọi mọi đoạn chờ là cùng đại lượng.

Ví dụ **giả lập độc lập**, cùng ngày/múi giờ: W1 vào 08:00/bắt đầu 08:30 có chờ đã kết thúc 30 phút. W2 vào 08:10/còn chờ đã xác nhận tại 11:00 có tuổi mở 170 phút, chưa có chờ đã kết thúc. Nếu thiếu cả mốc và trạng thái, ghi chưa rõ, không tự coi mở hoặc 0.

Tỷ lệ sai cấp lần đầu **đề xuất** là số phiếu tiền hợp lệ/đủ chứng từ chọn sai cấp ngay lần đầu chia cho số phiếu tiền hợp lệ/đủ chứng từ đã định tuyến lần đầu. Sửa sau không xóa lần đầu; đổi dữ kiện hợp lệ cần lịch sử để phân biệt. Vi phạm tiếp nhận của phiếu sai tiền/thiếu chứng từ vẫn chọn cấp báo riêng nếu có.

Tập độc lập **hoàn toàn giả lập** có 60 phiếu đủ điều kiện: 58 có log cấp lần đầu, 57 đúng/1 sai, 2 thiếu log chưa biết cấp thực. Báo sai cấp quan sát được `1/58×100%≈1.72%`, bao phủ log `58/60×100%≈96.67%`, chưa biết tỷ lệ toàn 60. Không dùng 1/60 như hai phiếu thiếu đúng; mẫu số 0 là chưa có dữ liệu phù hợp, không tự 0%. 96.67% là kết quả phép tính, không là ngưỡng chấp nhận.

Một sai cấp/hai log thiếu cần đối soát và xử lý phần ảnh hưởng, chưa được điểm tổng hoặc nhiều ca khác đúng bù. Cần ghi cả tỷ lệ tự xác minh thực, công sức ngoại lệ/hỗ trợ, lưu lượng/cơ cấu và chi phí còn thiếu để xem giả định A/B. Muốn kết luận cải thiện do lựa chọn cần đường cơ sở/đối chứng phù hợp, định nghĩa nhất quán và xem nhân sự, lưu lượng, loại phiếu, hỗ trợ cùng yếu tố khác. Không suy từ một tỷ lệ nhỏ hoặc mô hình giờ-người ra mọi giá trị đã đạt.
## 11. Các đánh đổi trong tình huống độc lập

Những ca sau độc lập với A/B/C của luồng phiếu và với nhau. Các lời đề nghị/phương án/bằng chứng cần thêm là **giả lập hoặc đề xuất**. Không thực hiện giao dịch hoặc chọn sản phẩm/nhà cung cấp thật.

### 11.1. Hoàn tiền: giảm công việc xây không được bỏ ngăn ghi trùng

Đơn hàng `900000` đồng có hai lần hoàn `300000` và `200000`, yêu cầu thứ hai gửi trùng. Mong đợi tổng hoàn `500000`, còn `400000`; gửi lại không tạo lần hoàn thứ ba.

Có thể so cách tương tác, tra cứu kết quả, lưu lịch sử hoặc cách vận hành trong phạm vi. Nhưng phương án “mỗi lần nhận ghi một khoản mới cho đơn giản” không đáp ứng ý định đã cho. Không đưa nó vào tập dùng thật rồi cho điểm thấp ở chống trùng để giá/tốc độ bù.

Cần làm rõ định danh ý định, nội dung, kết quả đã ghi, trạng thái chưa rõ và nguồn đối soát. Cùng số tiền chưa đủ chứng minh trùng; cùng mã khác nội dung cần hành vi được xác nhận. Vô hiệu nút có thể giảm thao tác bấm lặp, chưa chứng minh xử lý gửi lại của mạng/thiết bị hoặc tác động backend không lặp.

Một đánh đổi hợp lệ để xem là làm phần tra cứu/cảnh báo nâng cao ở đợt sau khi đối soát/hỗ trợ tối thiểu đã đủ. Trước mở kênh có gửi lại vẫn cần bằng chứng chỉ một lần ghi tiền cho ý định lặp, với tổng/số dư đúng ở nguồn phù hợp. Màn hình số dư 400000 hoặc phản hồi giống nhau chưa tự chứng minh tiền không ghi lần hai. Ví dụ không thực hiện hoàn tiền thật.

### 11.2. Fit-Gap: hai CRM và chi phí giải quyết khoảng trống

Bài Fit-Gap so sánh **hai phương án CRM**, đặt tên giả lập CRM-A/CRM-B. Từ cùng nhu cầu/tiêu chí, xem đáp ứng sẵn, cấu hình, mở rộng, tích hợp và phần chưa chứng minh. Một phương án có thể ít tùy chỉnh nhưng cần đổi cách làm; phương án kia phù hợp một luồng hiện tại nhưng tăng duy trì. Đó là giả thuyết phải có dữ kiện, không là đặc tính thật của CRM-A/B.

Đánh đổi cần biết ai chịu thay đổi quy trình, nhu cầu bắt buộc có giữ không, chi phí/nguồn lực toàn vòng đời, phụ thuộc và rủi ro chuyển dữ liệu. Không chỉ đếm số tính năng fit hoặc sửa nhu cầu để bên ưa thích đạt. Chưa có dữ liệu đáp ứng/chi phí thì chưa chọn bên thắng.

Có thể thử một hành trình/tích hợp có ảnh hưởng lớn tới lựa chọn trước khi đầu tư sâu; ghi phiên bản/cấu hình, expected và giới hạn. Một demo/prototype hoặc một hành trình đạt chưa chứng minh toàn bộ CRM. Hai CRM này không phải ba hồ sơ nhà cung cấp ở ca sau.

### 11.3. Nhà cung cấp: ba hồ sơ riêng, điều kiện trước điểm

Có **ba hồ sơ độc lập với Fit-Gap** và độc lập với A/B/C thiết kế phiếu. Bên chưa chứng minh đủ điều kiện phải bị loại trước chấm điểm. Giả lập NCC-1/NCC-3 đã chứng minh đủ, NCC-2 chưa chứng minh một điều kiện.

Theo dữ kiện bài, chỉ NCC-1/NCC-3 vào tập chấm của lần xét này. Không dùng điểm/giá/thời gian để bù điều kiện NCC-2 chưa chứng minh; cũng không cho 0 một tiêu chí bắt buộc rồi cộng tổng cho cả ba. Chưa có điểm/trọng số nên chưa xếp hai bên đủ đó.

Có thể so các tiêu chí tăng lợi ích, chi phí và rủi ro của tập đủ theo nguồn/chuẩn được xác nhận. Nếu cho phép bổ sung/xét lại, giữ điều kiện, bằng chứng, hiệu lực, kết luận và lần xét mới, không ghi đè lịch sử. Chưa chứng minh một lần không có nghĩa mãi mãi không thể đáp ứng; kết luận phải đúng phạm vi và thời điểm.

### 11.4. API giao hàng: phản hồi nhanh và trạng thái đúng

Sự kiện có thể sai thứ tự, trùng hoặc thất lạc; đối soát theo mã vận đơn và mã sự kiện. Giả lập nguồn xác nhận thứ tự nghiệp vụ `E1 → E2 → E3` cho `WB001`; đích nhận `E1, E3, E3, E2`.

Có bốn lần nhận, ba khóa duy nhất `(mã vận đơn, mã sự kiện)`; E3 trùng, E2 muộn. Cần nguồn ngữ nghĩa/thứ tự, không suy từ tên mã hoặc mạng nhận. Cùng khóa khác nội dung cần xử lý xung đột theo hợp đồng. Không cập nhật lùi chỉ vì E2 cũ nhận sau E3.

Đánh đổi có thể nằm ở cách thể hiện kết quả tạm/thông tin còn chờ, công sức đối soát và thời điểm phản hồi theo hợp đồng. Chưa thấy E2 ngay sau E3 chưa đủ gọi mất; cần tập kỳ vọng và thời hạn đã thỏa thuận. Sau chuỗi E2 đã đến; mã rỗng trong bản nhận khác một sự kiện không đến.

Giữ lịch sử bốn lần nhận để điều tra có thể đi cùng một tác động cho cùng sự kiện theo thiết kế được xác nhận. “Xóa mọi bản nhận trùng để tiết kiệm” cần xem nghĩa vụ lịch sử/đối soát và chi phí thực, không mặc định xóa là ngăn tác động. Nếu chọn xử lý bất đồng bộ, phải rõ trạng thái, trách nhiệm, đối soát và bằng chứng, chưa tự bỏ điều kiện đúng để lấy phản hồi nhanh. Một vận đơn trên giấy chưa chứng minh mọi nguồn/actual đã đúng.

## 12. Bài tập thực hành

Làm các đề trước khi đọc phần tự đối chiếu tại mục 13. Các phương án và con số trong đề tiếp tục là giả lập. Không có hành động triển khai, giao dịch hoặc lựa chọn thật được yêu cầu.

### Bài 1 — Điều kiện hay tiêu chí đánh đổi?

Nhóm đặt các mục sau vào một tổng điểm: nguyên dương, chứng từ trước cấp, đúng ngưỡng, công sức xây, công sức thường lệ, nhãn thông báo, dashboard nâng cao và khả năng tra lịch sử. Một phương án dùng hasAttachment như FULL có tổng điểm cao vì rẻ/nhanh.

Hãy:

1. Tách điều kiện bắt buộc theo dữ kiện phiếu với các tiêu chí/chi tiết cần xác nhận.
2. Nêu vì sao điểm cao chưa cho phương án đó vào tập dùng thật.
3. Viết một câu hỏi làm rõ giá trị cho dashboard và một câu hỏi về nghĩa dữ kiện.
4. Nêu một cách giảm phạm vi vẫn giữ hành trình đúng, cùng trách nhiệm phần ngoài phạm vi.
5. Phân biệt sửa thiết kế trong cùng quy tắc với đề nghị đổi chính sách.

Đừng gọi mọi mục đều tùy chọn hoặc mọi mong muốn đều bắt buộc; cần nguồn và phạm vi.

### Bài 2 — Thẻ phương án và bảng so nghiệp vụ

Dùng A — người xác minh, B — kết hợp và C — từ hasAttachment. Viết thẻ phương án ngắn cho A/B gồm người dùng, kết quả, dữ kiện, trách nhiệm, ngoại lệ, phụ thuộc và chuyển tiếp. Ghi C đang thiếu/không đáp ứng điều gì như mô tả hiện tại và cách nó có thể trở thành một phương án khác cần đánh giá lại.

Lập bảng so ít nhất bốn góc gồm trước sử dụng, thường lệ/ngoại lệ, chờ/công suất, thay danh mục và khả năng chuyển đổi. Với từng nhận định, ghi giả thuyết/bằng chứng cần; không tự khẳng định thủ công luôn linh hoạt hoặc tự động luôn nhanh/ít lỗi.

### Bài 3 — Tính công sức và độ nhạy

Dùng riêng mô hình giả lập mục 7: A chuẩn bị 20 giờ-người, 6 phút/phiếu; B chuẩn bị 80 giờ-người, tự xác minh đủ nghĩa 50% số phiếu, phần còn lại 6 phút/phiếu và thêm 6 giờ-người/tháng. Cùng tập phiếu/cơ cấu ổn định, các phần khác chưa được lượng hóa.

Hãy:

1. Viết công thức theo N phiếu/tháng và H tháng.
2. Tính khi H=6 với N=200 và N=800; tìm điểm bằng nhau theo N.
3. Tính kịch bản độc lập B chỉ tự xác minh được 20%, H=6/N=800; so với A.
4. Nêu ít nhất bốn giả định/dữ liệu còn thiếu và kết luận chưa được phép như giá tiền/ngày hoàn thành/chờ/độ đúng.
5. Chọn một phép học có thể đổi quyết định và giải thích vì sao nên xem nó trước tính năng ít liên quan.

Không cộng hai kịch bản 50%/20%; không coi tỷ lệ tự động là dữ kiện đã được chứng minh.

### Bài 4 — Điểm và trọng số không tự chọn mục tiêu

Dùng bảng số học giả lập: A có T1=4/T2=2, B có T1=2/T2=4 trên thang lợi ích quy ước. T1 là phù hợp ưu tiên giảm công việc chuẩn bị, T2 là phù hợp ưu tiên giảm công sức thường lệ ở kịch bản cao. Đây không là điểm đánh giá thật.

Tính tổng theo trọng số 70%/30% và 30%/70%. Giải thích vì sao thứ tự đổi, người nào/góc nhìn nào cần xác nhận ưu tiên theo quyền, dữ kiện/quy đổi nào cần trước dùng thật. Nêu cách xử lý nếu hai tiêu chí trùng lợi ích, thang chỉ là thứ hạng hoặc đầu vào còn thiếu. Có đưa C chưa chứng minh điều kiện vào tổng để giá bù được không?

### Bài 5 — Khuyến nghị và dữ liệu sau lựa chọn

Viết khuyến nghị có điều kiện cho A/B khi lưu lượng/tỷ lệ tự xác minh còn bất định; chưa có ngân sách/hạn/tên người quyết định thật. Nêu phạm vi, điều kiện trước dùng, rủi ro/người nhận, bằng chứng còn cần và sự kiện xem lại. Thêm cách chuyển hồ sơ mới/đang bổ sung/đang chờ khi đổi phương án.

Ví dụ chờ độc lập cùng ngày/múi giờ: W1 vào 08:00/bắt đầu 08:30, W2 vào 08:10/còn chờ đã xác nhận tại 11:00, W3 thiếu cả mốc và trạng thái. Tập khác có 60 phiếu đủ điều kiện, 58 có log cấp lần đầu, 57 đúng/1 sai, 2 thiếu log.

Tính các đại lượng phù hợp và nêu phần chưa rõ. Giải thích vì sao dữ liệu này chưa chứng minh A/B giảm chờ, đáp ứng mọi điều kiện hoặc cho phép mở mọi kênh. Không dùng tỷ lệ nhỏ bù vi phạm bắt buộc hoặc coi quay lại mã là tự sửa tác động đã tạo.

### Bài 6 — Đánh đổi hợp lệ trong bốn ca độc lập

Với mỗi ca mục 11, nêu quyết định cần, điều kiện không được bù, hai hướng có thể xem xét trong điều kiện đó và bằng chứng cần. Nêu một kết luận vượt dữ kiện không được đưa ra.

Giữ đúng tổng hoàn 500000/còn 400000; hai phương án CRM; ba hồ sơ nhà cung cấp độc lập phải lọc đủ trước chấm; chuỗi WB001 có bốn lần nhận/ba khóa duy nhất. Không biến ba phương án thiết kế phiếu thành ba nhà cung cấp hoặc gộp hai CRM với hồ sơ lựa chọn.

## 13. Tự đối chiếu

### Bài 1

Nguyên dương trước, thiếu chứng từ bổ sung trước cấp và ngưỡng dưới/từ 20 triệu của phiếu đủ điều kiện là các quy tắc có nguồn. Đo chờ/sai cấp cũng là mục tiêu bắt buộc trong dữ kiện; chi tiết mốc/tập, danh mục/nguồn, định danh, lịch sử và chất lượng vận hành cần được làm rõ theo phạm vi. Công sức xây/thường lệ và một phần hình thức giao diện/dashboard có thể so đánh đổi khi không làm mất điều kiện/kết quả cần.

Một phương án dùng có tệp như đã xác minh đủ chưa đáp ứng nghĩa FULL. Cần làm rõ nguồn hoặc sửa phương án; không đưa vào tập dùng thật rồi để giá/tốc độ bù. Câu hỏi về dashboard có thể là ai dùng dữ liệu nào để quyết định việc gì và cách hiện tại thiếu ở đâu; câu hỏi dữ kiện là trường nào/chủ thể nào chứng minh đã kiểm tra đủ danh mục, theo bản nào, khi chưa rõ/lỗi thì sao.

Có thể giới hạn một loại/đơn vị/kênh với người/cơ chế xác minh đủ nghĩa, quyền, công suất, log và hỗ trợ. Hồ sơ ngoài phần đó phải có luồng/người nhận, không bỏ mặc. Thay cách làm giữ quy tắc là thiết kế; bỏ chứng từ hoặc đổi đúng 20 triệu sang trưởng bộ phận là thay chính sách, chưa được dữ kiện bài cho phép.

### Bài 2

A/B cần mô tả rõ sau tiền đạt ai/hệ thống nào xác minh, dùng danh mục/nguồn nào, trạng thái thiếu/đủ/chưa rõ và tác động được/không được tạo. B cần tập mà tự động thực sự chứng minh đủ nghĩa, đường chuyển người, công suất và log nối cả hai nhánh; A cần phân công/quyền/công suất/ghi vết, không chỉ “có người”.

C như đang mô tả không đủ căn cứ FULL. Có thể bổ sung nguồn xác minh/thay thiết kế rồi đánh giá lại như phương án khác, với ca/trách nhiệm/ngoại lệ; không chỉ đổi nhãn đạt. Cần tách khả năng thử/học khỏi mở cho hồ sơ thật.

Các nhận định ít tích hợp, ít thao tác hoặc dễ đổi phải gắn phần đã có, phạm vi, người nhận công việc và bằng chứng. Một phương án chuyển thời gian tiết kiệm của người nộp thành việc đối soát chưa có người nhận chưa chứng minh tốt hơn. Đổi danh mục cần nguồn/hiệu lực/cập nhật đồng bộ, không tự dễ vì thủ công/tự động. Đổi mã/cấu hình chưa tự thu hồi dữ liệu/tác vụ đã phát sinh.

### Bài 3

```text
A = 20 + 0.1NH
B50 = 80 + (0.05N + 6)H
```

Với H=6, N=200: A=140, B=176 giờ-người, A ít hơn 36. Với N=800: A=500, B=356, B ít hơn 144. Điểm bằng nhau khi `20+0.6N=116+0.3N`, tức N=320 mỗi tháng trong đúng mô hình sáu tháng.

Kịch bản 20% tự xác minh có B20=`80+(0.08N+6)H`; khi H=6/N=800 là 500 giờ-người, bằng A. Hai kịch bản thay thế nhau, không cộng. Điểm cân bằng giờ-người không là ngưỡng ngành, quyền duyệt hoặc bằng chứng đạt chất lượng.

Cần dữ kiện về lưu lượng/cơ cấu theo thời gian, tỷ lệ/tập xác minh đủ nghĩa, phút thao tác và ngoại lệ, công suất/giờ làm, công sức theo dõi/duy trì, giá dịch vụ/hạ tầng, đào tạo/chuyển đổi và các phần bị giả định tương đương. Chưa biết tiền, ngày lịch, chờ hoặc độ đúng chỉ từ số công sức.

Một phép học quan trọng là thử/đối chiếu tập dữ liệu có chuẩn độc lập để biết dịch vụ xác minh đủ nghĩa trên tập nào, bao nhiêu phải chuyển người và công việc phát sinh. Kết quả có thể thay thứ tự A/B và điều kiện sử dụng. Không gọi thành công từ hasAttachment hoặc chọn mẫu dễ rồi suy tỷ lệ toàn bộ. Công việc ít liên quan chưa giúp giảm bất định đang quyết định giá trị của B.

### Bài 4

Với 70% T1/30% T2, A=3.4 và B=2.6. Với 30% T1/70% T2, A=2.6 và B=3.4. Kết quả đổi vì mô hình phản ánh ưu tiên khác, không vì điểm chứng minh một chân lý thiết kế.

Người giữ mục tiêu/quyền lựa chọn và các bên chịu tác động cần căn cứ cho ưu tiên; BA tổng hợp phân tích, kỹ thuật/QA/vận hành/dữ liệu cung cấp thông tin chuyên môn. Cần định nghĩa tiêu chí, hướng tốt hơn, dữ kiện gốc, quy tắc chuyển thành mức lợi ích, phạm vi và mức chắc chắn. Các điểm trong bài chỉ minh họa số học, chưa là đánh giá A/B thật.

Nếu trùng lợi ích thì tách cơ chế/tập hoặc bỏ đếm trùng. Nếu chỉ có thứ hạng, chưa tự cộng khoảng cách số như thang lợi ích có nghĩa. Đầu vào thiếu ghi chưa rõ và xem việc học/độ nhạy; không gán điểm giữa hoặc 0 để che khoảng trống. Không sửa trọng số chỉ để bên ưa thích thắng. C chưa chứng minh điều kiện không được vào tổng dùng thật để giá bù.

### Bài 5

Một khuyến nghị phù hợp có thể xem A cho phạm vi nhỏ nếu người/quyền/công suất/ghi vết được xác nhận, đồng thời học phần quyết định tính khả thi/lợi ích của B. Nếu lưu lượng cao và tập tự xác minh đủ nghĩa/công sức toàn vòng đời được chứng minh phù hợp, xem B với điều kiện và bằng chứng đó. Không gọi A mặc nhiên đủ khi thiếu người hoặc B tự động nên tốt hơn. C chưa đáp ứng theo mô tả không được chọn dùng thật.

Ghi nhu cầu/phạm vi/nguồn, điều kiện trước hành động nào, người xác nhận theo vai trò, rủi ro/người nhận và sự kiện xem lại. Không điền budget/ngày/tên thiếu nguồn. Hồ sơ đang mở cần quyết định bản theo mốc nghiệp vụ, định danh/lần nộp/dữ kiện/cấp lần đầu/mốc/người nhận; không tự áp bản mới nhất/reset mốc/phát lại tác vụ. Khôi phục mã không tự khắc phục tác động đã tạo, cần đối soát và xử lý trong quyền.

W1 chờ đã kết thúc 30 phút; W2 tuổi mở 170 phút tại 11:00, chưa có chờ đã kết thúc; W3 cần xác minh, không gán 0 hoặc chắc mở. Hàng đợi cấp duyệt sau tiền/chứng từ đạt, bắt đầu xử lý khác phê duyệt xong. Không trộn các loại thời gian.

Sai cấp quan sát được `1/58×100%≈1.72%`; bao phủ `58/60×100%≈96.67%`. Chưa có tỷ lệ toàn 60; không dùng 1/60 như hai phiếu thiếu đúng. Mẫu số 0 là chưa có dữ liệu phù hợp. Sửa sau không xóa sai đầu, đổi dữ kiện hợp lệ cần lịch sử; vi phạm tiếp nhận nếu có báo riêng. 96.67% là kết quả tính, không là ngưỡng chấp nhận.

Cần đối soát ca sai/hai log thiếu, xác minh phần ảnh hưởng/nguyên nhân và điều kiện phạm vi mới. Chưa có đường cơ sở/đối chứng, dữ liệu về cơ chế A/B và yếu tố khác nên chưa khẳng định cải thiện do lựa chọn hoặc mọi kênh đạt. Tỷ lệ nhỏ/nhiều ca khác đúng không bù điều kiện bắt buộc.

### Bài 6

| Ca | Tự đối chiếu |
|---|---|
| Hoàn tiền | giữ hai ý định hợp lệ tổng 500000/còn 400000, replay không ghi lần ba. Có thể so cách thông báo/tra kết quả hoặc mức lịch sử/cảnh báo nâng cao sau khi đối soát tối thiểu đủ; không cho mỗi lần nhận ghi mới. Cần định danh/nội dung/kết quả và nguồn giao dịch; màn hình/HTTP đúng chưa chứng minh một lần ghi tiền. |
| Fit-Gap | hai CRM cùng nhu cầu/tiêu chí. Có thể so cấu hình với mở rộng/đổi cách làm nếu giữ yêu cầu cần; cần bằng chứng gap, nguồn lực toàn vòng đời, tích hợp/chuyển dữ liệu và ảnh hưởng người dùng. Chưa có dữ liệu đáp ứng/chi phí thì chưa chọn bên thắng; một demo/hành trình không là toàn bộ CRM. |
| Nhà cung cấp | ba hồ sơ độc lập; hai đã chứng minh đủ vào chấm, bên chưa chứng minh bị loại trước. Có thể so tiêu chí tăng lợi ích/chi phí của tập đủ hoặc xét bằng chứng bổ sung theo cơ chế cho phép, giữ lịch sử. Điểm/giá không bù điều kiện; chưa có điểm/trọng số thì chưa xếp hai bên còn lại. |
| API giao hàng | 4 lần nhận/3 khóa duy nhất, E3 trùng/E2 muộn theo giả định nguồn. Có thể so cách trình bày kết quả tạm/đối soát và xử lý trong hợp đồng giữ đúng ngữ nghĩa/tác động. Chưa thấy E2 ngay chưa đủ gọi mất; cần kỳ vọng/thời hạn, sau chuỗi E2 đã đến. Không suy từ mạng/cập nhật lùi hoặc coi một chuỗi trên giấy chứng minh actual/mọi nguồn. |

## 14. Những lỗi làm phân tích đánh đổi thành bảo vệ phương án có sẵn

| Lỗi | Điều chỉnh đề xuất |
|---|---|
| Bắt đầu bằng công nghệ ưa thích | chốt nhu cầu, quyết định, phạm vi và điều kiện trước |
| Đưa quy tắc bắt buộc vào tổng có thể bù | xét điều kiện trước, giữ trạng thái chưa chứng minh/không đáp ứng rõ |
| Tên thủ công/tự động thay mô tả | nêu dữ kiện, người/hệ thống, ngoại lệ, trách nhiệm và bằng chứng |
| Phục vụ ít hơn nhưng gọi cùng kết quả | ghi phạm vi và so cùng ranh giới, có luồng phần ngoài phạm vi |
| Chỉ tính công sức xây | xem vận hành, hỗ trợ, ngoại lệ, duy trì, chuyển đổi và phần chưa lượng hóa |
| Giờ-người được coi ngày lịch/chờ/giá tiền | giữ đơn vị và bổ sung dữ kiện/công suất/chi phí tương ứng |
| Dùng một dự báo lưu lượng/tỷ lệ tự động chắc chắn giả | nêu kịch bản, độ nhạy và phép học có thể đổi lựa chọn |
| Trọng số được đổi để bên thích thắng | giữ nguồn mục tiêu và lý do thay, công bố dữ kiện/quy đổi/giới hạn |
| Lợi ích bị đếm nhiều tên | kiểm tra cơ chế/tập công việc và quan hệ tiêu chí |
| Điểm cao được coi bằng chứng thực thi | giữ nguồn, expected, actual, phạm vi và điều kiện trước dùng |
| Đổi cấu hình được coi khôi phục mọi tác động | đối soát hồ sơ/tác vụ/dữ liệu/tiền và trách nhiệm chuyển tiếp |
| Chỉ ghi phương án chọn | giữ phương án đã xét, lý do loại, bất định, điều kiện và sự kiện xem lại |
| Tỷ lệ lỗi nhỏ/log thiếu được dùng cho kết luận đẹp | báo phần chưa biết/bao phủ, xử lý vi phạm và giữ giới hạn |

Một phân tích đánh đổi hữu ích cho thấy mỗi lựa chọn tạo kết quả gì, cần điều kiện nào và hệ quả nào phải có người nhận. BA giúp các bên nhìn cùng nguồn, phạm vi, giả định và bằng chứng để quyết định có thể được giải thích, kiểm chứng và xem lại khi bối cảnh thay đổi.
