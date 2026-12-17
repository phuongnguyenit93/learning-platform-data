# Dự báo nguy cơ chậm tốt nghiệp do thiếu lớp

> **Trọng tâm bài học:** Dự báo đường hoàn thành nghĩa vụ của từng hồ sơ và cả nhóm khi lớp, chỗ học và thời điểm công nhận kết quả bị giới hạn. **Nguyên tắc cốt lõi:** Chỉ kết luận từ chương trình áp dụng cho đúng khóa, chính sách đúng cơ sở và phiên bản kế hoạch có căn cứ; một đường học cá nhân khả thi chưa chứng minh cả nhóm có thể tốt nghiệp đúng hạn.

## Mục tiêu học tập

- Phân biệt nghĩa vụ học phần còn thiếu với nhu cầu đăng ký lớp học phần và nhu cầu thi lại.
- Xác định cửa sổ học hợp lệ từ chuỗi tiên quyết, mốc đăng ký và hạn công nhận kết quả.
- Tính số sinh viên có thể đồng thời hoàn thành đúng hạn dưới sức chứa chung của các lớp.
- Kiểm chứng tác động của mở thêm lớp, danh sách chờ và thay đổi kết quả được công nhận trên toàn chuỗi.
- Lập cảnh báo có căn cứ phiên bản, giới hạn kết luận, người xử lý và điều kiện gỡ cảnh báo.

## 1. Bài toán không chỉ là đếm số tín chỉ còn thiếu

Trong quản lý đào tạo từ tuyển sinh đến tốt nghiệp, một sinh viên có thể còn rất ít học phần nhưng vẫn không kịp tốt nghiệp: học phần bắt buộc không mở trong kỳ cần học, lớp học phần đã hết chỗ, hoặc học phần tiên quyết chỉ có kết quả sau thời điểm được phép đăng ký học phần tiếp theo. Đây là rủi ro do khả năng cung ứng đào tạo, không đồng nghĩa sinh viên học yếu hay thiếu chủ động.

Bài học thuộc phần **Tiến độ và cảnh báo** của BUSINESS_DOMAIN_EDUCATION. Mục tiêu là xác định ai có nguy cơ chậm tốt nghiệp **do không tiếp cận được lớp phù hợp**, kỳ nào là điểm nghẽn và phương án tổ chức đào tạo nào thực sự tháo gỡ được điểm nghẽn đó.

Một dự báo hữu ích phải trả lời được năm câu hỏi:

1. Theo chương trình và chính sách áp dụng, sinh viên thực sự còn thiếu nghĩa vụ học tập nào?
2. Có đường học hợp lệ để hoàn thành các nghĩa vụ đó trước hạn dự kiến không?
3. Đường học đó có lớp, chỗ học, lịch học và thời điểm công bố kết quả phù hợp không?
4. Nếu nhiều sinh viên cùng cần một nguồn lực, cơ sở có thể bảo đảm bao nhiêu người hoàn thành đúng hạn?
5. Khi bổ sung hoặc hủy lớp, kết quả dự báo thay đổi ở đâu, đối với nhóm nào?

Không được lấy một thông báo “không có lớp để đăng ký” rồi suy ngay thành “chắc chắn chậm tốt nghiệp”. Sinh viên có thể được học một học phần thay thế đã phê duyệt, thi lại không cần học lại, học ở kỳ phụ hoặc chuyển một kết quả đã có sang chương trình hiện hành. Ngược lại, nhìn thấy một lớp trong kế hoạch cũng chưa đủ để kết luận đã có đường tốt nghiệp khả thi.

> Các cơ sở, mã học phần, mốc thời gian và chính sách trong bài là tình huống giả định để phân tích nghiệp vụ. Không phải quy định chung cho mọi cơ sở giáo dục.

## 2. Phân biệt các đối tượng để không dự báo sai

| Đối tượng | Ý nghĩa trong bài toán | Nhầm lẫn cần tránh |
|---|---|---|
| Học phần | Thành phần của chương trình, có mã, số tín chỉ, điều kiện và vai trò trong yêu cầu tốt nghiệp | Có học phần trong danh mục không có nghĩa kỳ tới sẽ mở lớp |
| Lớp học phần | Một lần tổ chức giảng dạy cụ thể, gắn học phần, kỳ, cơ sở, lịch, hình thức và sức chứa | Cộng mọi lớp mang cùng mã thành chỗ học dùng được cho mọi sinh viên |
| Kỳ đào tạo | Khoảng thời gian tổ chức học và chốt kết quả, có các mốc đăng ký riêng | Xem kỳ thi là một kỳ đào tạo mới hoặc coi kết thúc học là đã có kết quả hợp lệ |
| Lần đăng ký | Một lần sinh viên đăng ký vào lớp học phần, có trạng thái và lịch sử riêng | Một lần đăng ký bị hủy và lần đăng ký thay thế trở thành hai nhu cầu hoặc hai chỗ đang chiếm |
| Lần thi | Một lần đánh giá của sinh viên theo quy định áp dụng | Thi lại tự động cần lớp học lại, hoặc mỗi lần thi đạt lại sinh thêm tín chỉ |
| Kết quả được công nhận | Kết quả đã đáp ứng điều kiện công nhận vào yêu cầu chương trình | Có điểm tạm thời, yêu cầu chuyển điểm đang chờ duyệt hoặc đang theo học đều được xem là đã hoàn thành |
| Yêu cầu tốt nghiệp | Tập nghĩa vụ theo chương trình áp dụng: học phần bắt buộc, nhóm tự chọn, điều kiện khác | Đủ tổng tín chỉ thì chắc chắn đủ điều kiện tốt nghiệp |
| Mốc hoàn thành mục tiêu | Hạn sinh viên cần hoàn thành nghĩa vụ và có kết quả được công nhận | Ngày lễ trao bằng và ngày chốt hồ sơ được dùng thay cho nhau |

Dữ liệu gốc nên giữ được các lần đăng ký và lần thi riêng biệt. Dự báo sử dụng **kết quả học tập được công nhận theo chính sách**, chứ không cộng số bản ghi đăng ký hoặc bản ghi điểm.

Ví dụ, một sinh viên có một lần đăng ký học phần X bị rút, một lần học lại đang hiệu lực và hai lần thi trong lần học trước. Những bản ghi đó không tạo thành bốn nhu cầu học X. Cần xác định X đã được công nhận chưa, lần học lại có còn cần thiết không và sinh viên đang chiếm chỗ ở lớp nào.

## 3. Chốt phạm vi chính sách trước khi tính đường học

Một điều kiện hợp lệ tại cơ sở A có thể không hợp lệ tại cơ sở B. Cùng một cơ sở cũng có thể áp dụng các phiên bản chính sách khác nhau theo chương trình, khóa hoặc giai đoạn hiệu lực.

Mỗi kết quả dự báo cần gắn ít nhất:

- Cơ sở quản lý đào tạo và, nếu khác, cơ sở thực tế tổ chức lớp.
- Chương trình, phiên bản chương trình, khóa tuyển sinh và hồ sơ học tập đang xét.
- Phiên bản chính sách cho điều kiện tiên quyết, học lại, thi lại, giới hạn tải học, đăng ký chéo và công nhận tương đương.
- Thời điểm chụp dữ liệu, mốc hoàn thành mục tiêu và phạm vi các kỳ được dự báo.
- Phiên bản kế hoạch mở lớp và trạng thái phê duyệt của kế hoạch đó.

