# Lập kế hoạch nguyên mẫu, bản chơi thử và bản đại diện chất lượng

> **Trọng tâm bài học:** chọn loại bản dựng, phạm vi và bằng chứng phù hợp với quyết định mà nhóm cần đưa ra. **Nguyên tắc cốt lõi:** một mốc chỉ đạt khi điều kiện nghiệm thu đã được kiểm chứng trong phạm vi đã chốt; hết thời gian, có nhiều tính năng hoặc có hình ảnh đẹp đều không thay thế được bằng chứng đó.

## Mục tiêu học tập

- Chọn loại bản dựng phù hợp với một rủi ro thiết kế, kỹ thuật hoặc sản xuất cụ thể.
- Viết mốc phát triển có phạm vi, điều kiện đầu vào, bằng chứng đầu ra và tiêu chí quyết định.
- Sắp xếp công việc theo phụ thuộc, năng lực thực hiện và khoảng dự phòng thay vì chỉ theo danh sách tính năng.
- Thiết kế một đợt chơi thử nhỏ có câu hỏi quan sát rõ ràng và kết luận đúng giới hạn dữ liệu.
- Điều chỉnh hoặc dừng kế hoạch khi một gate chưa đạt, không tự coi việc hết thời gian là hoàn thành.

Một ý tưởng game có thể thất bại vì cơ chế không tạo ra quyết định thú vị, vì người chơi không hiểu phản hồi, hoặc vì đội ngũ không thể sản xuất nội dung với chất lượng và chi phí chấp nhận được. Ba vấn đề này cần những bằng chứng khác nhau. Nếu chỉ lập một danh sách tính năng rồi chia đều theo tuần, nhóm có thể hoàn thành nhiều việc nhưng vẫn chưa biết có nên tiếp tục dự án hay không.

Bài học này hướng dẫn lập kế hoạch cho **nguyên mẫu**, **bản dùng để chơi thử** và **bản đại diện chất lượng** bằng câu hỏi cần trả lời, phạm vi có thể chơi, cách thu thập bằng chứng và điều kiện chuyển mốc. Đầu ra của bài là một hồ sơ kế hoạch đủ rõ để người khác biết phải xây gì, thử gì và quyết định gì khi kết quả không như dự kiến.

## 1. Lập kế hoạch để giảm bất định

### Từ yêu cầu tính năng đến câu hỏi có thể kiểm chứng

Xét yêu cầu: “Làm nhân vật, ba màn chơi, âm thanh và giao diện trong hai tuần”. Yêu cầu này mô tả hoạt động nhưng chưa nói ba màn chơi sẽ giúp nhóm biết điều gì. Nếu cơ chế điều khiển không phù hợp, thêm hai màn chỉ làm tăng lượng nội dung cần sửa.

Một kế hoạch tốt hơn bắt đầu bằng các câu hỏi:

| Điều chưa biết | Bằng chứng cần có | Thử nghiệm nhỏ có thể thực hiện |
| :--- | :--- | :--- |
| Người chơi có phân biệt được đi chậm và đi nhanh không? | Hành vi chọn tốc độ trong cùng một tình huống | Một đường đi với hai kiểu chướng ngại, hình khối thay thế |
| Phản hồi mất năng lượng có dễ hiểu không? | Người mới giải thích đúng nguyên nhân và đổi hành động phù hợp | Một bản chơi được có thanh năng lượng, chữ và âm báo |
| Bộ điều khiển có hoạt động trên thiết bị đích không? | Chạy bản xuất và ghi lại lỗi đầu vào trên thiết bị đó | Một cảnh tối thiểu chỉ có nhận đầu vào và phản hồi |
| Nhóm có làm được một phòng với chất lượng dự định không? | Phòng hoàn chỉnh và số công thực tế qua các khâu | Một đoạn chơi ngắn có hình ảnh, âm thanh, UI và kiểm tra hiệu năng |

**Đơn vị lập kế hoạch hữu ích là một quyết định cần bằng chứng**, không phải một số lượng asset cố định. Tính năng vẫn cần được quản lý, nhưng phải gắn với mục đích của mốc.

### Ba nhóm rủi ro thường gặp

1. **Rủi ro thiết kế:** cơ chế có dễ học, tạo lựa chọn và phục vụ trải nghiệm mong muốn không?
2. **Rủi ro kỹ thuật:** vòng lặp cập nhật, vật lý, đầu vào, lưu trạng thái hoặc kết nối có hoạt động trong điều kiện đích không?
3. **Rủi ro sản xuất:** nhóm có thể lặp lại việc làm nội dung đạt chất lượng với thời gian và công cụ hiện có không?

Một bản dựng có thể cung cấp bằng chứng cho nhiều nhóm rủi ro. Tuy nhiên, nếu cố trả lời mọi câu hỏi cùng lúc, việc phân tích nguyên nhân thường khó hơn. Khi đang kiểm tra độ rõ của phản hồi, thay cả luật năng lượng, camera và tốc độ nhân vật trong cùng lượt sẽ làm kết quả khó diễn giải.

## 2. Ba loại đầu ra và cách dùng đúng

Các studio có thể dùng tên mốc khác nhau. Trong bài này, nhóm thống nhất nghĩa và tiêu chí ngay trong kế hoạch, thay vì coi một nhãn là chuẩn chất lượng chung cho toàn ngành.

### Nguyên mẫu: trả lời một câu hỏi với chi phí giới hạn

Nguyên mẫu là phương tiện kiểm chứng. Nó có thể là luật chơi trên giấy, một cảnh dùng hình khối, hoặc một lát kỹ thuật chạy trên thiết bị thật.

Ví dụ, muốn biết người chơi có chủ động chọn đường ngắn nhưng tốn năng lượng hay không, nhóm chỉ cần hai đường và quy tắc tiêu hao đủ rõ. Chưa cần cửa hàng, hồ sơ tài khoản hoặc bộ animation hoàn chỉnh.

Một nguyên mẫu cần có:

- Câu hỏi chính và giả thuyết đang được kiểm tra.
- Tình huống mà người chơi có thể tác động và nhận thấy hệ quả.
- Những phần được mô phỏng, thay thế hoặc cố ý bỏ qua.
- Thời hạn thử và điều kiện tiếp tục, thay đổi hoặc dừng.

