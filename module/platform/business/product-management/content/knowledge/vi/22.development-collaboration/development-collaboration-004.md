# Phân biệt ước lượng kỹ thuật, dự báo tiến độ và cam kết kinh doanh

> **Trọng tâm bài học:** Phân biệt nhận định về công sức, dự báo thời điểm hoàn thành và quyết định hứa với bên liên quan để không biến một con số kỹ thuật thành ngày ra mắt ngoài ý muốn. **Nguyên tắc cốt lõi:** Dự báo phải giữ nguyên phạm vi, giả định và mức bất định; cam kết chỉ được hình thành khi người có thẩm quyền chủ động chọn đánh đổi cùng phương án ứng phó.

## Mục tiêu học tập

- Phân loại chính xác một phát biểu thành ước lượng kỹ thuật, dự báo tiến độ, mục tiêu hoặc cam kết kinh doanh và chỉ ra dữ kiện còn thiếu.
- Phân biệt ngày-người với thời gian lịch; nêu được vì sao không thể tự đổi story point hoặc tổng công sức thành ngày ra mắt.
- Đọc các xác suất hoàn thành tích lũy, tính rủi ro trễ mốc và nhận diện giới hạn của dự báo có điều kiện.
- Lập bản ghi cam kết có phạm vi, tiêu chí hoàn thành, người phê duyệt, điểm quyết định và phương án dự phòng.
- Soạn thông báo cập nhật khi giả định thay đổi, tách dữ kiện mới khỏi lời hứa và nêu rõ quyết định cần có.

Trong phát triển sản phẩm, ba câu hỏi thường bị nhập làm một:

- **Cần bao nhiêu công sức để làm?** Đây là câu hỏi về ước lượng kỹ thuật.
- **Với cách làm việc và điều kiện hiện tại, khi nào có thể xong?** Đây là câu hỏi về dự báo tiến độ.
- **Doanh nghiệp chấp nhận hứa điều gì, với ai, và chịu trách nhiệm thế nào nếu không đạt?** Đây là câu hỏi về cam kết kinh doanh.

Nhầm ba câu hỏi này khiến một con số dùng để thảo luận kỹ thuật biến thành ngày ra mắt, rồi biến thành lời hứa với khách hàng mà không ai chủ động quyết định. Người làm Product Management cần giữ rõ ranh giới giữa thông tin để lập kế hoạch và quyết định chấp nhận rủi ro. Mục tiêu không phải né tránh trách nhiệm, mà là ưu tiên đúng giá trị, phối hợp ra mắt có kiểm soát và điều chỉnh kế hoạch khi xuất hiện bằng chứng mới.

## 1. Ba khái niệm, ba loại đầu ra

| Khía cạnh | Ước lượng kỹ thuật | Dự báo tiến độ | Cam kết kinh doanh |
|---|---|---|---|
| Câu hỏi chính | Công việc này lớn và khó đến đâu? | Khả năng hoàn thành vào từng thời điểm là bao nhiêu? | Chúng ta chọn chịu trách nhiệm về kết quả nào? |
| Bản chất | Nhận định về công sức, độ phức tạp, bất định kỹ thuật | Nhận định có điều kiện về tương lai | Quyết định quản trị và giao tiếp |
| Đầu ra điển hình | Khoảng ngày-người, kích cỡ tương đối, phân rã và giả định | Khoảng thời gian, phân bố thời điểm hoàn thành, xác suất đạt mốc | Phạm vi, tiêu chí hoàn thành, mốc, điều kiện và phương án xử lý được phê duyệt |
| Đầu vào quan trọng | Yêu cầu, thiết kế, mã nguồn, phụ thuộc và điều chưa biết | Phạm vi, dữ liệu giao hàng, năng lực thực tế, việc đang làm, lịch và phụ thuộc | Giá trị, chi phí trễ, rủi ro, dự báo, nghĩa vụ và lựa chọn thay thế |
| Chủ thể đóng góp chính | Những người trực tiếp thực hiện công việc | Nhóm liên chức năng cùng người điều phối giao hàng | Người có thẩm quyền chấp nhận đánh đổi cho doanh nghiệp |
| Khi có thông tin mới | Ước lượng lại phần công việc bị ảnh hưởng | Cập nhật dự báo | Xem xét đổi kế hoạch; nếu đổi lời hứa phải chủ động thông báo và thống nhất theo thẩm quyền |

Ba lớp liên quan nhưng không có phép chuyển đổi tự động:

```mermaid
flowchart TD
    A["Làm rõ vấn đề và phạm vi"] --> B["Ước lượng công sức và phần chưa biết"]
    B --> C["Kết hợp dữ liệu thực hiện, nguồn lực và phụ thuộc"]
    C --> D["Dự báo tiến độ có điều kiện"]
    D --> E["So sánh phương án và rủi ro kinh doanh"]
    E --> F{"Người có thẩm quyền chấp thuận?"}
    F -->|Có| G["Ghi cam kết, tiêu chí xong và phương án ứng phó"]
    F -->|Chưa| H["Điều chỉnh phạm vi hoặc điều tra thêm"]
    H --> B
    G --> I["Theo dõi bằng chứng và tín hiệu thay đổi"]
    I -->|Giả định thay đổi| D
```

Một mốc bắt buộc từ bên ngoài cũng có thể xuất hiện trước. Khi đó, mốc trở thành **ràng buộc để tìm phương án khả thi**, không phải bằng chứng rằng phương án hiện tại có thể hoàn thành đúng hạn.

## 2. Ước lượng kỹ thuật: hiểu kích thước công việc, không tạo lời hứa

### 2.1. Ước lượng phải gắn với đối tượng rõ ràng

“Làm đặt lịch mất bao lâu?” là một câu hỏi thiếu dữ kiện. Đặt lịch có thể chỉ là chọn một khung giờ, hoặc bao gồm chống đặt trùng, đổi lịch, phân quyền, nhắc lịch, theo dõi chuyển đổi và hỗ trợ khách hàng.

Trước khi ước lượng, nhóm cần làm rõ tối thiểu:

1. Người dùng nào đang gặp vấn đề nào?
2. Hành vi nào nằm trong phạm vi và hành vi nào không?
3. Điều kiện nào được coi là hoàn thành?
4. Hệ thống, dữ liệu và bên ngoài nào có liên quan?
5. Điều gì đã biết, điều gì cần điều tra trước?

Một ước lượng có ích phải giữ lại các giả định này. Con số “5” tách khỏi phạm vi và đơn vị gần như không còn ý nghĩa để lập kế hoạch.

### 2.2. Phân biệt công sức và thời gian lịch

**Công sức** là lượng lao động cần bỏ ra. **Thời gian lịch** là khoảng thời gian trôi qua cho tới khi công việc hoàn thành.

Ví dụ, một thay đổi cần khoảng 4–6 ngày-người của lập trình viên. Điều này không đồng nghĩa với:

- một lập trình viên chắc chắn xong sau sáu ngày lịch;
- hai lập trình viên chắc chắn xong sau ba ngày;
- đưa thêm người vào cuối tuần sẽ giải quyết mọi chậm trễ.

Thời gian lịch còn chịu ảnh hưởng của việc trực vận hành, công việc đang dang dở, thứ tự phụ thuộc, chờ phê duyệt, môi trường kiểm thử, sửa lỗi, phối hợp và phát hành. Một số phần việc có thể làm song song, nhưng có phần chỉ bắt đầu được khi phần trước đã xong. Thêm người cũng có chi phí làm quen và phối hợp.