Không chọn máy móc “chính sách mới nhất”. Cần xác định chính sách nào áp dụng cho hồ sơ và hành vi đang xét: điều kiện đăng ký trong kỳ tương lai, công nhận kết quả của lần học trước hay xét tốt nghiệp. Khi có quy định chuyển tiếp, phải giữ được căn cứ chuyển tiếp. Nếu phạm vi áp dụng còn tranh chấp, kết quả là **chưa đủ căn cứ dự báo**, không tự chọn phiên bản có lợi hoặc bất lợi hơn.

### 3.1. Những quy tắc ảnh hưởng trực tiếp đến nguy cơ thiếu lớp

| Nhóm quy tắc | Câu hỏi nghiệp vụ cần trả lời |
|---|---|
| Tiên quyết và học trước | Phải có kết quả đạt trước khi đăng ký, trước khi bắt đầu học hay trước khi được công nhận kết quả học phần sau? |
| Song hành | Hai học phần có được học cùng kỳ không? Nếu rút học phần nền thì nghĩa vụ học phần sau thay đổi thế nào? |
| Tải học | Có giới hạn tín chỉ hoặc số học phần, và ngoại lệ nào đã được phê duyệt cho sinh viên này? |
| Học lại, thi lại | Không đạt lần thi có bắt buộc học lại không? Thi lại có thể hoàn thành trước hạn chốt kết quả không? |
| Tương đương, thay thế | Học phần thay thế đáp ứng nghĩa vụ nào, áp dụng cho chương trình nào và cần quyết định phê duyệt nào? |
| Học khác cơ sở | Lớp tại cơ sở khác có được đăng ký và công nhận không? Có hạn ngạch, điều kiện di chuyển hay lịch không tương thích không? |
| Xét hoàn thành | Hạn nhận điểm, hạn duyệt công nhận và điều kiện ngoài tín chỉ là gì? |

Ngoại lệ đang được đề xuất không được xử lý như ngoại lệ đã được duyệt. Có thể dùng nó trong kịch bản giả định, nhưng không dùng để xóa cảnh báo của kế hoạch hiện hành.

## 4. Xây dựng phần nghĩa vụ còn thiếu đúng bản chất

### 4.1. Không lấy danh sách học phần chưa có điểm làm danh sách phải mở lớp

Cần đối chiếu kết quả được công nhận với cấu trúc yêu cầu của chương trình:

- Với học phần bắt buộc: xác định học phần còn thiếu hoặc nghĩa vụ đã được một học phần tương đương đáp ứng.
- Với nhóm tự chọn: xác định phần tín chỉ hoặc số học phần còn thiếu của nhóm, cùng những lựa chọn hợp lệ còn lại.
- Với học phần đang học: giữ trạng thái chưa hoàn thành; có thể tạo một nhánh giả định đạt, nhưng không nhập nhánh đó vào kết quả đã được công nhận.
- Với kết quả chuyển đổi hoặc miễn học: chỉ xem đã hoàn thành khi trạng thái công nhận đáp ứng quy định.
- Với thi lại: phân biệt khả năng hoàn tất bằng đánh giá lại với nhu cầu thật sự phải vào lớp học lại.

Một học phần không được phân bổ trùng vào nhiều nhóm yêu cầu nếu chương trình không cho phép. Một lần học cải thiện đã đủ điều kiện công nhận cũng không tự động tạo ra nhu cầu bắt buộc cho mục tiêu tốt nghiệp.

### 4.2. Nhu cầu có thời điểm, không chỉ có số lượng

Đối với mỗi nghĩa vụ còn thiếu, xác định:

- Kỳ sớm nhất sinh viên đủ điều kiện học.
- Kỳ muộn nhất còn kịp hoàn thành chuỗi nghĩa vụ phía sau.
- Các lớp hoặc phương án thay thế có thể dùng.
- Nhu cầu đã được đăng ký và nhu cầu chưa có chỗ.
- Mức chắc chắn của dữ liệu: đã được xác nhận, có điều kiện hoặc chưa rõ.

Ví dụ, sinh viên cần học P trước Q và Q trước R. Nếu R phải hoàn thành ở kỳ K3 thì P không thể bị dời đến K3 chỉ vì “vẫn trong năm dự kiến tốt nghiệp”. Khoảng thời gian phù hợp của P được suy ngược từ chuỗi P → Q → R.

Với nhóm tự chọn cần chọn một trong ba học phần, sinh viên tạo **một nghĩa vụ lựa chọn**, không phải ba nhu cầu bắt buộc độc lập. Nếu đếm cả ba vào tổng thiếu chỗ, cơ sở sẽ mở lớp sai nhu cầu.

## 5. Xác định khả năng cung ứng lớp có thể sử dụng

Một lớp học phần chỉ góp phần giảm rủi ro khi đáp ứng đồng thời các điều kiện liên quan:

1. Được tổ chức trong kỳ và có kết quả công nhận kịp mốc cần thiết.
2. Cho phép sinh viên thuộc phạm vi cơ sở, chương trình và đối tượng đang xét đăng ký.
3. Phù hợp điều kiện tiên quyết và các phê duyệt cần thiết.
4. Có lịch học, lịch đánh giá và hình thức học tương thích.
5. Có chỗ thực sự phân bổ được, không chỉ còn chỉ tiêu trên một báo cáo chưa cập nhật.
6. Đạt trạng thái tổ chức đủ chắc chắn cho kịch bản đang dùng.

Không cộng sức chứa của hai lớp nếu chúng dùng chung một hạn ngạch. Không xem chỗ dành riêng cho một nhóm khác là chỗ chung, trừ khi chính sách cho phép chuyển hạn ngạch. Với lớp lý thuyết đi kèm nhóm thực hành, chỗ khả dụng phải có một tổ hợp lý thuyết và thực hành hợp lệ; không lấy riêng sức chứa lớp lý thuyết.

### 5.1. Phân biệt kế hoạch, cam kết tổ chức và đăng ký đã xác nhận

| Tình trạng lớp | Cách đưa vào dự báo |
|---|---|
| Mới được đề xuất | Chỉ vào kịch bản mở rộng; không bảo đảm sinh viên đã có đường học |
| Đã được phê duyệt nhưng chưa mở đăng ký | Có thể là nguồn cung kế hoạch, kèm điều kiện và mốc rà soát |
| Đang mở đăng ký | Dùng số chỗ và quyền đăng ký tại thời điểm chụp dữ liệu |
| Đã chốt danh sách | Dùng các lần đăng ký còn hiệu lực; chuyển lớp phải có phương án được duyệt |
| Có nguy cơ không đủ số lượng tối thiểu | Gắn rủi ro hủy lớp, không mặc định sẽ hủy hoặc sẽ tổ chức |
| Đã hủy | Loại khỏi nguồn cung hiện hành và đánh giá lại các nghĩa vụ bị ảnh hưởng |

Số chỗ trống không nên được tính bằng cách trừ tất cả lịch sử đăng ký khỏi sức chứa. Chỉ những trạng thái thực sự giữ chỗ theo chính sách mới tham gia. Danh sách chờ, đăng ký hết hiệu lực và yêu cầu chuyển lớp cần xử lý theo trạng thái riêng.

Khi tính nhu cầu còn chưa có chỗ, không cộng sinh viên đã có đăng ký hợp lệ vào bên cầu rồi lại trừ chỗ của chính họ thêm một lần. Có thể mô hình hóa toàn bộ chỗ và toàn bộ sinh viên, hoặc chỗ còn lại và nhu cầu chưa được đáp ứng; không trộn hai cách tính.