**Tính dùng một lần là lựa chọn hợp lệ.** Mã ghép nhanh để kiểm chứng một ý tưởng không tự động trở thành nền sản xuất. Sau thử nghiệm, nhóm quyết định giữ thiết kế, giữ một phần triển khai hay bỏ cả bản dựng. Nếu muốn giữ mã, phải dành công cho việc đáp ứng yêu cầu bảo trì và tích hợp.

### Bản chơi thử: bản dựng gắn với một hoạt động quan sát

“Bản chơi thử” trong kế hoạch này là bản được đóng gói để người thử thực hiện nhiệm vụ xác định. Chơi thử có thể diễn ra với nguyên mẫu rất sớm, một phần sản phẩm đã hoàn thiện hoặc bản gần phát hành. Nó không nhất thiết là một giai đoạn nằm cố định giữa prototype và vertical slice.

Ngoài khả năng chơi, bản dùng trong một đợt thử cần:

- Mã phiên bản để biết người thử đang dùng bản nào.
- Cách bắt đầu, chơi lại và kết thúc phiên.
- Thiết bị, cấu hình và phương thức nhập liệu được kiểm tra.
- Hướng dẫn cho người điều phối, bao gồm khi nào được hỗ trợ.
- Phiếu ghi nhận lỗi, hành vi và câu hỏi sau phiên.
- Danh sách lỗi đã biết, để phân biệt giới hạn phép thử với kết quả mới.

Một người không mở được bản dựng là bằng chứng về khâu phân phối hoặc tương thích. Không được ghi người đó thành “không thích gameplay” khi họ chưa được chơi.

### Bản đại diện chất lượng: một đoạn chơi đủ sâu

**Bản đại diện chất lượng**, thường gọi là *vertical slice*, chọn một phần nhỏ nhưng đại diện cho trải nghiệm và quy trình sản xuất dự kiến. Phần đó cần kết hợp những thành phần có ý nghĩa đối với dự án: luật chơi, điều khiển, màn chơi, hình ảnh, âm thanh, giao diện, trạng thái bắt đầu/kết thúc và chất lượng vận hành trên cấu hình đã chọn.

Mục đích không chỉ là có một màn đẹp. Nhóm còn cần biết:

- Để hoàn thành màn này, những vai trò nào phải phối hợp và bàn giao gì?
- Asset có đi qua đúng quy trình nhập, cấu hình, tích hợp và kiểm tra không?
- Có bao nhiêu công việc làm lại, và vì sao?
- Phần nào có thể tái sử dụng cho màn sau, phần nào phải làm mới?
- Đoạn được chọn có thực sự đại diện cho các rủi ro của phần còn lại không?

Nếu game dự định dựa vào nhiều người chơi trực tuyến nhưng slice chỉ có video giả lập hai người, bản đó chưa cung cấp bằng chứng về đồng bộ, mất kết nối hay tải máy chủ. Video có thể minh họa ý tưởng, nhưng không thay được phép thử kỹ thuật tương ứng.

### So sánh bằng quyết định cần đưa ra

| Loại đầu ra | Câu hỏi điển hình | Mức hoàn thiện cần thiết | Không được suy ra chỉ từ đầu ra này |
| :--- | :--- | :--- | :--- |
| Nguyên mẫu cơ chế | Cơ chế có tạo hành vi mong muốn không? | Đủ để hành động và quan sát hệ quả | Toàn bộ game có thể phát hành |
| Bản cho một đợt chơi thử | Nhóm người thử thực hiện nhiệm vụ và hiểu phản hồi ra sao? | Ổn định, dễ phân phối và có thể ghi nhận kết quả của phép thử | Mọi nhóm người chơi đều sẽ phản ứng giống nhau |
| Vertical slice | Có thể làm một đoạn chơi tiêu biểu ở chất lượng dự kiến không? | Tích hợp sâu trong phạm vi đã chọn | Chi phí mọi màn còn lại bằng đúng màn mẫu |

## 3. Viết một mốc phát triển có thể nghiệm thu

Một **mốc** là điểm nhóm có đủ thông tin để đưa ra quyết định. **Gate** là điều kiện cần kiểm tra tại điểm đó. Hạn lịch và gate phải được ghi riêng: đến ngày hẹn nhưng thiếu bằng chứng thì mốc đang trễ hoặc chưa đạt, không phải tự động hoàn thành.

### Phiếu mốc tối thiểu

| Trường | Cần viết rõ |
| :--- | :--- |
| Câu hỏi / quyết định | Sau mốc này, nhóm sẽ quyết định điều gì? |
| Phạm vi bắt buộc | Phần có thể chơi hoặc phần kỹ thuật nào phải hiện diện? |
| Phần không làm | Những gì bị loại khỏi mốc để tránh âm thầm mở rộng |
| Điều kiện đầu vào | Quyết định, tài nguyên, thiết bị hay bản dựng nào phải có trước? |
| Người chịu trách nhiệm | Ai tổng hợp bằng chứng và ai có quyền chốt quyết định? |
| Giới hạn thời gian và công | Bao nhiêu ngày lịch, bao nhiêu công thực hiện? |
| Tiêu chí kiểm tra | Hành vi, tình huống và điều kiện đạt/không đạt cụ thể |
| Bằng chứng | Bản dựng, báo cáo, dấu vết lỗi, số đo hoặc biên bản quan sát |
| Nhánh không đạt | Thu hẹp, làm lại phép thử, đổi phương án hay dừng? |

Tránh ghi “hoàn thiện gameplay 80%”. Tỷ lệ này không có nghĩa nếu mẫu số chưa rõ. Có thể thay bằng:

> Bản `P-02` cho phép bắt đầu một phiên, đi qua hai tuyến đường, tiêu hao và hồi năng lượng theo cùng bộ luật; tới kết quả rồi có thể chơi lại. Năm người mới thực hiện cùng một nhiệm vụ; ghi riêng ai cần trợ giúp và lý do. Nhóm chỉ đánh giá khả năng đọc phản hồi năng lượng trong tình huống này.