Nếu nhóm dùng story point hoặc kích cỡ S/M/L, hãy hiểu đó là thang đo tương đối trong bối cảnh của nhóm. Không tự quy đổi một point thành một số giờ cố định, so point giữa hai nhóm hoặc dùng tổng point làm thước đo năng suất cá nhân. Có thể dùng dữ liệu thực tế của cùng một nhóm để hỗ trợ dự báo, nhưng vẫn phải kiểm tra phạm vi và cách làm việc có còn tương đồng hay không.

### 2.3. Khoảng ước lượng phải nói rõ ý nghĩa

Câu “khoảng 3–5 ngày” cần được bổ sung: ngày-người hay ngày làm việc theo lịch, cho phần nào, dựa trên điều kiện gì, và khoảng này phản ánh mức tin cậy nào?

Một cách viết rõ hơn:

> Phần API tạo và hủy lịch được ước lượng khoảng 3–5 ngày-người của lập trình viên backend, gồm kiểm thử đơn vị và rà soát mã. Giả định quy tắc chống đặt trùng đã được thống nhất và dịch vụ lịch hiện tại có thể tái sử dụng. Chưa gồm thời gian chờ đối tác xác nhận hợp đồng API.

Khoảng thấp–cao ở đây là nhận định chuyên môn, **không mặc nhiên là khoảng tin cậy thống kê**. Đừng gắn nhãn “90% chắc chắn” nếu chưa có cách hình thành và kiểm tra nhận định đó.

### 2.4. Khi chưa đủ hiểu biết, ước lượng việc học trước

Nếu nhóm chưa biết nhà cung cấp có hỗ trợ hủy lịch hay không, việc ép đưa ra một con số chính xác cho toàn bộ tính năng thường chỉ che giấu bất định. Có thể đặt một cuộc điều tra kỹ thuật có giới hạn thời gian để:

- thử một luồng tích hợp tối thiểu;
- kiểm tra tài liệu và giới hạn của hệ thống;
- xác định phương án khả thi và phương án dự phòng;
- cập nhật phạm vi và ước lượng sau khi có kết quả.

Đầu ra của cuộc điều tra là bằng chứng và quyết định, không nhất thiết là mã có thể phát hành. Kết quả “không thể dùng phương án A” vẫn có giá trị nếu giúp tránh đầu tư sai.

## 3. Dự báo tiến độ: từ công việc đến khả năng hoàn thành

### 3.1. Dự báo luôn đi kèm điều kiện

Dự báo trả lời tương lai có khả năng diễn ra thế nào **nếu các giả định còn đúng**. Một bản dự báo hữu ích cần thể hiện:

- tập công việc đang xét và tiêu chí hoàn thành;
- thời điểm lập hoặc cập nhật dự báo;
- năng lực khả dụng, kể cả lịch nghỉ và nhiệm vụ vận hành;
- phụ thuộc quan trọng và thời điểm cần có đầu vào;
- khoảng thời gian hoặc xác suất đạt những mốc cụ thể;
- điều gì có thể làm dự báo thay đổi đáng kể.

“Dự kiến xong cuối tháng” mà không nêu những điều trên rất dễ bị người nhận hiểu là một lời hứa vô điều kiện.

### 3.2. Có nhiều cách dự báo, không phải cách nào cũng cần mô phỏng

**Với nhóm có dữ liệu giao hàng ổn định**, có thể tham khảo số hạng mục hoàn tất mỗi tuần hoặc thời gian từ khi bắt đầu đến khi hoàn tất. Dữ liệu phải có định nghĩa nhất quán: một hạng mục “xong” đã qua kiểm thử hay mới chỉ viết xong mã? Có tính phần sửa lỗi và chờ phát hành không?

**Với công việc ít lặp lại hoặc nhiều phụ thuộc**, nhóm có thể phân rã phạm vi, sắp xếp trình tự, xem phần việc nối tiếp quyết định mốc cuối, đối chiếu trường hợp tương tự và xây dựng các kịch bản. Một khoảng dự báo dựa trên kịch bản minh bạch tốt hơn một xác suất rất đẹp nhưng không có cơ sở.

**Với công việc quá mới**, hãy công bố giới hạn hiểu biết, hoàn thành bước khám phá có giới hạn, rồi cập nhật. Không nhất thiết trì hoãn mọi quyết định cho đến khi biết hết, nhưng quyết định phải tính đến chi phí của phần chưa biết.

Không cộng đơn giản các khoảng ước lượng rồi coi tổng là ngày hoàn thành. Những rủi ro chung có thể ảnh hưởng nhiều hạng mục cùng lúc; làm song song có thể giảm thời gian lịch; chờ một bên ngoài có thể kéo dài toàn bộ mốc.

### 3.3. Đọc đúng các mức xác suất

Giả sử một dự báo nói:

| Thời điểm hoàn thành | Khả năng hoàn thành vào hoặc trước mốc |
|---|---:|
| Cuối tuần 3 | 30% |
| Cuối tuần 4 | 70% |
| Cuối tuần 5 | 90% |

Đây là các xác suất **tích lũy**. Không cộng 30%, 70% và 90%. Theo dự báo này:

- 30% trường hợp hoàn thành trước hoặc vào cuối tuần 3;
- 40% trường hợp hoàn thành sau cuối tuần 3 nhưng không muộn hơn cuối tuần 4;
- 20% trường hợp hoàn thành sau cuối tuần 4 nhưng không muộn hơn cuối tuần 5;
- 10% trường hợp còn lại hoàn thành sau cuối tuần 5.

Các con số trên chỉ minh họa cách đọc một dự báo. Không thể rút chúng trực tiếp từ một khoảng ước lượng công sức mà chưa có mô hình, dữ liệu hoặc cơ sở nhận định tương ứng.

Một mốc “P90” thường được dùng để chỉ thời điểm mà mô hình dự báo cho khả năng hoàn thành vào hoặc trước đó khoảng 90%. Đó không phải bảo đảm. Nếu mô hình bỏ sót rủi ro hoặc điều kiện thay đổi, độ tin cậy thực tế có thể khác xa con số được báo cáo. Hãy nói rõ P90 đang áp dụng cho phạm vi nào và cho định nghĩa “hoàn thành” nào.

### 3.4. Không nhầm ngày sớm nhất với ngày nên truyền thông

Ngày sớm nhất có thể đạt phù hợp để tìm cơ hội tăng tốc, nhưng không tự động phù hợp để mua quảng cáo, ký điều khoản giao hàng hoặc đặt sự kiện ra mắt. Mức rủi ro chấp nhận được phụ thuộc hậu quả nếu trễ:

- thử nghiệm nội bộ, có thể chuyển lịch dễ dàng;
- bản dùng thử cho một nhóm nhỏ, có cách hỗ trợ thủ công;
- chiến dịch trả phí khó dời;
- nghĩa vụ có điều khoản, phụ thuộc nhiều bên.

Không có một mức xác suất chung phù hợp cho mọi trường hợp. Nhóm phải đưa rủi ro và chi phí ra để người có thẩm quyền quyết định, thay vì coi ngày trung bình hoặc ngày lạc quan là mặc định.

## 4. Cam kết kinh doanh: một quyết định có người chịu trách nhiệm