## 6. Dự báo trên hai tầng: từng sinh viên và cả nhóm

### 6.1. Tầng cá nhân: có tồn tại đường học hợp lệ không?

Dựng các phương án theo kỳ cho nghĩa vụ còn thiếu, có xét:

- Thứ tự tiên quyết, song hành và ngày công bố kết quả.
- Lịch mở lớp và khả năng tương đương hoặc thay thế đã hợp lệ.
- Tải học và xung đột thời khóa biểu.
- Các mốc công nhận, thực tập, đồ án hoặc điều kiện khác ảnh hưởng đường hoàn thành.

Kết quả cần trả về kỳ hoàn thành sớm nhất **theo những giả định đã nêu**, không chỉ một con số tín chỉ.

Nếu chưa tìm thấy đường trước hạn trong phạm vi K1–K5, chỉ được kết luận “chưa có đường khả thi trong phạm vi K1–K5 theo kế hoạch hiện tại”. Không được suy thành không bao giờ tốt nghiệp được hoặc ấn định một kỳ xa hơn khi chưa có dữ liệu lớp.

### 6.2. Tầng nhóm: các đường cá nhân có thể cùng thực hiện không?

Có ba sinh viên cùng đủ điều kiện cho một lớp hai chỗ. Với từng người, một đường học đúng hạn đều tồn tại. Nhưng cả ba không thể đồng thời thực hiện đường đó.

Vì vậy phải đánh giá phân bổ chung theo từng kỳ, từng lớp và từng hạn ngạch. Với một nhóm nhu cầu có thời gian và lựa chọn tương đương xác định, có thể dùng cách nhìn:

**Thiếu chỗ = lớn hơn giữa 0 và (nhu cầu hợp lệ chưa được đáp ứng − chỗ có thể phân bổ cho đúng nhóm).**

Đây chỉ là tín hiệu sơ bộ ở một điểm nghẽn. Không cộng các thiếu hụt của nhiều học phần thành số sinh viên chậm tốt nghiệp, vì cùng một sinh viên có thể nằm trong nhiều thiếu hụt. Cũng không lấy tổng chỗ toàn cơ sở trừ tổng nhu cầu khi các chỗ đó không thay thế cho nhau.

Tầng phân bổ phải xác định được:

- Bao nhiêu người có thể hoàn thành đúng hạn cùng lúc.
- Những nghĩa vụ và kỳ nào chặn nhóm còn lại.
- Chính sách nào quyết định thứ tự khi thiếu chỗ.
- Có thể kết luận tới từng người hay mới chỉ tới một nhóm cạnh tranh.

Nếu chưa phân bổ theo chính sách được duyệt, cảnh báo cá nhân nên là “thuộc nhóm cạnh tranh nguồn cung chưa đủ”, không phải khẳng định người đó sẽ mất chỗ.

### 6.3. Tách nguyên nhân cung ứng khỏi nguyên nhân khác

Nên so sánh hai kịch bản có cùng hồ sơ sinh viên và cùng chính sách:

- **Kịch bản tham chiếu:** các nghĩa vụ cần học được cung ứng đủ chỗ trong những kỳ hợp lệ, nhưng vẫn giữ tiên quyết, tải học, lịch khả dụng của sinh viên và hạn công nhận.
- **Kịch bản kế hoạch:** chỉ sử dụng các lớp, chỗ và lịch của kế hoạch hiện hành.

Nếu tham chiếu có đường đúng hạn nhưng kế hoạch không có, sự khác biệt là bằng chứng của thiếu hụt cung ứng trong mô hình. Nếu cả hai đều không có đường đúng hạn, không quy toàn bộ sự chậm trễ cho thiếu lớp; có thể thời gian còn lại đã ngắn hơn chuỗi tiên quyết tối thiểu.

Một hồ sơ có thể có nhiều nguyên nhân đồng thời. Chẳng hạn, vừa chưa hoàn thành học phần nền vừa không có lớp mở ở kỳ kế tiếp. Cần ghi từng nguyên nhân và điều kiện, không ép mọi cảnh báo vào một nhãn duy nhất.

### 6.4. Luồng phân tích và phản hồi quyết định

```mermaid
flowchart TD
    A["Chốt cơ sở, khóa và phiên bản chính sách"] --> B["Chuẩn hóa kết quả được công nhận"]
    B --> C["Xác định nghĩa vụ còn thiếu"]
    C --> D["Dựng đường học cá nhân theo kỳ"]
    D --> E{"Có đường đúng hạn?"}
    E -->|Không| F["So sánh tham chiếu để tách nguyên nhân"]
    E -->|Có| G["Kiểm tra phân bổ chung và sức chứa"]
    G --> H["Đối chiếu lịch và hạn công nhận"]
    F --> I["Lập cảnh báo kèm căn cứ và giới hạn"]
    H --> I
    I --> J["Đánh giá can thiệp trên toàn chuỗi"]
    J --> K["Lưu phiên bản và theo dõi sự kiện"]
    K -->|Dữ liệu thay đổi| A
```

Luồng này không thực hiện giữ chỗ hay xét tốt nghiệp. Khi kế hoạch lớp thay đổi, phải tính lại các đường phụ thuộc và phân bổ chung, không chỉ sửa nhãn cảnh báo của học phần vừa được bổ sung.

## Sản phẩm mẫu: thêm một lớp đầu chuỗi chưa chắc cứu được tiến độ

### 7.1. Dữ kiện tình huống

Cơ sở giả định **CS-A** quản lý chương trình phiên bản **CT-2024**, áp dụng cho khóa tuyển sinh 2024 trong tình huống này. Hồ sơ trong ví dụ áp dụng bộ chính sách **CS-A/DT-2027.1**, đã được xác định hợp lệ cho nhóm sinh viên và các kỳ đang xét.

Các quy tắc được dùng:

- P, Q và R đều là học phần bắt buộc, mỗi học phần 3 tín chỉ.
- Chuỗi tiên quyết là P → Q → R; phải có kết quả đạt được công nhận trước đăng ký học phần sau, không học đồng thời.
- Không có học phần thay thế, thi lại độc lập hoặc đăng ký chéo đã được duyệt trong tình huống này.
- Bốn sinh viên A, B, C và D đều đã hoàn thành các nghĩa vụ khác; tải học và lịch không tạo thêm ràng buộc.
- A, B, C còn thiếu cả P, Q, R; D đã được công nhận P và còn thiếu Q, R.
- Để tập trung vào rủi ro cung ứng, giả định mọi người đạt ngay lần học tiếp theo. Đây không phải cam kết về kết quả học tập.
- Mốc chốt kết quả phục vụ mục tiêu là 31/01/2029. Kết quả K3 được công nhận ngày 10/01/2029 nên còn kịp; kết quả K4 và K5 thì không.
- Kết quả các học phần tiên quyết được công nhận trước đăng ký kỳ kế tiếp. Không có người học ngoài bốn người cạnh tranh các chỗ trong bảng.

| Kỳ đào tạo | Mốc công nhận kết quả | Lớp P | Lớp Q | Lớp R |
|---|---|---|---|---|
| K1 | 30/04/2028 | P-K1: 2 chỗ | Không mở | Không mở |
| K2 | 31/08/2028 | Không mở | Q-K2: 3 chỗ | Không mở |
| K3 | 10/01/2029 | P-K3: 1 chỗ | Không mở | R-K3: 3 chỗ |
| K4 | 30/04/2029 | Không mở | Q-K4: 1 chỗ | Không mở |
| K5 | 31/08/2029 | Không mở | Không mở | R-K5: 1 chỗ |