### Tách tiêu chí vận hành khỏi tiêu chí học được

Một phiên chơi thử có hai câu hỏi khác nhau:

1. **Phép thử có diễn ra hợp lệ không?** Bản đúng phiên bản, thiết bị đúng cấu hình, không có lỗi chặn quan sát chính.
2. **Kết quả có ủng hộ giả thuyết không?** Người thử có nhận ra thông tin và thay đổi hành động theo dự kiến không?

Nếu ba phiên bị crash trước khi chạm cơ chế năng lượng, nhóm có vấn đề vận hành và thiếu dữ liệu. Không được thay cả ba phiên bằng kết luận “người chơi không quan tâm đến quản lý năng lượng”.

## 4. Sắp công việc theo phụ thuộc và năng lực

### Tạo vòng chơi đầu-cuối sớm

Trình tự “làm hết mỹ thuật, rồi hết code, cuối cùng mới ghép” dễ khiến mâu thuẫn xuất hiện quá muộn. Với một nguyên mẫu nhỏ, nên có vòng đầu-cuối sớm:

1. Mở bản dựng.
2. Nhận đầu vào.
3. Thay đổi trạng thái theo luật.
4. Hiển thị phản hồi.
5. Đi tới kết quả.
6. Bắt đầu lại.

Vòng này có thể dùng hình khối và âm báo đơn giản. Khi thay dần asset, nhóm vẫn có một phần có thể chơi để kiểm tra tác động của thay đổi.

### Phụ thuộc cần thể hiện trong kế hoạch

- Bố trí vật cản phụ thuộc vào kích thước và đặc tính di chuyển của nhân vật.
- Animation nhặt vật phẩm phụ thuộc vào sự kiện luật đã xác nhận, không được tự quyết định cấp vật phẩm.
- Phản hồi âm thanh phụ thuộc vào việc xác định sự kiện nào cần truyền thông tin.
- Chơi thử từ xa phụ thuộc vào bản xuất có thể mở trên máy người thử.
- Đánh giá hiệu năng phụ thuộc vào cấu hình đích và cảnh thử đại diện.

Nếu công việc B cần kết quả A, ghi quan hệ đó và tiêu chí bàn giao. “Hai người cùng làm” không làm mất phụ thuộc.

```mermaid
flowchart TD
    A["Chọn câu hỏi rủi ro"] --> B["Chốt phạm vi và tiêu chí"]
    B --> C["Dựng vòng chơi tối thiểu"]
    C --> D["Xuất bản thử và kiểm tra mở"]
    D --> E["Quan sát phiên chơi thử"]
    E --> F{"Bằng chứng đủ và hợp lệ?"}
    F -->|"Chưa đủ"| G["Sửa phép thử hoặc lỗi chặn"]
    G --> D
    F -->|"Đủ"| H{"Có nên đầu tư tiếp?"}
    H -->|"Có"| I["Tích hợp đoạn đại diện chất lượng"]
    H -->|"Đổi hướng hoặc dừng"| J["Ghi quyết định và giới hạn kết luận"]
    I --> K["Đo công thực tế và kiểm tra gate"]
    K --> J
```

### Công thực hiện khác thời gian lịch

Một tác vụ cần một ngày công nhưng chờ thiết bị hai ngày có thể chiếm ba ngày lịch. Hai tác vụ mỗi tác vụ một ngày công có thể chạy song song nếu có người và đầu vào phù hợp; cùng giao cho một người thì không thể tự rút còn một ngày.

Khi tính sức chứa:

- Ghi thời gian có thể làm thật, không dùng mọi giờ trong lịch làm thời gian sản xuất.
- Tách công tích hợp, kiểm tra, đóng gói và đọc kết quả khỏi công làm tính năng.
- Kiểm tra tải theo vai trò. Tổng công còn trống không có nghĩa người đang giữ nút thắt có thời gian.
- Giữ phần dự phòng không gắn sẵn với một tính năng “tiện thể làm thêm”.

Ước lượng ban đầu là giả định. Sau nguyên mẫu và slice, cập nhật nó bằng công đã ghi nhận. Không lấy một phòng dễ nhất nhân lên cho toàn bộ game nếu các phòng sau cần cơ chế, asset hoặc hệ thống khác.

## 5. Sản phẩm mẫu: kế hoạch game 2D “Đảo Tín Hiệu”

### 5.1. Bối cảnh và giới hạn

Đây là **tình huống học tập giả định**, không phải kế hoạch đã thực hiện hay số đo từ một dự án thật.

Một người phát triển muốn kiểm tra game 2D góc nhìn từ trên xuống. Người chơi di chuyển tới cột phát tín hiệu; đi nhanh tiêu hao năng lượng, đi chậm hồi năng lượng. Mục tiêu trải nghiệm là cân nhắc giữa đường ngắn khó quản lý năng lượng và đường dài an toàn hơn.

Phạm vi cam kết cho lượt kế hoạch này:

- Một bản chạy độc lập trên một cấu hình Windows do người phát triển ghi cụ thể trước khi thử.
- Một phòng có hai tuyến đường và một đích đến.
- Một người chơi; không tài khoản, mạng, mua bán hoặc lưu đám mây.
- Có mở phiên, chơi, kết quả và chơi lại.
- Màu không phải tín hiệu duy nhất của năng lượng: có chữ hoặc biểu tượng rõ nghĩa.
- Bản prototype dùng asset thay thế. Slice chỉ nâng chất lượng một phòng, không thêm số lượng màn.

Năng lực giả định: **12 ngày làm việc**, mỗi ngày tính là một ngày công của cùng người. Chỉ cam kết trước **10 ngày công**, giữ **2 ngày dự phòng**. Năm người thử là nhóm quan sát nhỏ trong kịch bản; thời gian liên hệ và xác nhận lịch nằm trong công chuẩn bị đợt thử. Nếu không có người thử đúng lúc, kế hoạch phải được điều chỉnh chứ không ghi khống kết quả.

### 5.2. Ba mốc và gate