Cam kết kinh doanh là điều doanh nghiệp chủ động nhận trách nhiệm với một bên liên quan. Nó có thể là lời hứa nội bộ hoặc bên ngoài, nhưng không phải mọi cam kết đều là nghĩa vụ pháp lý như nhau. Khi có điều khoản hợp đồng, cần có người phụ trách thẩm quyền và chuyên môn liên quan xem xét.

Một cam kết tốt làm rõ:

| Thành phần | Câu hỏi phải trả lời |
|---|---|
| Giá trị cần bảo vệ | Tại sao mốc này quan trọng? Kết quả người dùng nào cần đạt? |
| Phạm vi tối thiểu | Những hành vi bắt buộc nào sẽ có? Điều gì chắc chắn chưa có? |
| Điều kiện hoàn thành | Có cần kiểm thử, theo dõi số liệu, đào tạo, hỗ trợ và bật cho người dùng không? |
| Mốc và đối tượng | Hứa với ai, vào thời điểm nào, cho bao nhiêu người dùng hoặc thị trường? |
| Giả định và phụ thuộc | Đầu vào nào phải đến đúng lúc? Ai chịu trách nhiệm theo dõi? |
| Rủi ro chấp nhận | Hậu quả trễ là gì? Ai đã chấp nhận đánh đổi? |
| Phương án ứng phó | Thu hẹp phạm vi, dời mốc, ra mắt giới hạn hay dùng phương án thay thế? |
| Điểm quyết định tiếp theo | Khi nào và với bằng chứng nào phải xem lại kế hoạch? |

Không cần biến mọi trao đổi thành hợp đồng dài. Tuy nhiên, nếu doanh nghiệp định chi tiền hoặc khách hàng định tổ chức công việc dựa vào lời nói đó, việc ghi rõ vài dòng sẽ giảm rất nhiều hiểu lầm.

### Những điều cam kết không làm được

- Một mục tiêu kinh doanh quan trọng không làm phần mềm tự hoàn thành nhanh hơn.
- Một cuộc họp chốt ngày không loại bỏ phụ thuộc kỹ thuật.
- Đổi nhãn “dự báo” thành “cam kết” không làm xác suất đạt mốc tăng lên.
- Cam kết ngày phát hành tính năng không có nghĩa là cam kết được mức tăng chuyển đổi do tính năng tạo ra.

Product Manager có thể chịu trách nhiệm về phạm vi, giả thuyết giá trị, kế hoạch đo lường và điều phối quyết định. Kết quả kinh doanh còn phụ thuộc hành vi khách hàng, phân phối, thị trường và nhiều yếu tố ngoài việc giao tính năng. Vì vậy, cần tách **cam kết bàn giao một năng lực** khỏi **mục tiêu tác động mà nhóm đang kiểm chứng**.

## 5. Sản phẩm mẫu: đặt lịch tư vấn trước chiến dịch tuyển sinh

### 5.1. Bối cảnh và phạm vi

Tình huống sau là ví dụ giả định để học cách phối hợp, không phải dữ liệu của một dự án thực.

Một sản phẩm giúp trung tâm đào tạo tiếp nhận học viên muốn ra mắt luồng đặt lịch tư vấn. Đội kinh doanh muốn chiến dịch bắt đầu vào đầu tuần 5. Vấn đề người dùng là phải nhắn tin qua lại nhiều lần mới chọn được giờ. Giả thuyết sản phẩm: cho phép tự chọn giờ sẽ giúp nhiều người hoàn tất yêu cầu tư vấn hơn.

Phạm vi ban đầu gồm:

1. Xem khung giờ còn chỗ và chọn một giờ.
2. Nhập thông tin liên hệ với sự đồng ý phù hợp.
3. Tạo lịch mà không cấp cùng một chỗ cho hai lượt đặt.
4. Gửi thông báo xác nhận.
5. Cho phép người dùng tự hủy hoặc đổi lịch.
6. Có dữ liệu đo luồng đặt lịch, màn hình lỗi và hướng dẫn hỗ trợ.
7. Kiểm thử các luồng chính và sự cố quan trọng; triển khai có thể tắt lại khi cần.

“Xong” trong ví dụ là đã kiểm thử, triển khai, bật cho nhóm trung tâm thí điểm, đo lường được và đội hỗ trợ biết cách xử lý. Chỉ gộp mã vào nhánh chính chưa được tính là xong.

### 5.2. Lớp thứ nhất: ghi nhận ước lượng

| Nhóm công việc | Ước lượng minh họa | Điều kiện cần giữ lại |
|---|---:|---|
| Chốt quy tắc đặt, hủy, đổi và mẫu luồng | 2–3 ngày-người của PM/thiết kế | Có người vận hành trung tâm để xác nhận quy tắc |
| Luồng giao diện phía ứng dụng | 4–6 ngày-người của lập trình viên ứng dụng | Hợp đồng API đã đủ ổn định |
| API và xử lý chống đặt trùng | 3–5 ngày-người của lập trình viên backend | Tái sử dụng được hệ thống lịch hiện tại |
| Kiểm thử tích hợp và chuẩn bị phát hành | 2–3 ngày-người của người kiểm thử/phát hành | Có dữ liệu thử và môi trường tích hợp sẵn sàng |

Bảng chưa bao gồm công sức tích hợp gửi thông báo vì nhà cung cấp chưa xác nhận cách dùng môi trường thử. Đây là một phần chưa biết phải làm rõ, không được ngầm coi là bằng không. Nhóm cũng ghi nhận có thể phải chờ nhà cung cấp 1–5 ngày làm việc theo lịch; đó là thời gian chờ, không phải 1–5 ngày-người lao động.

Không cộng bốn hàng rồi tuyên bố toàn bộ sản phẩm chắc chắn xong trong số ngày đó. Những hàng này thuộc các vai trò khác nhau, có thể chồng lấn một phần, chưa mô tả công việc đang có và còn thiếu một đầu vào quan trọng.

### 5.3. Lớp thứ hai: hình thành dự báo

Sau khi kiểm tra các hạng mục tương tự, năng lực nhóm, thứ tự phụ thuộc và rủi ro tích hợp, nhóm xây dựng bản dự báo minh họa như sau:

- 30% khả năng xong phạm vi đầy đủ vào hoặc trước cuối tuần 3.
- 70% khả năng xong vào hoặc trước cuối tuần 4.
- 90% khả năng xong vào hoặc trước cuối tuần 5.

Giả định đi kèm là đầu vào tích hợp được xác nhận trong tuần 1, không bổ sung phạm vi mới và lịch hỗ trợ vận hành giữ như đã thống nhất. Các tỷ lệ là giả định của tình huống, không phải kết quả tính từ bảng công sức ở trên.

Nếu chiến dịch bắt đầu đầu tuần 5 và tính năng phải sẵn sàng từ cuối tuần 4, mức 70% cũng có nghĩa là dự báo còn **30% khả năng không kịp**. Đây là thông tin để ra quyết định, không phải lý do dùng câu “gần như chắc chắn”.

### 5.4. Lớp thứ ba: lựa chọn cam kết

PM đưa ra các phương án, không chỉ đưa một ngày:

| Phương án | Giá trị giữ lại | Đánh đổi cần nêu |
|---|---|---|
| Giữ đầy đủ phạm vi và chiến dịch đầu tuần 5 | Trải nghiệm trọn vẹn nếu kịp | Chấp nhận rủi ro trễ theo dự báo; phải có phương án cho chiến dịch |
| Chỉ ra mắt đặt lịch và xác nhận; hủy/đổi qua hỗ trợ | Giữ khả năng tự chọn giờ và kiểm chứng nhu cầu | Đội hỗ trợ chịu thêm việc; phải dự báo lại, không mặc nhiên coi là chắc kịp |
| Dời chiến dịch | Có thêm dư địa hoàn tất phạm vi | Mất cơ hội hoặc phát sinh chi phí dời chiến dịch |
| Giữ chiến dịch nhưng dùng quy trình tiếp nhận cũ nếu tính năng chưa sẵn sàng | Không phụ thuộc hoàn toàn vào mốc phần mềm | Chưa đạt trải nghiệm tự đặt lịch cho toàn bộ người dùng chiến dịch |

Người có thẩm quyền có thể chọn phương án ra mắt giới hạn và giữ quy trình cũ làm dự phòng. Trước khi chốt, nhóm phải kiểm tra phạm vi tối thiểu có thực sự giảm rủi ro và đội hỗ trợ có tiếp nhận được khối lượng mới không. “Bỏ một nửa tính năng” không đồng nghĩa “giảm một nửa thời gian”.

Một bản ghi quyết định phù hợp có thể là:

> Mục tiêu chiến dịch vẫn là đầu tuần 5. Chưa hứa ra mắt toàn bộ luồng tự phục vụ. PM và kỹ thuật sẽ dự báo lại phạm vi đặt lịch tối thiểu sau khi xác minh tích hợp trong tuần 1. Chậm nhất cuối tuần 2, người phụ trách kinh doanh quyết định chiến dịch dùng luồng mới hay quy trình tiếp nhận hiện tại. Không công bố tự đổi lịch cho khách hàng trong đợt đầu. Nếu dùng luồng mới, phải đạt tiêu chí chống đặt trùng, đo lường và hỗ trợ đã thống nhất.

Đây là cam kết về **cách ra quyết định và điều kiện ra mắt**, không phải lời hứa rằng mọi tính năng đều sẽ có đúng đầu tuần 5.

### 5.5. Sản phẩm đầu ra: hồ sơ quyết định và cổng ra mắt

Để hoàn tất luồng từ ước lượng đến quyết định, nhóm lưu một hồ sơ có thể chuyển cho kinh doanh, kỹ thuật và hỗ trợ. Đây là bản hoàn chỉnh cho **quyết định hiện tại**; việc chưa hứa ngày bàn giao tính năng là một giới hạn có chủ đích, không phải bỏ trống thông tin.

| Trường | Nội dung đã thống nhất trong tình huống giả định |
|---|---|
| Kết quả muốn kiểm chứng | Học viên tự chọn được giờ; theo dõi tỷ lệ hoàn tất yêu cầu tư vấn, chưa hứa mức tăng chuyển đổi |
| Mục tiêu thời gian | Chiến dịch bắt đầu đầu tuần 5; đây không phải lời hứa có đầy đủ tính năng |
| Cơ sở quyết định hiện tại | Ước lượng theo vai trò tại mục 5.2; dự báo đầy đủ tại mục 5.3 chỉ áp dụng nếu đầu vào tích hợp có trong tuần 1 |
| Phạm vi ứng viên cho thí điểm | Xem giờ, nhập liên hệ và sự đồng ý phù hợp, tạo lịch chống trùng, xác nhận, đo lường và hỗ trợ; tự hủy/đổi chưa được công bố |
| Cam kết được phê duyệt lúc này | PM và trưởng kỹ thuật cung cấp dự báo mới cho lát cắt tối thiểu sau xác minh trong tuần 1; người phụ trách kinh doanh chốt luồng chiến dịch chậm nhất cuối tuần 2 |
| Quyền quyết định | Trưởng kỹ thuật xác nhận bằng chứng kỹ thuật; kiểm thử xác nhận tiêu chí chất lượng; người phụ trách kinh doanh chọn phương án và chấp nhận hệ quả chiến dịch |
| Điều kiện bật luồng mới | Đạt các tiêu chí nghiệm thu bên dưới, hỗ trợ tiếp nhận được hủy/đổi thủ công và có người chịu trách nhiệm tắt luồng |
| Dự phòng | Dùng quy trình tiếp nhận cũ cho chiến dịch nếu chưa đủ điều kiện; không quảng bá năng lực tự đổi lịch |
| Tín hiệu phải xem lại | Đối tác lỡ đầu vào tuần 1, phát sinh lỗi cấp trùng chỗ, thay đổi phạm vi hoặc hỗ trợ không đủ năng lực |
| Đầu mối cập nhật | PM ghi dữ kiện, tác động và phương án; người phụ trách kinh doanh duyệt thông điệp ra bên ngoài trước khi bộ phận truyền thông gửi |

**Tiêu chí nghiệm thu cho ứng viên thí điểm:**

| Mã | Given – When – Then |
|---|---|
| AC1 — Đặt thành công | **Given** một khung giờ còn chỗ và thông tin liên hệ hợp lệ, **When** học viên xác nhận đặt và hệ thống ghi nhận thành công, **Then** chỉ một lịch được tạo, chỗ tương ứng không còn khả dụng và học viên thấy xác nhận khớp với lịch đã ghi. |
| AC2 — Cạnh tranh chỗ cuối | **Given** hai người cùng thấy một chỗ cuối, **When** cả hai gửi yêu cầu đặt, **Then** không cấp cùng chỗ cho hai lịch; người không đặt được nhận thông báo chọn giờ khác, không nhận xác nhận thành công giả. |
| AC3 — Chưa rõ kết quả | **Given** phản hồi tạo lịch bị gián đoạn, **When** ứng dụng chưa biết máy chủ đã ghi lịch hay chưa, **Then** không tự khẳng định đặt thất bại hoặc khuyến khích tạo bản trùng; hệ thống có cách kiểm tra trạng thái yêu cầu và hướng dẫn hỗ trợ nếu chưa xác minh được. |
| AC4 — Hủy/đổi và vận hành | **Given** khách thí điểm cần hủy/đổi, **When** họ mở hướng dẫn, **Then** thấy kênh hỗ trợ đã có người tiếp nhận; sự kiện yêu cầu và kết quả được ghi theo quy tắc dữ liệu đã thống nhất, không quảng bá tự phục vụ chưa có. |
| AC5 — Sự cố thí điểm | **Given** có lỗi gây đặt trùng hoặc xác nhận sai, **When** người phụ trách vận hành kích hoạt phương án tắt, **Then** luồng mới ngừng nhận đặt, quy trình cũ tiếp nhận nhu cầu và các lịch đã tạo vẫn có người đối soát. |

**Ba điểm phân tích thiết kế:**

1. **Tách mục tiêu chiến dịch khỏi cam kết giao hàng:** vẫn có thể giữ cơ hội tuyển sinh mà không phát hành một lời hứa phần mềm chưa có căn cứ. Bản ghi nêu rõ ai chốt và thời hạn chốt để tránh trì hoãn vô hạn.
2. **Giảm hành vi, không giảm tính đúng đắn:** hủy/đổi có thể chuyển sang hỗ trợ nếu hỗ trợ thực sự đủ năng lực; chống đặt trùng, xác nhận đúng và khả năng tắt vẫn là điều kiện bắt buộc vì trực tiếp bảo vệ niềm tin người dùng.
3. **Không chuyển xác suất giữa hai phạm vi:** mức 70% và 90% chỉ dành cho phạm vi đầy đủ đã nêu. Lát cắt thí điểm phải có dự báo riêng sau xác minh tích hợp; việc nhỏ đi chưa chứng minh một mức tin cậy cụ thể.