Các lớp trong bảng là kế hoạch đã được phê duyệt của kịch bản cơ sở; không giả định đã có đăng ký giữ chỗ. Các kỳ K1–K5 là các kỳ đào tạo liên tiếp của tình huống giả định.

### 7.2. Tự phân tích trước khi xem lời giải

1. Mỗi sinh viên có đường cá nhân nào để hoàn thành đúng hạn?
2. Cả bốn người có thể cùng thực hiện các đường đó không?
3. Nếu bổ sung một chỗ P-K1, số người có thể hoàn thành đúng hạn tăng bao nhiêu?
4. Cần bổ sung chỗ tại đâu để cả bốn có đường đúng hạn?
5. Nếu chưa có thứ tự ưu tiên được duyệt, có thể kết luận A, B hay C là người chậm không?

### 7.3. Tự đối chiếu

**Đường cá nhân:**

- Mỗi người trong A, B, C đều có thể đi P-K1 → Q-K2 → R-K3 nếu được phân chỗ.
- D có thể đi Q-K2 → R-K3.
- Như vậy, xét riêng từng hồ sơ, không ai bị chặn bởi độ dài chuỗi tiên quyết so với hạn mục tiêu.

**Phân bổ chung theo kế hoạch cơ sở:**

- P-K1 chỉ có 2 chỗ cho A, B, C, nên chỉ 2 người trong nhóm này có thể vào chuỗi đúng hạn.
- Q-K2 nhận 2 người đó và D: 3 người, vừa đủ 3 chỗ.
- R-K3 nhận cùng 3 người: vừa đủ 3 chỗ.
- Số người có thể cùng hoàn thành đúng hạn tối đa là **3 trong 4**.
- Người còn lại trong A, B, C đi P-K3 → Q-K4 → R-K5 và hoàn thành ở K5, muộn **2 kỳ** so với kỳ K3 cần đạt để kịp mục tiêu.

Kết luận “ít nhất một người trong A, B, C không có đường đúng hạn theo kế hoạch chung” có căn cứ. Kết luận “C sẽ chậm” thì chưa có căn cứ nếu chưa phân bổ theo chính sách.

| Kịch bản cung ứng | P-K1 | Q-K2 | R-K3 | Số người tối đa hoàn thành đúng hạn |
|---|---:|---:|---:|---:|
| Kế hoạch cơ sở | 2 | 3 | 3 | 3 |
| Chỉ thêm 1 chỗ P-K1 | 3 | 3 | 3 | 3 |
| Thêm 1 chỗ P-K1 và 1 chỗ Q-K2 | 3 | 4 | 3 | 3 |
| Thêm 1 chỗ ở cả ba điểm | 3 | 4 | 4 | 4 |

Nếu chỉ tăng P-K1, nhu cầu Q-K2 trở thành 4, nhưng Q-K2 vẫn chỉ có 3 chỗ. Nếu tăng cả P và Q, R-K3 lại thành điểm nghẽn. Ba chỗ bổ sung ở ba học phần là ba đơn vị sức chứa, nhưng chỉ giúp **thêm một sinh viên** có đường hoàn thành đúng hạn; không phải giúp ba sinh viên khác nhau.

Phương án thêm chỗ chỉ được xem khả thi khi sức chứa tăng có căn cứ về giảng viên, phòng, thiết bị, tổ chức đánh giá và phê duyệt. Con số trong bảng không tự tạo quyền đăng ký hoặc thay cho quyết định tổ chức lớp.

### 7.4. Đầu ra hoàn chỉnh: phiếu cảnh báo và tiêu chí kiểm chứng

Phiếu dưới đây là đầu ra điều phối nội bộ cho đúng ảnh chụp kế hoạch ở mục 7.1; ký hiệu **KH-CS-A-v1** chỉ là mã minh họa đặt cho bảng đó, không phải một kế hoạch bổ sung.

| Trường thông tin | Giá trị của phiếu CB-CS-A-01 |
|---|---|
| Phạm vi áp dụng | CS-A; khóa 2024; CT-2024; CS-A/DT-2027.1; KH-CS-A-v1; các kỳ K1–K5 |
| Mốc mục tiêu | Có kết quả được công nhận trước hoặc đúng 31/01/2029; K3 kịp, K4 và K5 không kịp |
| Nghĩa vụ và đường học | A–B–C thiếu P, Q, R; D thiếu Q, R; đường đúng hạn lần lượt là K1→K2→K3 và K2→K3 |
| Kết quả nhóm | Tối đa 3/4 hồ sơ hoàn thành đúng hạn theo kế hoạch và giả định đạt ở lần học tiếp theo |
| Phạm vi cảnh báo cá nhân | A–B–C thuộc nhóm cạnh tranh thiếu chỗ P-K1; chưa đủ căn cứ chỉ tên người mất chỗ |
| Đường muộn có dữ liệu | Một người trong A–B–C có thể đi P-K3→Q-K4→R-K5; muộn 2 kỳ so với K3 |
| Phương án cần thẩm định | P-K1 tăng từ 2 lên 3; Q-K2 và R-K3 cùng tăng từ 3 lên 4; kiểm tra nguồn lực và phê duyệt cả chuỗi |
| Đơn vị và hạn xử lý | Bộ phận điều phối đào tạo CS-A được đề xuất thẩm định trước khi chốt đăng ký K1; phải lấy ngày chốt thực tế từ lịch đăng ký, không tự đặt ngày |
| Điều kiện đóng cảnh báo | Phương án được duyệt, lịch và mốc công nhận còn phù hợp, đồng thời có phân bổ khả thi cho cả 4 hồ sơ; không chỉ có đề xuất tăng chỗ |
| Giới hạn | Không bảo đảm kết quả học tập; chưa phải kết luận xét tốt nghiệp; chỉ dùng dữ liệu K1–K5 đã mô tả |

**Tiêu chí nghiệm thu theo tình huống:**

1. **Cho trước** kế hoạch cơ sở và nhu cầu A–D, **khi** kiểm tra đồng thời cả nhóm, **thì** báo tối đa 3 người đúng hạn và không gán người chậm cụ thể trong A–B–C, vì chưa có phân bổ theo chính sách.
2. **Cho trước** chỉ P-K1 được tăng lên 3 chỗ, **khi** tính lại toàn chuỗi, **thì** số người đúng hạn tối đa vẫn là 3 vì Q-K2 chỉ có 3 chỗ cho nhu cầu 4 người.
3. **Cho trước** P-K1 có 3 chỗ, Q-K2 và R-K3 có 4 chỗ, mọi thay đổi được phê duyệt và giữ nguyên các điều kiện khác, **khi** phân bổ lại, **thì** cả 4 có đường đúng hạn theo giả định đạt đã nêu.
4. **Cho trước** phương án ở tiêu chí 3 mới là đề xuất, **khi** phát hành báo cáo kế hoạch hiện hành, **thì** giữ kết quả cơ sở 3/4 và trình bày 4/4 ở kịch bản có điều kiện; không đóng cảnh báo hiện hành.

**Vì sao chọn thiết kế này:**

- Tách kết luận nhóm khỏi tên cá nhân để không biến thiếu nguồn cung thành kết luận bất lợi chưa có căn cứ cho một sinh viên.
- Lưu phiên bản kế hoạch, chính sách và mốc mục tiêu để truy ngược được vì sao cùng hồ sơ lại có dự báo khác ở hai lần chạy.
- Giữ một bảng sức chứa chung cho cả nhóm để ba chỗ bổ sung ở ba học phần không bị hiểu thành ba người được cứu tiến độ.
- Gắn điều kiện đóng với toàn chuỗi và phê duyệt thực tế, vì bổ sung đầu chuỗi có thể chỉ đẩy điểm nghẽn sang học phần sau.