| Mốc | Câu hỏi chính | Đầu ra bắt buộc | Gate đề xuất cho bài tập |
| :--- | :--- | :--- | :--- |
| M1: Prototype cơ chế | Hai cách di chuyển có tạo ra đánh đổi có thể nhận thấy không? | Một phòng hình khối; luật tiêu hao/hồi; đầu-cuối và chơi lại; dấu vết kiểm tra luật | Đổi cách đi phải làm thay đổi năng lượng đúng đặc tả; không âm/vượt mức; có ít nhất hai phương án tới đích; có thể xuất và mở ngoài editor |
| M2: Bản thử P-02 | Người mới hiểu năng lượng và liên hệ nó với hành động không? | Bản có mã; hướng dẫn thử; năm phiếu quan sát; danh sách vấn đề; quyết định sau thử | Cả năm phiên mở được và tới được tình huống cần quan sát; ít nhất bốn người mô tả đúng quan hệ tốc độ–năng lượng mà không được giải thích trước |
| M3: Slice S-01 | Một phòng có thể đạt chất lượng tích hợp đã chốt không? | Phòng với asset, UI, âm thanh; tiêu chí đạt; ghi công; kết quả kiểm tra trên cấu hình đích | Hoàn tất luồng đầu-cuối, các ca biên và điều kiện chất lượng đã ghi; mọi lỗi chặn trong phạm vi được xử lý; có bằng chứng cho từng tiêu chí |

Ngưỡng “bốn trong năm” là **quy tắc quyết định nội bộ của tình huống**, không phải tiêu chuẩn thống kê hay bằng chứng về mọi người chơi. Nếu một người không mở được game, điều kiện đủ năm phiên hợp lệ chưa đạt. Cần sửa lỗi hoặc tổ chức phiên bổ sung phù hợp, ghi rõ thay đổi mẫu.

Với M3, người phát triển cần chốt trước cách đo cụ thể. Ví dụ nội bộ có thể chọn mốc xử lý khung hình không vượt 33 ms ở phân vị 95 trong lượt chạy theo kịch bản 120 giây, với độ phân giải, cấu hình và chế độ đo được ghi đầy đủ. Đây là **ngưỡng minh họa**, không bảo đảm mọi khung hình đạt 30 FPS, không thay cho kiểm tra giật khung hay thời gian phản hồi. Máy khác hoặc cảnh khác cần phép đo khác.

### 5.3. Bảng công việc và thời hạn thử

| Ngày dự kiến | Công việc chính | Công cam kết | Phụ thuộc và điểm kiểm tra |
| :--- | :--- | :--- | :--- |
| 1 | Chốt luật, phiếu mốc và kiểm tra xuất một cảnh tối thiểu | 1 ngày | Ghi cấu hình đích; thử mở bản xuất ngay |
| 2–3 | Dựng prototype một phòng, hai tuyến và vòng đầu-cuối | 2 ngày | Dựa trên luật ngày 1; cuối ngày 3 kiểm tra M1 |
| 4 | Chuẩn bị và thực hiện năm phiên quan sát nhỏ | 1 ngày | M1 đạt, người thử đã xác nhận, cùng một build |
| 5 | Phân tích, sửa một vấn đề ưu tiên và thử lại phần bị ảnh hưởng | 1 ngày | Chốt kết luận M2 sau bằng chứng bổ sung nếu cần |
| 6–8 | Tích hợp một phòng đại diện: asset, âm thanh và giao diện | 3 ngày | Chỉ bắt đầu khi M2 cho phép đầu tư tiếp |
| 9–10 | Kiểm tra tích hợp, ca biên, bản xuất và hồ sơ M3 | 2 ngày | Không thêm tính năng; đo theo kịch bản đã chốt |
| 11–12 | Dự phòng cho sự cố đã xác định | 2 ngày chưa gắn việc | Không dùng để hứa thêm màn chơi |

Tổng công cam kết là `1 + 2 + 1 + 1 + 3 + 2 = 10` ngày. Với một người, 10 ngày công này không thể xếp thành năm ngày lịch bằng cách đánh dấu các dòng “song song”. Ngày 11–12 còn giúp chịu một phần chênh lệch, nhưng không làm một rủi ro không giới hạn trở thành chấp nhận được.

Ngày 5 không mặc định bảo đảm sửa xong mọi vấn đề M2. Nếu cần làm lại cơ chế, phải lập lại phần lịch sau đó. Giữ nguyên bảng ngày 6–10 trong khi gate chưa đạt sẽ tạo ra một lịch không có cơ sở.

### 5.4. Đặc tả luật đủ để đánh giá prototype

Trong ví dụ này, người phát triển chốt quy ước nội bộ trước khi xây:

| Thành phần | Quy ước |
| :--- | :--- |
| Năng lượng đầu phiên và tối đa | 100 đơn vị |
| Đi nhanh khi đủ năng lượng | Tốc độ 4 đơn vị không gian/giây, tiêu hao 20 năng lượng/giây |
| Đi chậm | Tốc độ 2 đơn vị không gian/giây, hồi 10 năng lượng/giây |
| Đứng yên | Hồi 10 năng lượng/giây |
| Hết năng lượng | Không tiếp tục đi nhanh; phản hồi bằng biểu tượng và thông báo ngắn |
| Chạm đích | Chuyển kết quả thắng; dừng nhận lệnh di chuyển của phiên cũ |
| Bắt đầu lại | Về vị trí đầu, năng lượng 100, xóa trạng thái kết quả và thông báo cũ |

Các con số phục vụ phép thử của bài, chưa phải thiết kế cân bằng đã kiểm chứng. Đặc tả này cũng chưa hướng dẫn hiện thực vật lý hay tích phân chuyển động. Khi viết mã, nhóm cần định nghĩa cách xử lý bước cập nhật cắt qua thời điểm hết năng lượng để kết quả không phụ thuộc tùy tiện vào tốc độ khung hình.

Hai tuyến đường chưa tự bảo đảm có đánh đổi. Nếu đi nhanh trên đường ngắn luôn tốt hơn mà không có hệ quả đáng cân nhắc, prototype phải ghi nhận cơ chế chưa tạo lựa chọn có ý nghĩa. Người phát triển cần quan sát việc chọn đường và lý do chọn, rồi sửa tình huống hoặc đổi giả thuyết trước khi đầu tư tiếp. Những kiểm tra luật của M1 chỉ xác nhận bản thử vận hành đủ để khảo sát câu hỏi này, không chứng minh game đã thú vị.