**Nhánh ngoại lệ đầu-cuối:** nếu đầu vào đối tác không có trong tuần 1, PM đánh dấu dự báo cũ không còn áp dụng cho quyết định mới, ghi phần bị ảnh hưởng và cùng kỹ thuật xem xét xác nhận trong ứng dụng. Chậm nhất cuối tuần 2, nếu phương án thay thế chưa vượt qua AC1–AC5 hoặc chưa có dự báo chấp nhận được, người phụ trách kinh doanh chọn quy trình cũ cho đầu tuần 5; truyền thông bỏ lời hứa tự đặt lịch, hỗ trợ nhận nhu cầu theo quy trình đã có. Khi đầu vào đến sau đó, nhóm dự báo lại để chọn một đợt thí điểm khác, không tự phục hồi ngày hứa cũ.

## 6. Quy trình phối hợp từ yêu cầu đến mốc ra mắt

### Bước 1: Làm rõ nhu cầu kinh doanh trước khi hỏi ngày

Hỏi “ngày này quan trọng vì lý do gì?” thay vì chỉ hỏi “có làm kịp không?”. Mốc có thể gắn với một cơ hội thị trường, một cuộc trình diễn, một nghĩa vụ đã có, hoặc chỉ là mong muốn nội bộ. Mỗi trường hợp có cách đánh đổi khác nhau.

Nêu kết quả cần đạt dưới dạng vấn đề và giá trị. “Giúp học viên chọn được giờ trước khi rời trang” mở ra nhiều phương án hơn “phải có đủ năm màn hình đã vẽ”.

### Bước 2: Cùng xác định lát cắt tối thiểu có giá trị

PM, thiết kế, kỹ thuật, kiểm thử và vận hành cần biết phần nào bắt buộc để tạo giá trị an toàn. Một lát cắt nhỏ nhưng xuyên suốt thường hữu ích hơn hoàn thành nhiều thành phần rời rạc mà người dùng chưa sử dụng được.

Giảm phạm vi không có nghĩa là cắt những điều kiện chất lượng thiết yếu. Trong ví dụ đặt lịch, bỏ kiểm tra chống đặt trùng có thể làm mất niềm tin và gây thiệt hại vận hành. Có thể hoãn tự đổi lịch, nhưng không nên gọi một luồng tạo lịch không đáng tin cậy là “tối thiểu”.

### Bước 3: Tách phần chưa biết khỏi phần đã biết

Ghi rõ việc cần điều tra, người xử lý, hạn có thông tin và quyết định phụ thuộc kết quả đó. Ưu tiên tháo gỡ phần chưa biết có thể làm đổi toàn bộ phương án trước khi đầu tư sâu vào phần dễ làm.

### Bước 4: Lập dự báo với điều kiện nguồn lực thực tế

Xem cả công việc duy trì hệ thống, lịch nghỉ, thời gian hỗ trợ khách hàng và các nhiệm vụ ưu tiên khác. Nếu dùng dữ liệu thông lượng đã phản ánh gián đoạn thông thường, không tiếp tục trừ thêm cùng một phần gián đoạn một cách máy móc. Tránh tính dự phòng trùng nhiều lớp mà không ai giải thích được.

Phải phân biệt dự phòng cho biến động thông thường với rủi ro lớn riêng biệt. Chẳng hạn, môi trường đối tác có thể chậm vô thời hạn không được giải quyết bằng cách cộng ngầm hai ngày vào từng hạng mục.

### Bước 5: Đưa ra phương án và người quyết định

Mỗi phương án cần có giá trị, mốc dự báo, phần bị hoãn, rủi ro và hệ quả vận hành. PM chịu trách nhiệm giúp các bên hiểu lựa chọn. Kỹ thuật không nên bị yêu cầu “chịu trách nhiệm” cho quyết định kinh doanh mà họ không có quyền lựa chọn phạm vi hoặc mức rủi ro.

### Bước 6: Ghi lời hứa và cập nhật đúng nơi

Tách nhãn rõ ràng trong roadmap, báo cáo và cuộc họp:

- **Mục tiêu:** mốc hoặc kết quả muốn đạt.
- **Dự báo:** nhận định mới nhất về khả năng đạt.
- **Cam kết:** điều đã được phê duyệt để hứa.

Một hạng mục có thể có mục tiêu cuối tuần 4 nhưng dự báo hiện tại là tuần 4–5 và chưa được phép công bố ngày bên ngoài. Việc giữ cả ba thông tin không mâu thuẫn; nó giúp mọi người nhìn thấy khoảng cách phải xử lý.

## 7. Cập nhật khi điều kiện thay đổi

Thay đổi dự báo không đồng nghĩa thiếu trách nhiệm. Che giấu thông tin xấu để bảo vệ ngày đã nói mới khiến doanh nghiệp mất cơ hội ứng phó.

Nên cập nhật khi có một trong các tín hiệu đáng kể:

- phạm vi hoặc tiêu chí hoàn thành thay đổi;
- xuất hiện phụ thuộc mới hoặc bên ngoài không giao đúng đầu vào;
- năng lực nhóm thay đổi đáng kể;
- kết quả điều tra bác bỏ giả định ban đầu;
- lượng công việc còn lại hoặc thời gian hoàn tất lệch rõ khỏi cơ sở dự báo;
- có sự cố làm thay đổi thứ tự ưu tiên.

Thông báo tốt gồm bốn phần:

1. **Điều gì mới:** dữ kiện nào vừa được xác nhận?
2. **Tác động:** phần nào của dự báo hoặc lời hứa bị ảnh hưởng?
3. **Lựa chọn:** có thể đổi phạm vi, mốc hoặc cách ra mắt thế nào?
4. **Quyết định cần có:** ai quyết, trước khi nào, và mốc cập nhật tiếp theo?

Ví dụ:

> Nhà cung cấp vừa xác nhận môi trường thử chỉ sẵn sàng giữa tuần 2, muộn hơn giả định ban đầu. Dự báo hiện tại cho toàn bộ luồng không còn áp dụng. Nhóm đang kiểm tra khả năng dùng thông báo trong ứng dụng thay cho tích hợp ngoài ở đợt thí điểm. Trước cuối tuần 1, PM và trưởng kỹ thuật sẽ đưa dự báo mới cho hai phương án để người phụ trách kinh doanh chọn cách triển khai chiến dịch.

Nếu đã có cam kết bên ngoài, không chỉ cập nhật một ô trên roadmap rồi coi như xong. Phải xác định ai bị ảnh hưởng, ai được phép thương lượng và thông điệp nào cần được phê duyệt. Lịch sử quyết định giúp giải thích thay đổi, nhưng không thay thế việc thông báo trực tiếp cho người đang dựa vào lời hứa cũ.

## 8. Cách nói để tránh biến thông tin thành lời hứa