**Nhánh ngoại lệ tranh suất cuối:** Giả sử sau ảnh chụp, P-K1 đã xác nhận một chỗ và hai sinh viên đủ điều kiện cùng yêu cầu chỗ cuối. Cả hai có thể thấy chỗ trống ở cùng thời điểm nhưng tổng đăng ký xác nhận không được vượt 2. Phải xác định người được nhận theo CS-A/DT-2027.1; nếu chưa biết quy tắc phân xử, giữ cảnh báo ở mức nhóm và chuyển việc xác minh chính sách cho điều phối. Người còn lại chỉ được ghi danh sách chờ nếu quy trình cho phép, không được tính là đã có chỗ. Khi có xác nhận hoặc giải phóng chỗ, chụp dữ liệu mới và tính lại Q-K2, R-K3 trước khi thay đổi cảnh báo.

## 8. Diễn giải mức cảnh báo và độ chắc chắn

Nên tách hai chiều: **mức ảnh hưởng tới tiến độ** và **độ chắc chắn của căn cứ**.

| Kết quả nghiệp vụ | Điều đã biết | Cách diễn giải |
|---|---|---|
| Có đường đúng hạn trong kế hoạch | Có phương án thỏa điều kiện và phân bổ chung khả thi | Chưa thấy điểm nghẽn cung ứng trong phạm vi dự báo, không bảo đảm sinh viên sẽ đạt |
| Có đường nhưng nguồn cung có điều kiện | Phụ thuộc lớp chưa được phê duyệt, ngoại lệ chưa duyệt hoặc số lượng tối thiểu | Cần theo dõi điều kiện cụ thể và ngày quyết định |
| Thuộc nhóm cạnh tranh thiếu chỗ | Đủ điều kiện riêng nhưng nguồn cung không đủ cho cả nhóm | Cảnh báo rủi ro phân bổ, chưa khẳng định cá nhân nào bị chậm |
| Không có đường đúng hạn theo kế hoạch | Sau phân bổ hoặc ràng buộc đã xác định, không còn phương án hợp lệ trước hạn | Nêu điểm nghẽn, phạm vi kỳ và kịch bản đang áp dụng |
| Chưa đủ dữ liệu | Thiếu chính sách áp dụng, lịch mở lớp, công nhận kết quả hoặc thời khóa biểu trọng yếu | Yêu cầu hoàn thiện dữ liệu; không đưa ra kết luận an toàn giả |

Thiếu dữ liệu không phải rủi ro thấp. Nếu kế hoạch mở lớp K4 chưa có, một ô trống phải được phân biệt là “chưa lập kế hoạch”, “đã quyết định không mở” hay “không áp dụng”.

Không gán “80% nguy cơ chậm” chỉ từ chênh lệch 8 nhu cầu và 10 chỗ. Xác suất cần mô hình và dữ liệu được kiểm chứng cho đúng bối cảnh. Với phân tích kịch bản, nên nói rõ “nếu lớp X không tổ chức thì…” hoặc “theo kế hoạch đã duyệt tại thời điểm…”.

## 9. Cảnh báo phải dẫn tới một quyết định đào tạo cụ thể

Một cảnh báo có ích nên chứa:

- Hồ sơ hoặc nhóm chịu ảnh hưởng; chương trình, cơ sở và chính sách áp dụng.
- Nghĩa vụ còn thiếu, chuỗi liên quan và mốc hoàn thành mục tiêu.
- Lớp hoặc hạn ngạch gây nghẽn, kỳ sớm nhất cần tháo gỡ.
- Căn cứ dữ liệu và mức chắc chắn.
- Tác động dự kiến theo từng kịch bản.
- Đơn vị có thể xử lý, hạn cần quyết định và điều kiện để gỡ cảnh báo.

Ví dụ thông điệp cho nhóm trong tình huống:

> Theo kế hoạch CS-A đang xét, nhóm A–B–C cần 3 chỗ P-K1 nhưng hiện có 2. Tối đa 2 người trong nhóm có thể theo chuỗi P-K1 → Q-K2 → R-K3; một người sẽ phải dùng chuỗi K3 → K4 → K5 nếu không có phương án khác được duyệt. Chưa xác định cá nhân bị ảnh hưởng vì chưa phân bổ chỗ. Muốn cả bốn hồ sơ A–D kịp mốc 31/01/2029, cần kiểm tra đồng thời khả năng tăng P-K1 lên 3 chỗ, Q-K2 và R-K3 lên 4 chỗ.

Thông báo cho sinh viên cần nêu hành động họ có thể làm, như xác nhận nhu cầu hoặc làm việc với cố vấn, nhưng không yêu cầu tự xin vào một lớp chưa được phê duyệt. Báo cáo điều phối nội bộ có thể chi tiết hơn; không để một sinh viên nhìn thấy kết quả, thứ tự ưu tiên hoặc khó khăn của người khác.

### 9.1. Các phương án can thiệp và giới hạn

| Phương án | Điều cần kiểm tra trước khi coi là tháo gỡ |
|---|---|
| Tăng sức chứa lớp hiện có | Giới hạn thực hành, thiết bị, giảng viên, chỗ phụ trợ và các học phần phía sau |
| Mở thêm lớp | Phê duyệt tổ chức, lịch, người dạy, khả năng đạt số lượng tối thiểu và ngày có kết quả |
| Mở học phần ở kỳ phụ | Kỳ phụ có nằm trong phạm vi được công nhận, có kịp tiên quyết và hạn chốt không? |
| Cho học lớp tại cơ sở khác | Quyền đăng ký, công nhận, di chuyển, lịch và hạn ngạch có thật sự phù hợp không? |
| Dùng học phần thay thế | Quyết định áp dụng cho đúng chương trình, đúng nghĩa vụ và đúng sinh viên |
| Ưu tiên nhóm sắp tốt nghiệp | Căn cứ chính sách, ảnh hưởng đến nhóm khác và cách xử lý trường hợp đồng hạng |
| Thi lại thay học lại | Chỉ dùng nếu chính sách cho phép và có lịch đánh giá, công nhận kịp hạn |

Mỗi phương án cần được đánh giá trên toàn chuỗi và toàn nhóm. Chuyển một chỗ từ khóa dưới sang nhóm sắp tốt nghiệp có thể giảm chậm tốt nghiệp trước mắt nhưng gây thiếu tiên quyết cho khóa dưới. Báo cáo phải nêu sự dịch chuyển đó, không chỉ số người được cứu ở kỳ hiện tại.

Không tự động miễn tiên quyết, giảm chuẩn đầu ra hoặc tự phê duyệt tương đương để làm cho dự báo “đẹp hơn”.

## 10. Khi nào cần tính lại và khi nào được gỡ cảnh báo?

Các sự kiện có thể thay đổi đường học gồm:

- Lớp được phê duyệt, đổi lịch, tăng chỗ hoặc bị hủy.
- Lần đăng ký được xác nhận, rút, hủy, chuyển lớp hoặc hết quyền giữ chỗ.
- Có kết quả học tập được công nhận, sửa điểm có hiệu lực hoặc quyết định công nhận tương đương.
- Sinh viên được duyệt học khác cơ sở, ngoại lệ tải học hoặc kế hoạch học tập mới.
- Chính sách hoặc chương trình có thay đổi áp dụng hợp lệ.
- Mốc mục tiêu được sinh viên và cơ sở điều chỉnh có căn cứ.