Các ca kiểm tra M1 gồm: bắt đầu với 100; đi nhanh tới gần hết; đi chậm hồi lên nhưng không vượt 100; ngừng đi nhanh khi hết; tới đích; nhấn di chuyển sau kết quả; chơi lại và xác nhận phiên mới sạch. Vì có các ca này, nhóm không dùng cảm giác “chạy có vẻ ổn” thay cho bằng chứng về luật.

### 5.5. Kịch bản chơi thử và biểu mẫu ghi nhận

Lời mở đầu trung tính:

> Đây là bản thử một phòng. Bạn hãy tìm cách đưa nhân vật tới cột phát tín hiệu. Bạn có thể nói ra điều mình đang nghĩ. Nếu gặp vấn đề khiến không thể tiếp tục, hãy cho người điều phối biết.

Không nói trước “đi nhanh sẽ mất năng lượng, bạn nên đi chậm để hồi”, vì khả năng tự nhận ra quan hệ ấy chính là điều cần quan sát. Người điều phối vẫn có thể hỗ trợ khi có lỗi chặn hoặc người thử muốn dừng; phải ghi thời điểm và nội dung hỗ trợ, không tính hành vi sau giải thích như khám phá độc lập.

| Trường ghi nhận | Ví dụ định dạng, không phải kết quả thật |
| :--- | :--- |
| Phiên | T01; build P-02; cấu hình PC-A; bàn phím |
| Mở bản | Mở được / lỗi cùng mã hoặc bước tái hiện |
| Đường đi đã chọn | Tuyến ngắn, tuyến dài, đổi tuyến ở đâu |
| Phản ứng khi năng lượng thấp | Dừng, giảm tốc, tiếp tục giữ nút hoặc hỏi hỗ trợ |
| Lời giải thích sau thử | Ghi sát câu người thử nói; tách khỏi diễn giải của người quan sát |
| Hỗ trợ | Chưa hỗ trợ / thời điểm / đã nói hoặc làm gì |
| Lỗi quan sát | Bước tái hiện, kết quả mong đợi, kết quả thực tế |
| Kết luận có thể dùng | Phiên hợp lệ cho câu hỏi chính hay bị chặn |

Nếu cần lưu ghi hình hoặc dữ liệu nhận diện, phải thông báo và xin sự đồng ý phù hợp trước khi thu. Với bài tập nhỏ, có thể chỉ dùng mã phiên và ghi chú hành vi cần thiết. Không cần đưa email hay tên thật của người thử vào báo cáo gameplay.

### 5.6. Dấu vết quyết định từ đầu đến cuối

Để minh họa cách đọc kết quả, **giả sử** năm phiên P-02 đều hợp lệ, nhưng chỉ ba người giải thích đúng quan hệ tốc độ–năng lượng. Hai người còn lại tưởng thanh năng lượng là thời gian còn lại của màn.

1. **M2 chưa đạt.** Tỷ lệ theo mẫu là `3/5 = 60%`, thấp hơn điều kiện nội bộ `4/5`. Không ghi “game thất bại” hay “người chơi nói chung không hiểu”; phép thử mới chỉ cho thấy vấn đề trong nhóm và tình huống này.
2. Ghi vấn đề: nhãn thanh không nói rõ ý nghĩa; khi giữ nút đi nhanh, thay đổi trạng thái chưa có phản hồi đủ dễ thấy. Đây là **giả thuyết nguyên nhân**, không phải kết luận chắc chắn.
3. Ở ngày 5, ưu tiên làm nhãn và phản hồi trạng thái rõ hơn. Giữ bộ luật và bố trí phòng để giảm số thay đổi trong phép đối chiếu.
4. Giả sử sau đó nhóm tổ chức một lượt với năm người mới phù hợp, cùng hướng dẫn, bốn người giải thích đúng. Ghi riêng lượt này với mã P-03. Không cộng gộp thành “7/10 đạt” để thay điều kiện mốc; hai build kiểm tra hai cách thể hiện khác nhau.
5. M2 có thể cho phép làm slice theo quy tắc đã đặt. Báo cáo vẫn ghi hạn chế: mẫu nhỏ, một phòng, một cách điều khiển; chưa kiểm tra gamepad hoặc màn khác.
6. Sau M3, hồ sơ nêu phần nào đạt, công thực tế của từng nhóm việc, các lỗi còn lại và quyết định có sản xuất thêm nội dung không. Không tự suy ra rằng hoàn thành một phòng đồng nghĩa hoàn thành cả game.

Nếu không đủ thời gian tổ chức lượt P-03 ở ngày 5, phải dời phần làm slice hoặc sử dụng dự phòng có ghi quyết định. Ví dụ trên không giả định năm người mới luôn sẵn sàng theo yêu cầu.

### 5.7. Phân tích thiết kế của kế hoạch

**Một phòng nhưng đủ vòng đời.** Mở, chơi, kết quả và chơi lại giúp phát hiện lỗi tích hợp mà một cảnh chỉ di chuyển không phát hiện được. Số màn ít giữ trọng tâm vào quyết định cần kiểm chứng.