| Câu dễ gây hiểu nhầm | Cách nói rõ hơn |
|---|---|
| “Kỹ thuật báo năm ngày, nên thứ Sáu có.” | “Ước lượng phần lập trình là 4–6 ngày-người. Cần xem lịch nguồn lực, kiểm thử và phụ thuộc trước khi dự báo ngày ra mắt.” |
| “Team chắc làm được tuần 4 chứ?” | “Với phạm vi hiện tại, bằng chứng nào cho thấy khả năng xong trước cuối tuần 4? Rủi ro lớn nhất là gì?” |
| “Đã đưa vào sprint thì phải xong.” | “Kế hoạch hiện tại hướng tới kết quả này. Nếu xuất hiện cản trở, nhóm báo sớm và điều chỉnh để bảo vệ mục tiêu đã thống nhất.” |
| “Sales đã hứa rồi, coi như ngày đã chốt.” | “Lời hứa này đã tạo ra ràng buộc cần xử lý. Cần làm rõ phạm vi đã hứa, hậu quả nếu trễ và người có thẩm quyền chọn phương án.” |
| “Chỉ thêm một màn hình thôi.” | “Hành vi mới tác động những phần nào: dữ liệu, API, quyền, đo lường, kiểm thử và hỗ trợ? Cần cập nhật phạm vi trước khi giữ nguyên mốc.” |
| “P90 nên không thể trễ.” | “Theo mô hình và giả định hiện tại vẫn còn khoảng 10% khả năng trễ mốc này; cần quyết định mức rủi ro đó có chấp nhận được không.” |

Không nhất thiết đưa mọi thuật ngữ thống kê cho mọi người nhận. Với người điều hành chiến dịch, câu “mốc này còn rủi ro trễ đáng kể; muốn giảm rủi ro phải chọn phạm vi nhỏ hơn hoặc có phương án cũ” có thể hữu ích hơn một biểu đồ phức tạp. Tuy vậy, đơn giản hóa không được làm mất điều kiện thay đổi ý nghĩa của thông tin.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Ép nhóm đổi ước lượng 3–5 tuần thành 2 tuần vì “kinh doanh cần thế” | Nhầm mong muốn với bằng chứng; nhiều vòng thương lượng chỉ làm con số kém trung thực, không tăng năng lực thực hiện | Giữ nguyên nhận định hiện tại; lập phương án giảm phạm vi có kiểm soát, tháo phụ thuộc, dừng việc khác hoặc đổi cách triển khai. Nếu vẫn chọn mốc 2 tuần, ghi người chấp nhận rủi ro và dự phòng, không sửa số cho khớp mong muốn. |
| Đóng băng dự báo dù nhà cung cấp đã lỡ đầu vào | Sợ bị coi là thiếu nhất quán khiến người ra quyết định dùng thông tin lỗi thời; bỏ lỡ thời gian ứng phó | Ghi ngày cập nhật, giả định bị bác bỏ, tác động và lựa chọn mới; giữ lịch sử dự báo cũ cùng lý do thay đổi, không sửa ngược báo cáo. |
| Báo “đã dùng 80% số ngày nên đã xong 80%” | Đánh đồng nguồn lực đã tiêu với kết quả; phần tích hợp cuối có thể chứa rủi ro lớn nhất nên báo cáo che khuất cản trở phát hành | Đối chiếu kết quả đã qua tiêu chí xong, việc còn lại, độ tuổi hạng mục đang làm và cổng phát hành chưa đạt; cập nhật dự báo từ đó thay vì suy ra từ tiền/ngày đã tiêu. |
| Dùng cùng một ngày cho thử nội bộ, thí điểm và mở toàn bộ | Thiếu đối tượng phát hành và định nghĩa xong; truyền thông có thể công bố rộng khi chỉ vài tài khoản thử sẵn sàng | Ghi riêng từng mốc kèm phạm vi người dùng, tiêu chí chất lượng và người cho phép bật. Ví dụ: “thí điểm trung tâm A” không được đổi thành “toàn bộ trung tâm”. |
| Thưởng phạt cá nhân theo việc đoán đúng từng hạng mục | Ước lượng thành công cụ xét lỗi tạo động cơ tăng số để tự vệ hoặc giảm số để được duyệt; mất dữ liệu trung thực | Rà độ lệch để học về việc bỏ sót, thời gian chờ và thay đổi phạm vi. Gắn trách nhiệm với chất lượng thông tin, quyết định và báo sớm rủi ro, không xếp hạng cá nhân theo độ khớp con số. |
| Bỏ kiểm soát dữ liệu, bảo mật hoặc phục hồi để tuyên bố “đã giao” | Nhầm cắt chất lượng với tối giản; mốc đạt trên báo cáo nhưng người dùng và vận hành gánh thiệt hại | Giữ tiêu chí an toàn thiết yếu làm cổng ra mắt; hoãn hành vi không thiết yếu thay vì bỏ cổng. Với nợ kỹ thuật chấp nhận tạm thời, ghi giới hạn, rủi ro, người duyệt, chủ sở hữu và hạn xử lý; không dùng cách này để hợp thức hóa thiếu an toàn. |

## 9. Biểu mẫu gọn để dùng trong công việc

### Phiếu ước lượng kỹ thuật

```text
Hạng mục/phạm vi:
Vấn đề hoặc hành vi cần hỗ trợ:
Điều kiện được tính là hoàn thành:
Ước lượng và đơn vị:
Những phần đã gồm/chưa gồm:
Giả định, phụ thuộc và phần chưa biết:
Căn cứ nhận định:
Người tham gia và ngày cập nhật:
Điều kiện cần ước lượng lại:
```

### Bản dự báo tiến độ

```text
Phạm vi và đối tượng được phát hành:
Định nghĩa hoàn thành:
Ngày lập dự báo:
Cơ sở: dữ liệu, kịch bản hoặc nhận định được dùng:
Năng lực và công việc khác đã tính đến:
Khoảng/mốc dự báo và cách hiểu mức tin cậy:
Phụ thuộc và giả định quan trọng:
Rủi ro chưa được mô hình phản ánh đủ:
Tín hiệu cập nhật lại và thời điểm xem xét tiếp:
```

### Bản ghi cam kết kinh doanh

```text
Điều được hứa và điều không được hứa:
Bên nhận cam kết:
Giá trị cần bảo vệ và lý do của mốc:
Tiêu chí hoàn thành, phạm vi người dùng và mốc:
Dự báo được dùng khi quyết định:
Đánh đổi/rủi ro được chấp nhận:
Người có thẩm quyền phê duyệt:
Phụ thuộc, người theo dõi và phương án ứng phó:
Hạn ra quyết định tiếp theo:
Người chịu trách nhiệm thông báo nếu thay đổi:
```

Các biểu mẫu không thay thế trao đổi trực tiếp. Chúng giữ lại ngữ cảnh để sau một cuộc họp, người không dự họp vẫn biết đâu là nhận định, đâu là mục tiêu và đâu là lời hứa đã được cho phép.

## Bài thực hành

### Bài thực hành 1: Xác định loại phát biểu

**Đầu vào:** bốn câu sau được trích từ một cuộc họp lập kế hoạch. **Đầu ra:** bảng bốn hàng, mỗi hàng gồm loại phát biểu, lý do phân loại và ít nhất một thông tin cần hỏi thêm trước khi dùng để lập kế hoạch.

1. “Phần xử lý hủy lịch cần khoảng 2–4 ngày-người backend nếu API hiện tại hỗ trợ thao tác hủy.”
2. “Với lượng việc đang có và lịch nghỉ đã biết, nhóm dự kiến hoàn tất trong tuần 6–7.”
3. “Chúng ta muốn khách hàng thí điểm dùng được trước hội thảo.”
4. “Người phụ trách kinh doanh đã phê duyệt: trung tâm A được dùng luồng đặt lịch cơ bản trước cuối tuần 6; đổi lịch vẫn qua hỗ trợ.”