Phải lưu kết quả theo thời điểm để giải thích vì sao cảnh báo xuất hiện hoặc biến mất. Khi xem lại, cần biết dự báo cũ đã dùng kế hoạch lớp và chính sách nào; không tính lại bằng dữ liệu hôm nay rồi coi đó là điều đã biết trước đây.

Cảnh báo chỉ được gỡ khi căn cứ gây nghẽn đã được xử lý trong cùng phạm vi:

- Đề xuất mở lớp chưa phê duyệt không đủ để gỡ cảnh báo của kế hoạch hiện hành.
- Thêm lớp nhưng trùng lịch bắt buộc không phải đã có đường khả thi.
- Sinh viên đã có chỗ P nhưng Q và R vẫn thiếu thì chỉ cập nhật điểm nghẽn, không đóng toàn bộ cảnh báo.
- Đổi hạn mục tiêu sang kỳ muộn hơn cần ghi nhận là đổi kế hoạch, không báo là cơ sở đã khắc phục thiếu lớp.
- Khi dữ liệu mâu thuẫn, chuyển sang trạng thái cần xác minh thay vì khẳng định hết rủi ro.

Dự báo phục vụ cố vấn và tổ chức đào tạo. Nó không thay thế kết luận xét tốt nghiệp, cũng không tự tạo quyết định buộc thôi học, xử lý học vụ hay hạn chế quyền đăng ký.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Tiếp tục báo thiếu lớp mã cũ dù học phần tên khác đã thay thế hợp lệ | So khớp theo mã/tên thay vì nghĩa vụ; cơ sở có thể mở lớp không còn cần thiết | Đối chiếu quyết định thay thế cho đúng CT và khóa; đã đáp ứng nghĩa vụ thì bỏ nhu cầu bắt buộc mã cũ |
| Tính điểm thi lại hoặc điểm đang phúc khảo như tín chỉ đã được công nhận | Nhầm lần thi, điểm tạm và kết quả có hiệu lực; đường học phía sau được mở quá sớm | Giữ nhánh chờ xử lý; chỉ cập nhật nghĩa vụ sau khi kết quả có hiệu lực và thỏa chính sách công nhận; ghi ngày hiệu lực |
| Sao chép toàn bộ sức chứa lớp ghép cho từng chương trình | Không nhận diện hạn ngạch dùng chung; tổng phân bổ vượt sức chứa thực | Dùng một nguồn cung chung cùng phần dành riêng; ví dụ lớp 30 chỗ cho hai CT không thành 60 chỗ |
| Chuyển kết quả tự động giữa hai hồ sơ chương trình của cùng sinh viên | Đồng nhất người học với hồ sơ đào tạo; có thể bỏ sót nghĩa vụ riêng | Chọn đúng hồ sơ và mốc tốt nghiệp; chỉ dùng kết quả liên hồ sơ khi có căn cứ công nhận áp dụng |
| Coi lớp còn chỗ là dùng được dù trùng lịch bắt buộc | Bỏ qua lịch học, đánh giá hoặc di chuyển; sinh viên có đường trên giấy nhưng không thể học | Kiểm tra tổ hợp lịch của từng hồ sơ; lớp trùng lịch chỉ vào nhánh ngoại lệ khi có phê duyệt phù hợp |
| Dự đoán chắc chắn học phần sẽ mở hằng năm từ một năm lịch sử | Lấy thói quen thay quyết định tổ chức; đường học phụ thuộc lớp chưa được xác nhận | Ghi kỳ mở tiếp theo và nguồn xác nhận; kế hoạch chưa duyệt chỉ vào kịch bản có điều kiện |
| Hủy lớp vì ít đăng ký hiện tại mà không xem nhu cầu sau tiên quyết | Nhu cầu tiềm ẩn chưa đủ điều kiện đăng ký bị bỏ sót; hủy lớp có thể chặn cả chuỗi | Dự báo nhóm đủ điều kiện ở kỳ cần lớp, kiểm tra mốc đạt tiên quyết và quy tắc số lượng tối thiểu trước quyết định |
| Kết luận đủ điều kiện tốt nghiệp khi đường học phần không nghẽn | Bỏ nghĩa vụ ngoài học phần như thực tập và chuẩn đầu ra; cảnh báo thiếu lớp bị dùng sai thành xét tốt nghiệp | Báo đúng phạm vi là đường học phần; liên kết kiểm tra các nghĩa vụ khác trước kết luận xét hoàn thành |
| Cộng ba học phần tự chọn thành ba nhu cầu bắt buộc khi chỉ cần chọn một | Nhầm tập lựa chọn với nghĩa vụ; phóng đại thiếu chỗ và mở lớp thừa | Mô hình hóa một nghĩa vụ cùng các lựa chọn hợp lệ; xác nhận hướng học trước khi chốt nhu cầu chắc chắn |
| Gán không mở lớp cho mọi ô kế hoạch trống | Không phân biệt thiếu dữ liệu và quyết định không tổ chức; có thể báo chậm sai | Dùng trạng thái riêng: chưa lập kế hoạch, đã quyết định không mở, không áp dụng; yêu cầu xác minh trước khi kết luận thiếu cung |

## Bài thực hành

Mỗi bài là một tình huống giả định độc lập, không cộng dữ kiện giữa các bài hoặc với A–D ở sản phẩm mẫu. Trong từng bài, chính sách nêu tên đã được xác định áp dụng hợp lệ cho cơ sở, khóa, chương trình và các kỳ đang xét; chỉ dùng những khả năng được đề bài cho phép.

### Bài 1. Đếm nhu cầu còn cần chỗ

**Đầu vào:** CS-B, khóa 2025, CT-B25, chính sách B/DT-v1, ảnh chụp trước kỳ T1. Bốn hồ sơ cùng cần nghĩa vụ học phần X, đều đủ điều kiện, lịch phù hợp và không có phương án thay thế. X-T1 có sức chứa 2; chính sách chỉ đăng ký xác nhận mới giữ chỗ. S1 có một đăng ký cũ đã rút và một đăng ký X-T1 đang xác nhận; S2 có hai lần thi không đạt thuộc một lần học cũ và bắt buộc học lại; S3 trong danh sách chờ; S4 chưa gửi yêu cầu. Không ai đã được công nhận X và không có người khác cạnh tranh.

**Yêu cầu đầu ra:** Tính tổng nghĩa vụ còn thiếu, chỗ đang giữ, chỗ còn lại, nhu cầu chưa có chỗ và thiếu chỗ tối thiểu nếu cả nhóm cần học T1. Nêu lý do không đếm đăng ký cũ và hai lần thi thành nhu cầu bổ sung.

### Bài 2. Hạn công nhận chặn đường tiên quyết

**Đầu vào:** CS-C, khóa 2024, CT-C24, chính sách C/DT-v2. Sinh viên U thiếu H và J; H là tiên quyết của J, kết quả H phải có hiệu lực trước lúc đăng ký J. J chỉ mở T2, chốt đăng ký ngày 05/08/2028, không có bổ sung muộn hoặc miễn tiên quyết. H-T1 đủ chỗ, lịch phù hợp, nhưng kết quả chỉ được công nhận ngày 10/08/2028. J-T2 đủ chỗ, lịch phù hợp và có kết quả ngày 10/12/2028; mốc mục tiêu là 31/12/2028. Cả hai lớp không có đối thủ cạnh tranh. Phương án đang đề xuất là công nhận H ngày 01/08/2028, chưa được duyệt; không có lớp J khác trong phạm vi T1–T2.