**Xuất bản thử ngay ngày đầu.** Đây là bước kiểm tra khả năng phân phối, không phải phát hành công khai. Nó làm lộ sớm việc thiếu cấu hình xuất hoặc phụ thuộc chỉ có trên máy làm game. Hồ sơ về xuất dự án của engine là nguồn tra cứu cho bước này, chẳng hạn [Godot: Exporting projects](https://docs.godotengine.org/en/stable/tutorials/export/exporting_projects.html).

**M2 kiểm tra trước khi tăng chi phí asset.** Nếu người chơi chưa hiểu cơ chế, sửa luật và phản hồi bằng tài nguyên thay thế rẻ hơn việc sửa toàn bộ phòng đã hoàn thiện. Kế hoạch không cấm thử lại sau khi có asset; M3 vẫn phải kiểm tra tác động của phần trình bày mới.

**Dự phòng tách khỏi phạm vi cam kết.** Hai ngày còn lại dành cho sai lệch có thật. Nếu không sử dụng, người phát triển có thể kết thúc sớm hoặc lập kế hoạch mới; không tự thêm một hệ thống mạng chưa được xét rủi ro.

**Ghi cả công làm lại.** Khi đánh giá khả năng sản xuất, phải tính thời gian sửa asset, ghép UI, kiểm tra và đóng gói. Chỉ ghi thời gian vẽ hình chính sẽ làm ước lượng màn tiếp theo thấp giả tạo.

### 5.8. Nhánh ngoại lệ và phạm vi của quyết định

- **M1 không tạo được đánh đổi:** thử một thay đổi có mục đích trong giới hạn mới được chốt; nếu vẫn không có tín hiệu đáng đầu tư, dừng hoặc đổi ý tưởng. Không mặc định dựng slice để “cứu” giả thuyết bằng đồ họa.
- **Máy thử không mở được P-02:** xử lý lỗi phân phối, ghi phiên không hợp lệ và thử lại. Không xóa dấu vết phiên lỗi.
- **M3 đo không đạt điều kiện chất lượng:** tìm nhóm công việc chiếm thời gian hoặc gây lỗi trong cảnh đại diện, giảm phạm vi trình bày hoặc thay phương án kỹ thuật có kiểm tra lại. Không hạ ngưỡng rồi giữ nhãn “đạt như kế hoạch cũ”.
- **Nảy sinh yêu cầu chơi hai người:** lập một mục thay đổi với rủi ro và chi phí mới. Không xem đó là thêm một nút vào phạm vi một người hiện có.
- **Một asset cần thiết chưa có quyền sử dụng:** thay tài nguyên hợp lệ hoặc dừng phần bàn giao bị ảnh hưởng. Chất lượng hình ảnh không bù được thiếu quyền phân phối.

## Lỗi thường gặp và cách sửa

| Cách làm | Vì sao gây vấn đề | Điều chỉnh thực tế |
| :--- | :--- | :--- |
| Đặt mốc “xong 70% game” | Không xác định được mẫu số hay bằng chứng | Ghi rõ đoạn chơi, ca kiểm tra và quyết định tại mốc |
| Dùng số màn làm thước đo duy nhất | Nhiều nội dung có thể cùng dựa trên cơ chế chưa hợp lệ | Chọn một vòng chơi đại diện, kiểm tra trước khi nhân rộng |
| Chỉ thử trong editor | Bỏ sót lỗi mở, cấu hình và đóng gói | Xuất bản chạy độc lập sớm, ghi cấu hình và phiên bản |
| Người làm game hướng dẫn mọi bước khi thử | Che mất vấn đề về học điều khiển và đọc phản hồi | Thống nhất mức hỗ trợ, ghi lời nhắc và tách phiên được hỗ trợ |
| Nâng hình ảnh rồi thay cả luật trước lượt thử tiếp | Khó biết thay đổi nào liên quan tới kết quả | Chọn mục tiêu kiểm chứng, quản lý các thay đổi và giới hạn kết luận |
| Tính dự phòng như công thêm tính năng | Mất khả năng xử lý sai lệch ngay khi có sự cố | Giữ dự phòng riêng; muốn dùng phải ghi vấn đề và quyết định |
| Bản trình diễn đẹp được gọi là slice đại diện | Có thể che phần kỹ thuật và quy trình sản xuất chưa được thử | Nêu rõ phần thật, phần mô phỏng và các rủi ro chưa có bằng chứng |

## Bài thực hành

### Bài 1. Chọn đầu ra cho câu hỏi

Nhóm làm game đua xe một người chưa biết camera có khiến người mới khó phán đoán khúc cua hay không. Nhóm đã có một đường thử hình khối và chỉ có hai ngày công. Một thành viên đề nghị làm thêm ba mẫu xe để bản dựng trông hoàn chỉnh.

Viết một phiếu mốc ngắn: câu hỏi, phạm vi, phần loại trừ, cách quan sát và quyết định sau thử. Giải thích có nên làm ba mẫu xe trong mốc này không.

### Bài 2. Kiểm tra phép cộng nguồn lực

Một nhóm có một lập trình viên rảnh bốn ngày và một họa sĩ rảnh bốn ngày. Công việc cần làm gồm: nhập liệu 2 ngày lập trình, luật chuyển màn 2 ngày lập trình, xuất bản và sửa lỗi mở 1 ngày lập trình, hình nhân vật 3 ngày mỹ thuật. Người quản lý nói tổng 8 ngày công bằng năng lực nhóm nên kế hoạch đạt.

Tính tải từng vai trò, chỉ ra điểm chưa khả thi và đề xuất một điều chỉnh không giả định hai chuyên môn thay thế nhau tức thì.

### Bài 3. Diễn giải kết quả chơi thử

Bản T-01 có sáu người thử. Hai người không mở được game. Trong bốn phiên mở được, ba người hiểu mục tiêu mà không cần trợ giúp; người còn lại hiểu sau khi người điều phối giải thích. Gate yêu cầu năm phiên hợp lệ và ít nhất bốn người hiểu mục tiêu độc lập.

Nêu gate đạt hay chưa, dữ liệu nào hiện có, lỗi nào cần xử lý trước và vì sao không nên báo “bốn trong sáu người đã hiểu nên đạt”.

### Bài 4. Lập lại lịch khi tài nguyên đến muộn

Một người phát triển còn **bảy ngày làm việc**, mỗi ngày có một ngày công. Mốc slice của game một phòng phải giữ **một ngày dự phòng chưa gắn việc**. Luật chơi và màn hình đã sẵn sàng; phần công còn lại là:

| Việc | Công cần | Phụ thuộc |
| :--- | :--- | :--- |
| U: tích hợp giao diện cuối | 2 ngày | Có thể bắt đầu ngày 1 |
| A: tích hợp và kiểm tra bốn tín hiệu âm thanh | 1 ngày | U xong và có bộ âm hợp lệ |
| P: đóng gói, kiểm tra mở trên máy đích | 1 ngày | U và A xong |
| T: kiểm tra luồng chơi, ca biên và điều kiện chất lượng | 2 ngày | P xong; không rút ngắn trong bài này |

Bộ âm đặt riêng chỉ đến **đầu ngày 4**. Có bộ âm thay thế được phép phân phối, sẵn sàng ngay, đáp ứng đủ bốn tín hiệu bắt buộc và cũng cần một ngày tích hợp. Tiêu chí mốc không bắt buộc dùng bộ âm đặt riêng, nhưng mọi thay đổi tài nguyên phải được ghi và duyệt trước khi áp dụng. Không làm ngoài giờ và không có người thứ hai.

Nộp hai lịch theo ngày: chờ bộ âm đặt riêng và dùng bộ thay thế. Với mỗi lịch, tính ngày hoàn tất phần công bắt buộc và lượng dự phòng còn lại. Chọn phương án cho hạn bảy ngày mà vẫn giữ dự phòng; ghi điều kiện duyệt thay đổi, bằng chứng phải nộp và việc cần làm nếu kiểm tra T phát hiện lỗi chặn chưa sửa xong.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Một phiếu mốc phù hợp:

- **Câu hỏi:** người mới có đọc được hướng đường và chuẩn bị vào cua với camera hiện tại không?
- **Phạm vi:** một đoạn có hai khúc cua khác nhau, xe hình khối, camera và điều khiển được chốt; có mở và chơi lại trên cấu hình dùng thử.
- **Loại trừ:** ba mẫu xe, màn mới và nâng chất lượng mỹ thuật không ảnh hưởng đến việc quan sát đường.
- **Quan sát:** ghi vị trí bắt đầu giảm tốc, việc bỏ lỡ lối rẽ, lời giải thích sau phiên và mọi lần người điều phối hỗ trợ. Chốt cách đánh giá trước khi thử; dữ kiện đề bài chưa đủ để suy ra một ngưỡng thống kê dùng chung.
- **Quyết định:** nếu bằng chứng đủ và cách quan sát đường đạt điều kiện đã chốt, giữ camera để bước tiếp; nếu có lỗi che khuất hoặc hiểu sai, sửa một yếu tố camera rồi thử lại trong giới hạn công; nếu chưa đủ dữ liệu, ghi chưa kết luận thay vì coi mốc đạt. Khi hai ngày không đủ cho nhánh thử lại, phải điều chỉnh mốc tiếp theo.

Ba mẫu xe không trực tiếp trả lời câu hỏi camera trong điều kiện hai ngày, nên chưa làm. Nếu hình dáng xe che tầm nhìn, dùng một hình thay thế đại diện cho kích thước cần kiểm tra thay vì mở một nhánh sản xuất ba asset.

**Bài 2.** Công lập trình là `2 + 2 + 1 = 5` ngày, vượt năng lực bốn ngày; công mỹ thuật là ba ngày, còn một ngày chưa dùng. Tổng tám ngày công bằng tổng năng lực nhưng không khớp vai trò. Có thể thu hẹp luật chuyển màn, chỉ làm một màn, để giảm một ngày công lập trình sau khi người phụ trách xác nhận phần việc cắt được. Hoặc gia hạn để có đủ ngày lập trình. Không tự tính ngày mỹ thuật rảnh thành ngày lập trình có năng lực tương đương.

**Bài 3.** Chưa đạt. Có bốn phiên có thể quan sát gameplay, ba người hiểu độc lập, một người được hỗ trợ; hai phiên bị chặn vì mở bản. Chưa đủ năm phiên hợp lệ và chưa đủ bốn người hiểu độc lập. Cần sửa lỗi mở trên cấu hình liên quan, sau đó thu đủ dữ liệu theo cùng quy tắc đã đặt, ghi riêng phiên bản nếu thay build. Người được giải thích không được đổi thành người tự hiểu; người không mở được game không cung cấp bằng chứng về mức độ hiểu mục tiêu.

**Bài 4.** Tổng công bắt buộc là `2 + 1 + 1 + 2 = 6` ngày, nhưng sáu ngày công không bảo đảm hoàn tất vào cuối ngày 6 nếu có thời gian chờ.

| Phương án | Ngày 1–2 | Ngày 3 | Ngày 4 | Ngày 5 | Ngày 6–7 | Hoàn tất bắt buộc / dự phòng |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Chờ bộ âm đặt riêng | U | Chờ tài nguyên | A | P | T | Cuối ngày 7 / không còn ngày trống sau T |
| Dùng bộ thay thế đã được duyệt | U | A | P | Ngày đầu của T | Ngày 6: ngày cuối của T; ngày 7: dự phòng | Cuối ngày 6 / còn 1 ngày |

Ngày 3 của phương án chờ không thể thay ngày dự phòng sau tích hợp: lúc đó A, P và T còn chưa diễn ra, nên thời gian trống ấy không giúp sửa lỗi được phát hiện vào ngày 7. Theo yêu cầu đã cho, phương án chờ bộ âm đặt riêng **không đáp ứng kế hoạch vừa hoàn tất công bắt buộc vừa giữ một ngày dự phòng trong bảy ngày**. Nếu nhất thiết giữ bộ âm đặt riêng, cần xin dời hạn, chẳng hạn sang ngày 8 để giữ một ngày chưa gắn việc; không ghi kế hoạch bảy ngày vẫn đạt.

Chọn bộ thay thế nếu người có quyền chốt xác nhận quyền phân phối, đủ bốn tín hiệu, mức chất lượng phù hợp và đồng ý ghi thay đổi này vào phạm vi slice. Bằng chứng gồm mã và nguồn của bộ âm, ánh xạ bốn sự kiện với tín hiệu, bản xuất có mã phiên bản, kết quả kiểm tra mở trên máy đích, ca kiểm tra âm thanh cùng luồng chơi và báo cáo T. Đây là thay phương tiện đạt tiêu chí, không phải âm thầm bỏ tiêu chí âm thanh.

Nếu T phát hiện lỗi chặn, ghi gate chưa đạt, mô tả lỗi và dùng ngày 7 cho việc sửa có mục tiêu cùng kiểm tra lại phần bị ảnh hưởng. Nếu vẫn chưa có bằng chứng đạt khi hết ngày 7, phải xin điều chỉnh phạm vi hoặc thời hạn, hoặc dừng bàn giao; không đổi nhãn sang đạt vì đã dùng hết dự phòng. Ngày dự phòng cho khả năng xử lý sai lệch, không phải cam kết mọi lỗi đều sửa được trong một ngày.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một nguyên mẫu hình khối có thể đạt mục tiêu mốc, còn một đoạn video rất đẹp lại chưa đủ?
2. Bản dùng để chơi thử và vertical slice có thể là cùng một build không? Cần ghi thêm điều gì?
3. Đến hạn mà gate chưa đạt, nhóm nên ghi trạng thái và quyết định như thế nào?
4. Khi đo công làm slice, vì sao phải ghi thời gian tích hợp và làm lại chứ không chỉ thời gian tạo asset đầu tiên?
5. Nếu slice đạt mọi tiêu chí trong một phòng, vì sao chưa thể lấy công phòng đó nhân với số màn còn lại rồi coi tổng ấy là cam kết chắc chắn?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–5</summary>

1. Giá trị phụ thuộc vào bằng chứng cần có. Hình khối có thể nhận đầu vào và bộc lộ hệ quả thật của cơ chế. Video không cho người thử tác động vào luật hoặc kiểm tra hành vi biên, trừ khi mục tiêu chỉ là đánh giá chính phần trình bày video đã xác định.
2. Có. Một build đại diện chất lượng vẫn có thể được dùng trong nhiều đợt thử. Mỗi đợt cần câu hỏi, người thử, cấu hình, hướng dẫn và cách ghi nhận riêng; chất lượng slice không tự làm mọi phép thử hợp lệ.
3. Ghi chưa đạt hoặc bị chặn, kèm bằng chứng thiếu và nguyên nhân đã xác nhận. Chốt một nhánh như thu hẹp, đổi phương án, gia hạn có giới hạn hoặc dừng. Không thay nhãn hoàn thành chỉ vì đã tiêu hết thời gian.
4. Đây là phần công cần thiết để đưa nội dung vào trải nghiệm thật. Bỏ nó làm kế hoạch sản xuất thấp giả tạo, che vấn đề bàn giao và giảm khả năng dự báo các đoạn chơi tiếp theo.
5. Các màn khác có thể cần cơ chế mới, loại tài nguyên mới hoặc tình huống tích hợp chưa có trong phòng mẫu. Công phòng đầu còn chứa cả phần thiết lập dùng chung và phần làm lại; cần tách chúng khỏi công tạo nội dung lặp lại, kiểm tra tính đại diện của slice và ghi các giả định trước khi ước lượng. Mốc đã đạt chỉ xác nhận phần được thử, không loại bỏ những rủi ro chưa xuất hiện.

</details>

## Checklist nghiệm thu kế hoạch

- [ ] Mỗi mốc có một câu hỏi hoặc quyết định chính, cùng điều kiện đạt/không đạt kiểm tra được.
- [ ] Phạm vi bắt buộc và phần loại trừ được ghi riêng; vòng mở–chơi–kết quả–chơi lại có tiêu chí bàn giao.
- [ ] Có người tổng hợp bằng chứng, người chốt gate và mã bản dựng gắn với từng đợt thử.
- [ ] Lịch phân biệt ngày công với ngày lịch; tải từng vai trò không vượt năng lực thực đã xác nhận.
- [ ] Các phụ thuộc tài nguyên, thiết bị và lịch người thử có thời điểm sẵn sàng cùng phương án khi đến muộn.
- [ ] Dự phòng được để riêng, không dùng làm chỗ hứa thêm tính năng; lịch có thể chỉ ra nó bảo vệ đoạn công việc nào.
- [ ] Bản xuất đã có ca kiểm tra mở độc lập trên cấu hình đích, không chỉ có kết quả trong editor.
- [ ] Hướng dẫn chơi thử chốt mức hỗ trợ; phiếu ghi tách phiên bị chặn, hiểu độc lập và hiểu sau giải thích.
- [ ] Nếu thu dữ liệu nhận diện hoặc ghi hình, cách thông báo và xin sự đồng ý phù hợp đã được chuẩn bị; chỉ thu dữ liệu cần cho câu hỏi thử.
- [ ] Slice có tiêu chí chất lượng, ca biên và cách đo cụ thể; ghi cả công tích hợp, làm lại và phần chưa đại diện.
- [ ] Hồ sơ có nhánh chưa đạt, quyền duyệt thay đổi và giới hạn kết luận; kết quả các build khác nhau không bị gộp để che gate chưa đạt.

## Ghi nhớ

Chọn bản dựng theo câu hỏi cần trả lời; chọn gate theo bằng chứng có thể kiểm tra. Một nguyên mẫu giảm bất định về ý tưởng, một đợt chơi thử quan sát hành vi trong điều kiện cụ thể, còn slice kiểm tra khả năng kết hợp chất lượng và quy trình sản xuất trong phần đại diện. Các hoạt động này có thể lặp lại và giao nhau. Kế hoạch chỉ đáng tin khi nói rõ phạm vi, năng lực, dự phòng và việc sẽ làm nếu giả thuyết không được ủng hộ.

## Tài liệu tham khảo

- [Unity Learn: Milestones](https://learn.unity.com/course/design-and-publish-your-original-game-unity-usc-games-unlocked/unit/milestones): tài liệu khóa học về chia quá trình phát triển thành mốc, lập kế hoạch và tạo vertical slice. Cách đặt gate và các con số trong “Đảo Tín Hiệu” là ví dụ tự xây dựng của bài, không phải quy định từ Unity.
- [Godot Engine: Exporting projects](https://docs.godotengine.org/en/stable/tutorials/export/exporting_projects.html): tra quy trình xuất dự án, cấu hình nền tảng và điều kiện cần cho một bản chạy ngoài editor. Khi làm dự án thật, chọn trang tài liệu khớp phiên bản engine đang dùng.
- [Steamworks: Steam Playtest](https://partner.steamgames.com/doc/features/playtest): ví dụ chính thức về tổ chức quyền tham gia và khả năng chơi của một đợt thử trên Steam. Cơ chế phân phối bản thử không thay thế câu hỏi nghiên cứu, tiêu chí nghiệm thu hoặc việc xin phép thu dữ liệu.