### Bài thực hành 2: Đọc dự báo cho chiến dịch

**Đầu vào:** một dự báo cho luồng đặt lịch đầy đủ ghi xác suất hoàn thành **vào hoặc trước** cuối tuần 3 là 30%, cuối tuần 4 là 70%, cuối tuần 5 là 90%. Tính năng phải sẵn sàng cuối tuần 4 để chiến dịch bắt đầu đầu tuần 5. Nhóm chưa dự báo riêng cho phạm vi bỏ tự đổi lịch. **Đầu ra:** trả lời ba ý dưới đây, kèm phép tính hoặc lý do để người phụ trách chiến dịch không hiểu sai rủi ro.

- Rủi ro không kịp theo dự báo là bao nhiêu?
- Có được nói “trong tuần 5 khả năng hoàn thành là 90%” hay không?
- Nếu hoãn tự đổi lịch, có thể dùng ngay mức 90% cho cuối tuần 4 không? Vì sao?

### Bài thực hành 3: Sửa một thông báo khi có phần chưa biết

**Đầu vào đã xác nhận:** phần lập trình được ước lượng khoảng năm ngày-người; kiểm thử và phát hành chưa được đưa vào ước lượng; đối tác chưa xác nhận ngày có đầu vào; chưa ai phê duyệt lời hứa ra mắt. Có người soạn thông báo:

> Kỹ thuật báo năm ngày nên chắc chắn ra mắt thứ Sáu. Nếu đối tác chậm thì tính sau. Marketing cứ công bố toàn bộ chức năng đi.

**Đầu ra:** một đoạn thông báo không quá 120 từ, tách công sức khỏi mốc, nêu việc cần xác minh, phương án cần chuẩn bị và quyết định cần phê duyệt. Không tự tạo ngày hứa mới thay người có thẩm quyền.

### Bài thực hành 4: Thiết kế cổng quyết định và xử lý ngoại lệ

**Đầu vào:** chiến dịch đặt lịch bắt đầu đầu tuần 5; đến đầu tuần 3 phải khóa nội dung quảng cáo và phát sinh chi phí khó thu hồi. Hợp đồng API phải được xác minh trong tuần 1 để nhóm lập dự báo. Quy trình tiếp nhận cũ vẫn hoạt động. Hủy/đổi có thể qua hỗ trợ, nhưng đội hỗ trợ chưa xác nhận năng lực tiếp nhận. Người phụ trách kinh doanh có quyền chọn luồng chiến dịch; kỹ thuật và kiểm thử cung cấp bằng chứng chất lượng.

**Đầu ra:** bản ghi quyết định gồm bốn phần:

1. Việc cần xác minh trong tuần 1, chủ sở hữu và bằng chứng phải thu được.
2. Thời điểm chốt dùng luồng mới hay cũ trước khi khóa quảng cáo, cùng người quyết định.
3. Ít nhất bốn tiêu chí tối thiểu để bật luồng mới và nhánh xử lý nếu hỗ trợ không đủ năng lực hoặc đối tác chậm.
4. Người nhận cập nhật và giới hạn thông điệp được phép công bố.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài thực hành 1:**

| Câu | Phân loại và lý do | Thông tin cần bổ sung |
|---|---|---|
| 1 | Ước lượng kỹ thuật có điều kiện: dùng đơn vị ngày-người cho một phần công việc, không mô tả ngày lịch | Phần đã gồm/chưa gồm như kiểm thử, căn cứ nhận định và kết quả xác minh API hỗ trợ hủy |
| 2 | Dự báo: nhận định về thời điểm tương lai dựa trên lượng việc và lịch nghỉ | Phạm vi, tiêu chí xong, ngày lập, cơ sở dự báo và mức bất định |
| 3 | Mục tiêu: nói điều mong muốn đạt, chưa có quyết định nhận trách nhiệm giao hàng | Ngày hội thảo, giá trị cần bảo vệ, phạm vi thí điểm và các phương án khả thi |
| 4 | Cam kết có phạm vi và người phê duyệt được nêu: có đối tượng nhận và mốc | Tiêu chí xong, thẩm quyền thực tế, dự báo làm căn cứ, phương án ứng phó và người thông báo thay đổi |

Chỉ cách diễn đạt không đủ để xác nhận cam kết hợp lệ: phải kiểm tra quyền phê duyệt và hồ sơ quyết định, vì người nói có thể gán nhãn sai.

**Bài thực hành 2:** Rủi ro không kịp cuối tuần 4 là `100% - 70% = 30%` theo dự báo. Không được nói riêng trong tuần 5 có xác suất 90%: 90% là tích lũy đến hết tuần 5; phần sau cuối tuần 4 đến cuối tuần 5 là `90% - 70% = 20%`. Hoãn tự đổi lịch làm đổi phạm vi và phụ thuộc nên phải dự báo lại, không có căn cứ chuyển ngay mức 90% sang cuối tuần 4.

**Bài thực hành 3:** Một bản sửa có thể là: “Phần lập trình được ước lượng khoảng năm ngày-người, chưa gồm kiểm thử/phát hành nên chưa đủ cơ sở xác nhận ra mắt thứ Sáu. Nhóm cần xác minh đầu vào đối tác và lịch hoàn tất tích hợp, kiểm thử. PM cùng kỹ thuật cần đưa dự báo cho phạm vi khả thi và phương án dùng quy trình cũ nếu chưa sẵn sàng. Trước khi công bố, người phụ trách chiến dịch cần phê duyệt phạm vi, rủi ro và thông điệp; hiện chưa có lời hứa được duyệt về toàn bộ chức năng.” Đoạn này giữ đúng dữ kiện, không biến công sức thành ngày lịch và không tự quyết thay bên có thẩm quyền.

**Bài thực hành 4:**

1. Trong tuần 1, trưởng kỹ thuật xác minh hợp đồng API bằng một luồng tích hợp tối thiểu, ghi khả năng tạo/xác nhận lịch và giới hạn lỗi; PM cùng vận hành xác nhận khối lượng hủy/đổi mà hỗ trợ tiếp nhận được. Đây là hai đầu vào có thể làm đổi tính khả thi của lát cắt tối thiểu.
2. Chọn cuối tuần 2 làm điểm chốt dùng luồng mới hay cũ do người phụ trách kinh doanh quyết định, trước khi khóa quảng cáo đầu tuần 3. Nếu quy trình duyệt cần thêm thời gian, phải đưa điểm chốt sớm hơn; không đợi đầu tuần 5 mới xử lý.
3. Chỉ bật luồng mới khi không cấp trùng chỗ, xác nhận khớp lịch đã ghi, xử lý được lỗi chưa rõ kết quả, đo lường được luồng, có hỗ trợ đã xác nhận năng lực và có cách tắt/chuyển về quy trình cũ. Nếu đối tác chậm làm mất cơ sở dự báo hoặc hỗ trợ không đáp ứng, đưa phương án thay thế để thẩm định; nếu chưa đạt cổng lúc chốt, dùng quy trình cũ, không hứa phạm vi tối thiểu chắc chắn kịp.
4. PM cập nhật người quyết định chiến dịch, kỹ thuật, kiểm thử, hỗ trợ/vận hành và người phụ trách truyền thông cho trung tâm thí điểm. Thông điệp bên ngoài phải được duyệt, nêu đúng luồng đã chọn; không quảng bá tự đổi lịch khi chỉ có hỗ trợ thủ công. Nhờ vậy người nhận không chi tiền theo một năng lực chưa sẵn sàng.