**Yêu cầu đầu ra:** Kết luận đường đúng hạn trong kế hoạch hiện hành và trong kịch bản đề xuất. Xác định căn cứ để gọi đây là thiếu chỗ hay lệch mốc công nhận, và điều kiện cập nhật cảnh báo.

### Bài 3. Tranh chỗ cuối, danh sách chờ và phúc khảo

**Đầu vào:** CS-D, khóa 2024, CT-D24, chính sách D/DT-v3. V và W đã không đạt M, phải học lại và cùng đủ điều kiện M-T1. M-T1 còn một chỗ cuối, không có chỗ đang giữ tạm; hai yêu cầu đến đồng thời. Chỉ theo dõi một chỗ này; các chỗ khác đã được chốt cho người học ngoài V–W và không thay đổi. Chính sách cho điểm ưu tiên V cao hơn W; người không được nhận chỗ được đưa vào danh sách chờ và không giữ chỗ. Cả hai chỉ còn M để đủ nghĩa vụ học phần trước hạn và không có lớp thay thế. Sau khi V được xác nhận chỗ, phúc khảo lần thi cũ của V làm kết quả chuyển sang đạt và có hiệu lực công nhận trước khi học M-T1. Chính sách cho phép hủy đăng ký học lại không còn cần thiết; chỗ giải phóng chỉ chuyển thành xác nhận cho W sau khi W phản hồi nhận chỗ còn trong hạn và được kiểm tra lại điều kiện.

**Yêu cầu đầu ra:** Lập bảng trạng thái ở ba thời điểm: trước phân bổ, sau phân bổ, sau công nhận điểm V và xử lý đề nghị cho W. Nêu giới hạn kết luận nếu W chưa phản hồi và kiểm tra số chỗ V–W giữ trong phần còn lại không vượt một.

### Bài 4. Thẩm định phương án mở lớp trên toàn chuỗi

**Đầu vào:** CS-E, khóa 2025, CT-E25, chính sách E/DT-v1. Năm hồ sơ đủ điều kiện và đều thiếu chuỗi A→B→C, mỗi học phần 3 tín chỉ, chỉ học một học phần trong chuỗi mỗi kỳ; kết quả được công nhận trước đăng ký kỳ kế tiếp. A-T1 có 3 chỗ, B-T2 có 4, C-T3 có 3. Mọi lớp được duyệt, không trùng lịch, không có đối thủ khác, không có thay thế/thi lại độc lập; giả định đạt ngay. C-T3 có kết quả trước hạn mục tiêu, không có phương án nào khác trong T1–T3. Tổ điều phối đề xuất tăng riêng A-T1 thêm 2 chỗ. Muốn tăng chỗ ở lớp nào cũng phải có phê duyệt nguồn lực của lớp đó.

**Yêu cầu đầu ra:** Tính số người tối đa đúng hạn ở kế hoạch cơ sở và khi chỉ tăng A. Đề xuất lượng chỗ tăng tối thiểu ở từng lớp để cả năm có đường đúng hạn; viết một cảnh báo nội bộ ngắn có phạm vi, điểm nghẽn, điều kiện đóng và giới hạn cá nhân hóa.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1:** Tổng nghĩa vụ còn thiếu X là 4; S1 giữ 1 chỗ nên còn 1 chỗ cho 3 hồ sơ S2–S4 chưa có chỗ. Thiếu tối thiểu là 3 − 1 = **2 chỗ**. Cách tương đương là xét cả nhóm: 4 nhu cầu với sức chứa 2. Lần đăng ký cũ của S1 đã rút không giữ chỗ; hai lần thi của S2 là lịch sử đánh giá của cùng nghĩa vụ, không tạo hai nhu cầu học lại. S3 ở danh sách chờ chưa được đáp ứng; S4 chưa gửi yêu cầu vẫn là nhu cầu hợp lệ cho dự báo nhóm, không phải đăng ký xác nhận.

**Bài 2:** Kế hoạch hiện hành không có đường đúng hạn trong T1–T2: ngày 10/08 muộn hơn chốt đăng ký J ngày 05/08, dù J-T2 còn chỗ. Ngay cả kịch bản đủ chỗ vẫn vướng mốc này, nên không được báo nguyên nhân là thiếu chỗ. Nếu phương án 01/08 được duyệt và kết quả H thực tế đạt, có hiệu lực đúng mốc thì U có đường H-T1→J-T2 kịp 31/12. Khi mới đề xuất, giữ cảnh báo hiện hành và ghi nhánh có điều kiện; chỉ cập nhật sau khi căn cứ công nhận cùng quyền đăng ký hợp lệ đã xác minh. Không suy ra kỳ tốt nghiệp sau T2 vì đề không cung cấp lớp tiếp theo.

**Bài 3:** Bảng trạng thái phải phân biệt công nhận nghĩa vụ với giữ chỗ; các tỷ lệ dưới đây chỉ xét một chỗ còn lại dành cho V–W, không phải tổng sức chứa M-T1:

| Thời điểm | V | W | Chỗ giữ và kết luận |
|---|---|---|---|
| Trước phân bổ | Thiếu M, chưa có chỗ | Thiếu M, chưa có chỗ | 0/1 giữ; nhóm cạnh tranh thiếu 1 chỗ, chưa có người được xác nhận |
| Sau phân bổ theo ưu tiên | Đăng ký xác nhận M-T1 | Danh sách chờ | 1/1 giữ; V có đường học có điều kiện đạt, W chưa có đường theo lớp hiện hành |
| Sau công nhận điểm đạt cũ của V | Nghĩa vụ M đã đáp ứng; hủy đăng ký học lại theo chính sách | Được đề nghị chỗ, chưa phản hồi | 0/1 giữ theo dữ kiện đề; chưa tính W đã có chỗ. Khi W nhận trong hạn và đủ điều kiện, xác nhận W, thành 1/1 giữ |

V có nhiều lần thi nhưng chỉ được công nhận một nghĩa vụ M theo chính sách. Phúc khảo có hiệu lực làm giảm nhu cầu học lại; việc có chỗ trống mới không tự động xác nhận cho W. Chỉ sau khi W nhận chỗ đúng quy trình mới có căn cứ cập nhật đường của W; mọi ảnh chụp đều giữ giới hạn tối đa 1 chỗ.

**Bài 4:** Cơ sở có tối đa **3/5** người đúng hạn vì A-T1 và C-T3 cùng chỉ có 3 chỗ. Chỉ tăng A lên 5 vẫn tối đa **3/5**, do C còn 3 và B chỉ có 4. Muốn đủ 5 phải tăng A thêm **2**, B thêm **1**, C thêm **2** chỗ, tổng 5 đơn vị sức chứa nhưng chỉ thêm 2 người có đường đúng hạn. Phương án chỉ hợp lệ sau phê duyệt nguồn lực và giữ nguyên khả năng công nhận đúng mốc.

Mẫu cảnh báo: “CS-E, CT-E25, khóa 2025, E/DT-v1: trong T1–T3 tối đa 3/5 hồ sơ có đường A→B→C kịp hạn theo giả định đạt. Chỉ tăng A không xử lý nghẽn B và C. Đề nghị thẩm định tăng A +2, B +1, C +2; chỉ đóng cảnh báo khi cả chuỗi được duyệt và phân bổ chung khả thi. Chưa có căn cứ chỉ tên hai người bị ảnh hưởng khi chưa áp dụng chính sách phân bổ.”

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tổng chỗ toàn cơ sở lớn hơn tổng nhu cầu vẫn có thể có nguy cơ chậm tốt nghiệp do thiếu lớp?
2. Một kết quả thi đã có điểm khác gì một kết quả được công nhận trong việc mở đường tiên quyết?
3. Tại sao mỗi sinh viên đều có đường cá nhân đúng hạn mà cả nhóm vẫn không thể đồng thời đi các đường đó?
4. Lớp được đề xuất khác lớp được phê duyệt ở điểm nào khi đánh giá điều kiện đóng cảnh báo?
5. Nếu cả kịch bản tham chiếu đủ cung và kế hoạch hiện hành đều không có đường đúng hạn, có thể kết luận toàn bộ nguyên nhân là thiếu lớp không?
6. Khi đổi mục tiêu sang kỳ muộn hơn và cảnh báo biến mất, phải giải thích thay đổi đó như thế nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Chỗ không thay thế tự do cho nhau: có thể thuộc học phần khác, sai kỳ cần học, dành riêng cho chương trình khác hoặc trùng lịch. Phải kiểm tra nguồn cung dùng được cho đúng nghĩa vụ và hồ sơ, không chỉ cộng tổng.
2. Điểm có thể còn tạm thời, chờ phúc khảo hoặc chờ quyết định công nhận. Chỉ kết quả có hiệu lực đáp ứng đúng quy tắc và thời điểm tiên quyết mới mở đường kế tiếp; không cộng mỗi lần thi thành tín chỉ mới.
3. Các đường cá nhân có thể cùng dùng một chỗ hoặc một hạn ngạch. Kiểm tra cá nhân không giữ chỗ cho tất cả, nên phải kiểm tra phân bổ chung trước khi kết luận số người cùng đúng hạn.
4. Lớp đề xuất chỉ là điều kiện giả định, chưa bảo đảm nguồn lực hoặc quyền tổ chức. Lớp được duyệt có thể vào kế hoạch hiện hành nhưng vẫn phải kiểm tra lịch, chỗ và mốc công nhận; duyệt lớp một mình chưa đủ đóng cảnh báo toàn chuỗi.
5. Không. Cả hai cùng bất khả thi có thể vì chuỗi tiên quyết dài hơn thời gian còn lại hoặc hạn công nhận không phù hợp. Cần tách nguyên nhân, ghi rõ các ràng buộc còn giữ trong kịch bản tham chiếu thay vì quy mọi chậm trễ cho nguồn cung.
6. Ghi nhận thay đổi mốc mục tiêu và căn cứ của kế hoạch mới, đồng thời giữ dự báo cũ theo ảnh chụp cũ. Đây là điều chỉnh kế hoạch hoàn thành, không chứng minh cơ sở đã khắc phục thiếu lớp của mục tiêu ban đầu.

</details>

## Checklist nghiệm thu

- [ ] Mỗi dự báo ghi cơ sở, hồ sơ, khóa, chương trình, phiên bản chính sách, kế hoạch lớp và phạm vi kỳ.
- [ ] Nghĩa vụ còn thiếu đã đối chiếu kết quả có hiệu lực; không đếm trùng lần đăng ký, lần thi, học lại hoặc kết quả thay thế.
- [ ] Đường tiên quyết kiểm tra đúng mốc đăng ký, mốc công nhận và hạn mục tiêu, không chỉ thứ tự tên kỳ.
- [ ] Mỗi lớp dùng được đã qua kiểm tra lịch học, lịch đánh giá, quyền đăng ký và tổ hợp lý thuyết/thực hành liên quan.
- [ ] Sức chứa chung và hạn ngạch dành riêng không bị nhân đôi; cách tính không trộn tổng chỗ với nhu cầu chưa có chỗ.
- [ ] Danh sách chờ, chỗ đang giữ và đăng ký xác nhận được tách đúng trạng thái; ca tranh chỗ cuối không vượt sức chứa.
- [ ] Kết quả cá nhân được đối chiếu phân bổ chung; chưa có chính sách phân xử thì không gán tên người mất chỗ.
- [ ] Đã so sánh kịch bản tham chiếu với kế hoạch để không nhầm thiếu lớp, thiếu dữ liệu và chậm do chuỗi học vụ.
- [ ] Mọi can thiệp được tính lại trên toàn chuỗi và các nhóm bị dịch chuyển chỗ; đề xuất chưa duyệt không làm đóng cảnh báo.
- [ ] Cảnh báo có đơn vị xử lý, hạn cần quyết định, giới hạn dự báo và điều kiện đóng; thay đổi điểm có hiệu lực hoặc lớp bị hủy kích hoạt tính lại.
- [ ] Báo cáo lưu ảnh chụp để giải thích lịch sử; bản gửi sinh viên không lộ hồ sơ hay thứ tự ưu tiên của người khác.

## 12. Ghi nhớ

Dự báo chậm tốt nghiệp do thiếu lớp là phân tích **đường hoàn thành nghĩa vụ theo thời gian dưới giới hạn cung ứng**, không phải xếp hạng sinh viên theo số tín chỉ còn thiếu.

Ba nguyên tắc cốt lõi:

- Đọc đúng chương trình, kết quả được công nhận và chính sách gắn với cơ sở, phiên bản áp dụng.
- Kiểm tra cả đường học cá nhân lẫn khả năng phân bổ đồng thời cho nhóm sinh viên.
- Tháo gỡ toàn chuỗi trước hạn quyết định; thêm chỗ ở một học phần chưa chắc thêm được người tốt nghiệp đúng hạn.

Kết quả tốt nhất không chỉ nói “ai có rủi ro”, mà chỉ ra **kỳ nào cần lớp nào, bao nhiêu chỗ phù hợp, trước thời điểm nào và với điều kiện phê duyệt nào**.

## Tài liệu tham khảo

1. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học**. Tra cứu khung về kế hoạch học tập, đăng ký học tập, công nhận kết quả và xét tốt nghiệp để xác định những nội dung phải cụ thể hóa trong quy chế cơ sở. Tra tên, tình trạng hiệu lực và văn bản sửa đổi tại [Cơ sở dữ liệu quốc gia về văn bản pháp luật](https://vbpl.vn/); không dùng các quy tắc giả định CS-A–CS-E như nội dung của Thông tư.
2. **European Commission, ECTS Users’ Guide 2015**. Tra cứu cấu trúc chương trình, học phần, tích lũy và chuyển đổi tín chỉ để phân biệt nghĩa vụ đã được công nhận với các lần tham gia học hoặc đánh giá; đây là tài liệu tham chiếu, không tự áp dụng làm quy chế cho cơ sở Việt Nam. Tìm theo tên tài liệu tại [cổng European Education Area](https://education.ec.europa.eu/).
3. **1EdTech Consortium, Edu-API**. Tra cứu mô hình và thuật ngữ trao đổi dữ liệu về tổ chức, học phần, lần tổ chức giảng dạy và đăng ký để thiết kế nguồn dữ liệu dự báo không trộn đối tượng; đặc tả dữ liệu không quyết định quyền đăng ký hay ưu tiên học vụ. Tìm theo tên đặc tả tại [1EdTech](https://www.1edtech.org/).

Khi triển khai thực tế, bổ sung quy chế học vụ, chương trình áp dụng cho từng khóa và kế hoạch lớp đã được cơ sở phê duyệt kèm phiên bản hiệu lực. Các nguồn trên hỗ trợ đối chiếu khái niệm và khung quản lý, không thay thế những căn cứ nội bộ đó.