</details>

## Câu hỏi tự kiểm tra

1. Một ước lượng “4–6 ngày-người” khác “xong trong 4–6 ngày làm việc theo lịch” ở điểm nào?
2. Tại sao mục tiêu kinh doanh rất quan trọng vẫn không thể được dùng như bằng chứng về khả năng hoàn thành?
3. P90 có bảo đảm không trễ không? Điều gì phải được nêu kèm để người nhận diễn giải được?
4. Khi một bên ngoài lỡ mốc cung cấp đầu vào, vì sao không nên giữ nguyên dự báo chỉ để nhất quán với báo cáo cũ?
5. Người phê duyệt cam kết và người cung cấp ước lượng có nhất thiết là một người không? Trách nhiệm của mỗi vai trò là gì?
6. Cam kết ra mắt một tính năng có đồng nghĩa cam kết tăng chuyển đổi không? Vì sao cần giữ hai loại phát biểu riêng?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Ngày-người đo công sức; ngày làm việc theo lịch đo thời gian trôi qua.** Thời gian lịch còn chịu ảnh hưởng của năng lực khả dụng, thứ tự công việc và thời gian chờ; do đó không tự chia công sức cho số người rồi coi là ngày phát hành.
2. **Tầm quan trọng giải thích lý do chọn đánh đổi, không chứng minh năng lực giao hàng.** Nếu mốc cố định, phải tìm phạm vi/cách làm khả thi hoặc phương án dự phòng và xem bằng chứng, không ép nhận định kỹ thuật bằng ngày mong muốn.
3. **Không.** P90 là thời điểm có khả năng hoàn thành tích lũy khoảng 90% theo mô hình/nhận định được dùng. Cần nêu phạm vi, định nghĩa xong, ngày cập nhật, cơ sở và giả định; còn rủi ro trễ và rủi ro mô hình bỏ sót.
4. **Vì giả định tạo nên dự báo có thể đã mất hiệu lực.** Giữ nguyên sẽ khiến doanh nghiệp quyết định trên thông tin cũ; cần nêu phần bị ảnh hưởng, cập nhật bằng chứng và lựa chọn, đồng thời lưu lịch sử thay vì sửa ngược quá khứ.
5. **Không nhất thiết.** Người trực tiếp làm cung cấp nhận định kỹ thuật cùng bất định; người có thẩm quyền kinh doanh chọn và chịu trách nhiệm cho đánh đổi/lời hứa. PM giúp giữ rõ phạm vi, phương án và quá trình quyết định; không chuyển rủi ro kinh doanh sang kỹ thuật chỉ bằng yêu cầu “cam kết”.
6. **Không.** Bàn giao tính năng là cung cấp một năng lực có thể nghiệm thu; tăng chuyển đổi là giả thuyết tác động còn phụ thuộc hành vi người dùng, phân phối và thị trường. Cần đo để kiểm chứng mục tiêu tác động thay vì báo rằng cứ giao tính năng là bảo đảm kết quả kinh doanh.

</details>

## Checklist nghiệm thu

- [ ] Mỗi phát biểu trong kế hoạch đã được gắn đúng nhãn: ước lượng, dự báo, mục tiêu hay cam kết; không dùng lẫn một con số giữa các lớp.
- [ ] Ước lượng ghi rõ phạm vi, đơn vị công sức, phần đã gồm/chưa gồm, giả định và phần cần điều tra.
- [ ] Dự báo có ngày cập nhật, phạm vi người dùng và định nghĩa hoàn thành gồm tích hợp, kiểm thử, phát hành cần thiết.
- [ ] Cơ sở dự báo phản ánh năng lực, công việc đang làm, lịch nghỉ và thời gian chờ; không cộng dự phòng trùng mà không có lý do.
- [ ] Khoảng hoặc xác suất được giải thích đúng; không gắn nhãn P90 khi chưa có căn cứ và không coi P90 là bảo đảm.
- [ ] Mốc thử nội bộ, thí điểm và phát hành rộng được phân biệt; bên nhận biết mốc nào được phép truyền thông.
- [ ] Cam kết ghi người phê duyệt có thẩm quyền, bên nhận, phạm vi được hứa và những năng lực chưa được hứa.
- [ ] Các phương án giữ mốc, đổi phạm vi hoặc dùng quy trình dự phòng nêu rõ giá trị, rủi ro và hệ quả vận hành.
- [ ] Phụ thuộc quan trọng có chủ sở hữu, hạn xác minh, tín hiệu cập nhật và điểm quyết định trước chi phí khó đảo ngược.
- [ ] Tiêu chí ra mắt bảo vệ tính đúng đắn, dữ liệu và khả năng phục hồi; có nhánh xử lý khi đối tác chậm hoặc hỗ trợ không đủ năng lực.
- [ ] Khi dữ kiện thay đổi, hồ sơ giữ lịch sử và nêu tác động, lựa chọn, người cần quyết định, hạn phản hồi cùng đầu mối thông báo bên bị ảnh hưởng.
- [ ] Mục tiêu tác động kinh doanh có cách đo kiểm chứng riêng; không được trình bày như kết quả chắc chắn chỉ nhờ bàn giao tính năng.

## Kết luận

Ước lượng kỹ thuật mô tả công việc. Dự báo tiến độ kết hợp công việc với dữ liệu và điều kiện thực hiện để mô tả khả năng hoàn thành. Cam kết kinh doanh là quyết định chọn lời hứa, phạm vi và mức rủi ro mà doanh nghiệp chịu trách nhiệm.

Người làm sản phẩm phối hợp tốt khi không ép ba lớp này thành một ngày duy nhất: làm rõ vấn đề và giá trị, giữ minh bạch các giả định, tạo phương án đánh đổi, xác định người quyết định và cập nhật sớm khi bằng chứng thay đổi. Nhờ đó, nhóm vừa có trách nhiệm với mục tiêu kinh doanh vừa bảo vệ khả năng học hỏi và chất lượng trải nghiệm người dùng.

## Tài liệu tham khảo

1. [The Scrum Guide — Ken Schwaber và Jeff Sutherland](https://scrumguides.org/scrum-guide.html). Tra cứu các phần về Sprint Planning, Sprint Goal, Definition of Done và các cam kết gắn với hiện vật Scrum; phân biệt mục tiêu/tiêu chuẩn minh bạch này với một lời hứa thương mại về ngày giao đủ phạm vi.
2. [The Kanban Guide](https://kanbanguides.org/). Tra cứu Service Level Expectation và các chỉ số dòng công việc như throughput, cycle time, work item age để xem cách kết hợp thời gian với xác suất và dữ liệu thực hiện khi dự báo; không coi kỳ vọng dịch vụ là bảo đảm vô điều kiện.
3. [U.S. Government Accountability Office — Schedule Assessment Guide, GAO-16-89G](https://www.gao.gov/products/gao-16-89g). Tra cứu thực hành về quan hệ phụ thuộc, nguồn lực, phân tích rủi ro lịch trình và cập nhật lịch theo tiến độ thực tế; dùng để rà cơ sở của dự báo trước khi ra quyết định về mốc.
