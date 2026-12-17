# Dạy cơ chế mới bằng tình huống và tăng dần yêu cầu

> **Trọng tâm bài học:** Thiết kế chuỗi tình huống giới thiệu–luyện tập–kiểm tra–chuyển giao để người chơi thử quy tắc và đọc được quan hệ nguyên nhân–kết quả. **Nguyên tắc cốt lõi:** Chỉ chuyển giai đoạn từ kết quả gameplay hợp lệ; giữ thử lại và hỗ trợ tiếp cận, đồng thời tách dấu vết có lời giải, chưa chắc đã trình bày và không yêu cầu lời giải khỏi kết luận về hiểu biết của con người.

## Mục tiêu học tập

Sau khi học và làm bài, bạn có thể:

1. Viết một mục tiêu học tập bằng hành vi có thể quan sát, thay vì chỉ ghi “giới thiệu cơ chế”.
2. Phân biệt cơ chế đã được giải thích, cơ hội thực hành, kết quả có hỗ trợ và dấu vết vận dụng chưa dùng lời giải.
3. Sắp thứ tự các tình huống sao cho một biến mới xuất hiện có chủ đích, trong khi các điều kiện còn lại đủ ổn định để đọc được nguyên nhân.
4. Thiết kế gợi ý theo ngữ cảnh, thử lại và bỏ qua mà không âm thầm biến lựa chọn tiếp cận thành lỗi của người chơi.
5. Cài một mô hình hướng dẫn nhỏ, kiểm tra việc chuyển giai đoạn bằng trạng thái gameplay xác nhận, và loại callback gợi ý đã lỗi thời.
6. Đề xuất phép thử trên người chơi để kiểm tra sự hiểu quy tắc, đồng thời nói rõ những gì mã mô phỏng không chứng minh.

Một đoạn hướng dẫn có thể nói đúng mọi quy tắc nhưng vẫn khiến người chơi không biết phải làm gì khi bảng chữ biến mất. Ngược lại, người chơi có thể hoàn thành một màn sau vài lần bấm ngẫu nhiên mà chưa hiểu vì sao kết quả xảy ra. Công việc của người thiết kế màn không chỉ là đặt thông báo trước một cánh cửa. Đó là tạo ra tình huống trong đó người chơi có lý do để thử một hành động, nhìn thấy quan hệ nguyên nhân–kết quả, có cơ hội thử lại, rồi áp dụng quy tắc trong một biến thể có ý nghĩa.

Bài này dùng một trò chơi nhà kính không có bạo lực: xoay máng dẫn rồi thử đưa nước tới một chậu cây. Đích đến là xây dựng được một chuỗi giới thiệu–luyện tập–kiểm tra–chuyển giao, không phải tạo ra một hệ thống tự kết luận người chơi “đã thông minh hơn” từ số lần bấm. Quy tắc, ngưỡng thời gian và dữ kiện nhà kính đều là ví dụ giảng dạy tự xây dựng. Chúng cần được điều chỉnh bằng quan sát trong bản chơi thật.

## 1. Bối cảnh và kiến thức đầu vào

Bạn nên biết trạng thái trò chơi, input action, vòng lặp cập nhật, sự kiện và điều kiện hoàn thành. Không cần engine cụ thể để chạy ví dụ. Mã sử dụng JavaScript và thư viện `node:assert/strict` có sẵn trong Node.js. Khi tích hợp vào engine, phần hiển thị, input, vật lý và lưu dữ liệu cần adapter riêng.

Trong bài, **cơ chế** là quy tắc làm thay đổi trạng thái khi người chơi thực hiện một hành động hợp lệ. **Kỹ năng** là khả năng nhận biết lúc nào và cách nào nên dùng quy tắc đó. **Tình huống dạy** là bố cục có mục tiêu, lựa chọn, phản hồi và đường phục hồi đủ rõ để người chơi xây dựng hiểu biết. Một kỹ năng có thể dùng nhiều cơ chế; một cơ chế có thể hỗ trợ nhiều kỹ năng.

## 2. Bắt đầu từ điều cần học, không bắt đầu từ hộp thoại

### 2.1. Viết quan hệ cần được nhận ra

Mục tiêu quá mơ hồ:

> Người chơi học cách dùng máng nước.

Mục tiêu hữu ích hơn:

> Khi thấy đầu vào và nhãn đích của một máng chữ L, người chơi chọn hướng máng phù hợp rồi chủ động thử dẫn nước; nếu sai, họ đọc phản hồi và thay đổi hướng trước lần thử sau.

Câu thứ hai cung cấp thông tin để dựng màn:

- Có một **tín hiệu đầu vào** để đọc, không chỉ một vật thể trang trí.
- Có một **lựa chọn** giữa nhiều hướng.
- Có một **hành động xác nhận** độc lập với thao tác xoay.
- Có một **kết quả quan sát được**.
- Có một **cơ hội sửa quyết định**.

Mục tiêu vẫn chưa đòi hỏi tốc độ. Nếu mục tiêu là suy luận tuyến nước, việc đặt một đồng hồ gấp ngay từ đầu làm lẫn khả năng đọc quy tắc với khả năng thao tác nhanh. Khi muốn dạy cả hai, hãy gọi tên từng kỹ năng và tạo bằng chứng riêng.

### 2.2. Một quan hệ, nhiều biểu diễn

Quy tắc có thể được truyền qua mô hình nước thử, nhãn hướng, biểu tượng đầu vào/đầu ra và mô tả bằng chữ. Đừng làm cho đường dẫn “đúng” chỉ có màu xanh còn đường “sai” chỉ có màu đỏ. Tuy nhiên, thêm hai màu và một âm báo không tự động tạo ra một trải nghiệm dùng được khi không nhìn thấy màn hình. Đường truy cập thông tin phải phù hợp với nhu cầu và thiết bị đã công bố của bản chơi.

Thông báo nên gọi input action đang được gán thực tế. Nếu người chơi đã đổi “Tương tác” từ một phím sang nút khác, việc hướng dẫn vẫn ghi phím cũ là lỗi hợp đồng, không phải người chơi không chú ý. Mô hình bên dưới chỉ nhận hành động ngữ nghĩa `rotate` và `pump`, không nhận mã phím vật lý.

### 2.3. Đặt giả thuyết có thể bị bác bỏ

Một giả thuyết thiết kế có dạng:

> Nếu tình huống đầu chỉ thay đổi hướng của một máng và cho thử lại tại chỗ, người chơi sẽ có cơ hội nối hành động xoay với thay đổi tuyến nước. Ở bố cục sau, họ có thể dùng quan hệ ấy dù vị trí ban đầu khác.

Bạn có thể bác bỏ hoặc điều chỉnh giả thuyết bằng quan sát:

- Người chơi không phân biệt được đầu vào và đầu ra.
- Người chơi hiểu mũi tên nhưng không nhận ra cần chọn “Thử dẫn nước”.
- Người chơi đoán đúng hướng một lần rồi không giải được bố cục tương tự.
- Người chơi biết lời giải nhưng không thao tác được input mặc định.
- Người chơi dùng hỗ trợ và hoàn thành đúng mục tiêu trải nghiệm.

Những quan sát này đòi hỏi các sửa đổi khác nhau. Tăng kích thước một dòng chữ không sửa được một mô hình nước phản hồi sai; bỏ hết gợi ý không sửa được một liên kết input bị mất.

## 3. Từ tiếp xúc tới chuyển giao: không gộp mọi thứ thành “đã học”

Chuỗi trong bài gồm bốn loại tình huống. Đây là cách tổ chức riêng cho ví dụ, không phải một công thức bắt buộc cho mọi thể loại.

| Loại tình huống | Người chơi làm gì? | Bằng chứng có thể ghi | Không được tự kết luận |
|---|---|---|---|
| Quan sát | Có thể xem một ví dụ và tiếp tục | Đã chọn tiếp tục từ phần trình bày | Chắc chắn đã xem, đã đọc hoặc đã hiểu |
| Luyện tập | Tự xoay và thử, được hỏi lời giải | Kết quả gameplay và mức hỗ trợ đã được xác nhận | Hoàn thành có hỗ trợ đồng nghĩa không có năng lực |
| Kiểm tra gần | Áp dụng cùng quan hệ ở dữ kiện mới | Dấu vết giải trong bố cục tương tự | Một lần đúng chứng minh làm chủ lâu dài |
| Chuyển giao | Dùng quan hệ trong bố cục thay đổi có chủ đích | Kết quả ở biến thể và điều kiện hỗ trợ | Thành công tại đây dự đoán mọi màn sau |

### 3.1. Cơ hội hợp lệ khác với thời gian đã trôi

Một người đứng yên 20 giây có thể đang:

- Đọc mục tiêu bằng trình đọc màn hình.
- Tạm dừng để đổi input.
- Chờ tài nguyên hoặc bản đồ hoàn tất nạp.
- Quan sát một vòng chuyển động.
- Đọc lời gợi ý.
- Tìm một đường đi khác.
- Không biết bước tiếp theo.

Chỉ trường hợp cuối trực tiếp gợi ý vấn đề hướng dẫn, và ngay cả nó vẫn cần kiểm tra. Bộ đếm “không tiến triển” chỉ nên chạy trong miền thời gian được định nghĩa. Trong ví dụ, nó chạy khi gameplay sẵn sàng, input sẵn sàng, ngữ cảnh trình bày sẵn sàng, cửa sổ có focus, không pause và không đang mở phần trợ giúp. Đây là một phép đo thận trọng của **cơ hội hành động trong mô hình**, không phải phép đo sự chú ý của con người.

### 3.2. Phân biệt thành công và diễn giải thành công

Bản chơi phải có một nguồn xác nhận chậu đã nhận nước. Giao diện không được tự mở lối ra chỉ vì animation “đổ nước” chạy xong hoặc người chơi đã nhấn đúng nút. Phần hướng dẫn đọc kết quả đã được gameplay xác nhận rồi mới chuyển giai đoạn.

Sau đó mới phân loại dấu vết:

- **`supported-trace`:** giai đoạn giải xong và adapter đã xác nhận trình bày lời giải cụ thể trong giai đoạn đó.
- **`presentation-uncertain`:** đã yêu cầu lời giải cụ thể, nhưng thiếu xác nhận trình bày hợp lệ.
- **`independent-trace`:** giải xong mà không có yêu cầu lời giải cụ thể trong giai đoạn của lượt chạy này.
- **`no-solve-evidence`:** quan sát/tiếp tục hoặc bỏ qua, không có bằng chứng giải.

Ngay cả tên `independent-trace` cũng không có nghĩa là biết chắc người chơi không từng xem hướng dẫn ở nơi khác, không đoán mò, không được người bên cạnh giúp hoặc không dùng một tuyến hỗ trợ ngoài mô hình. Nó mô tả dữ kiện chương trình biết. Không dùng những nhãn này để phạt, xếp loại khả năng hay tự động khóa nội dung.

### 3.3. Hỗ trợ tiếp cận không đồng nghĩa tiết lộ lời giải

Trong ví dụ:

- Chữ lớn hơn, input thay thế và mô tả nhãn hướng tương đương được giữ nguyên trong mọi giai đoạn.
- Gợi ý cấp 1 nhắc cách đọc mũi tên và nhãn chậu; không nêu số lần xoay.
- Gợi ý cấp 2 nói chính xác số lần xoay từ vị trí hiện tại.

Chỉ cấp 2 là hỗ trợ lời giải theo quy ước mã. Nếu cấp 1 trong bản dựng thực tế lại tự đánh dấu sẵn hướng đúng, quy ước này không còn đúng và phải cập nhật. Phân loại theo **nội dung thực sự truyền cho người chơi**, không theo tên “nhẹ” hoặc “nâng cao” do nhóm đặt.

## 4. Dạy bằng bố cục, hành động và phản hồi

### 4.1. Chuẩn bị cho lần thử đầu tiên

Ở đầu nhà kính, đặt chậu được ghi nhãn “Chậu nhận nước” trong khung nhìn, đường ống xuất phát nhìn thấy được và một máng có mũi tên hướng. Khu vực đứng quan sát không có đồng hồ đếm ngược, vật di chuyển che tầm nhìn hay thông báo nhiệm vụ phụ chen vào.

Không nhất thiết phải khóa nhân vật ở một điểm. Có thể cho đi vòng quanh để xem các cạnh của máng. Điều cần khóa là **tính diễn giải được**: nếu cùng lúc đổi ánh sáng, góc máy, nút điều khiển và quy tắc nước, bạn sẽ không biết người chơi vướng ở đâu.

Đặt nút “Thử dẫn nước” đủ gần hoặc cho lệnh từ xa để chi phí giữa các lần thử thấp. Sau lần thử sai, giữ đường nước hụt trong một khoảng do người chơi điều khiển hoặc cho phép xem lại. Nếu phản hồi biến mất trước khi họ định vị được nó, chương trình đã tính một lần thử nhưng không tạo đủ điều kiện học.

### 4.2. Đưa ra hành động, đừng làm thay quyết định

Một gợi ý ban đầu có thể là:

> Xoay máng để nối đường ống với chậu. Bạn có thể thử lại tại đây.

Nó nêu mục tiêu và tính phục hồi, không nêu “xoay một lần”. Người chơi vẫn phải đọc quan hệ. Nếu cần bản trình diễn, hãy cho người chơi chủ động xem một ví dụ, sau đó chuyển sang bố cục thực hành riêng. Đừng để cùng animation trình diễn tự giải luôn bài mà bạn định dùng làm kiểm tra.

Người đã biết quy tắc có thể chọn bỏ qua. Mức tiến triển game vẫn có thể mở theo chính sách của trải nghiệm, nhưng hồ sơ học trong mô hình phải ghi “bỏ qua”, không viết một thành công giả.

### 4.3. Phản hồi phải nói được điều đã xảy ra

Phản hồi tối thiểu hữu ích của thử sai:

1. Dòng nước dừng ở đâu hoặc đi về đâu.
2. Chậu mục tiêu chưa nhận nước.
3. Trạng thái máng sau lần thử.
4. Cách thử lại, không mất vật tư.

Trong nguyên mẫu số học, khi thử sai máng trở lại hướng đầu của giai đoạn và mã trả `try-again`. Bản engine phải truyền rõ việc đặt lại đó. Nếu người chơi không thấy hướng đã trở về ban đầu, câu “xoay thêm một lần” có thể dựa trên hình dung cũ và tạo lỗi tiếp theo.

Một lựa chọn khác là giữ hướng sau thử sai. Nó cũng hợp lệ, nhưng phải sửa cả luật, lời gợi ý và đáp án kiểm thử. Không được viết bài tập dựa trên “giữ nguyên” trong khi mã đang “đặt lại”.

### 4.4. Thử lại không nên xóa mất bài học vừa thấy

Vòng thử lại tốt giữ được:

- Quy tắc vừa thể hiện.
- Nhãn mục tiêu và điều khiển đang dùng.
- Cài đặt tiếp cận.
- Chỗ đứng hoặc điểm quay lại đủ gần.
- Thông tin về hỗ trợ đã dùng trong giai đoạn.

Vòng thử lại không nên giữ một lệnh tương tác đang bị giữ để lập tức thử lại ngoài ý muốn. Adapter input cần yêu cầu nhả rồi nhấn lại ở các chuyển ngữ cảnh thích hợp. Mã ví dụ nhận hành động rời rạc đã qua lớp input; nó không cài việc nhả phím hay cảm ứng.

## 5. Tăng dần yêu cầu: thay biến nào và giữ biến nào?

### 5.1. Biểu diễn độ khó bằng một bộ điều kiện

Không gộp mọi thứ thành một con số “difficulty = 3”. Với màn máng nước, có thể ghi:

- Số bộ phận cần phối hợp.
- Số lựa chọn có vẻ hợp lý.
- Mức thay đổi góc nhìn.
- Độ dài chuỗi cần nhớ.
- Mức gợi ý về quy tắc.
- Độ chính xác và thời gian thao tác.
- Chi phí của lần thử sai.
- Số nhiễu thị giác hoặc nhiệm vụ đồng thời.

Hai màn cùng nhãn “dễ” có thể yêu cầu các kỹ năng rất khác. Trong lần chuyển từ thực hành sang kiểm tra gần, ví dụ này đổi hướng đích từ 1 sang 2 nhưng giữ số máng, hành động xác nhận và chính sách thử lại. Đến chuyển giao, nó đổi cả hướng đầu và hướng đích để phá mẹo “luôn xoay hai lần từ hướng 0”.

### 5.2. Biến thể không chỉ là đổi màu

Một biến thể có ý nghĩa buộc người chơi dùng lại quan hệ:

- Đường ống xuất phát từ một cạnh khác.
- Máng ban đầu đã lệch một bước.
- Chậu mục tiêu ở phía khác nhưng nhãn đầu vào/đầu ra vẫn nhất quán.
- Một máng trang trí xuất hiện ngoài tuyến, nhưng không giả vờ là vật tương tác.
- Có hai cách giải hợp lệ và cả hai được gameplay chấp nhận.

Mô hình trong bài chỉ có một hướng đích hợp lệ cho mỗi giai đoạn. Khi mở rộng sang nhiều lời giải, điều kiện hoàn thành phải là vị từ về trạng thái thế giới, không phải so chuỗi input với kịch bản của tác giả. Người chơi không cần làm đúng “lộ trình trong đầu người thiết kế” nếu họ tạo ra một kết quả hợp lệ theo luật đã công bố.

### 5.3. Đừng rút đồng thời mọi hỗ trợ

“Kiểm tra không dùng lời giải cụ thể” không đòi hỏi:

- Tắt phụ đề.
- Ẩn input đã đổi phím.
- Giảm cỡ chữ về mặc định.
- Buộc đọc một thông báo tự biến mất.
- Tắt mô tả nhãn hướng.
- Thêm áp lực thời gian không liên quan.

Những thay đổi đó có thể đang kiểm tra khả năng vượt rào cản giao diện thay vì quy tắc nước. Khi thêm giới hạn thời gian như một kỹ năng của gameplay, phải giới thiệu rõ và cho phép tùy chọn phù hợp với phạm vi trải nghiệm. Không dùng đồng hồ gợi ý tự động như một đồng hồ thất bại trá hình.

### 5.4. Cho phép quay lại và làm mới trí nhớ

Có người bỏ game một tuần rồi quay lại. Cách xử lý hữu ích là cho mở lại mục tiêu, quy tắc và một vùng thử; không cần bắt họ chơi lại cả chuỗi đầu nếu họ chỉ muốn xem nút đang được gán.

XAG 109 của Xbox đưa ra hướng dẫn về mục tiêu có thể xem lại và tutorial có thể truy cập theo nhu cầu. Bài này áp dụng nguyên tắc ấy bằng một mục tiêu luôn sẵn có, trợ giúp chủ động và lối bỏ qua, thay vì coi thông báo một lần là đủ. [Xbox XAG 109: Objective clarity](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-109-objective-clarity).

## 6. Gợi ý theo ngữ cảnh nhưng không cướp quyền điều khiển

### 6.1. Ba lớp thông tin tách biệt

1. **Mục tiêu bền vững:** việc đang làm, có thể xem lại, không tự xóa sau vài giây.
2. **Lời mời trợ giúp:** “Bạn có thể mở gợi ý”, không tự bật bảng hoặc đổi focus.
3. **Nội dung trợ giúp theo yêu cầu:** quy tắc hoặc lời giải mà người chơi chủ động mở.

Trong ví dụ, sau 6.000 ms cơ hội không có thao tác tiến triển, hoặc sau hai lần thử nước sai, lời mời có thể hiện. Con số này chỉ là dữ kiện bài tập. Không có khẳng định 6 giây phù hợp với mọi người, mọi tiếng nói hay mọi màn. Người chơi có thể tắt lời mời tự động nhưng vẫn mở trợ giúp thủ công.

Một lần xoay làm rõ rằng người chơi đang thử, nên đặt lại `stalledMs`. Nó không chứng minh xoay đó đúng hoặc hữu ích. Nếu họ xoay liên tục mà không hiểu, bộ đếm thời gian đơn giản sẽ không phát hiện được; số lần thử sai và quan sát playtest cung cấp góc nhìn khác. Không nên thêm suy đoán trạng thái tinh thần để “sửa” giới hạn ấy.

### 6.2. Không đổi focus chỉ vì một ngưỡng đã tới

Lời mời không được chặn một input đang diễn ra. Không lấy nút đang dùng để xoay làm nút chấp nhận hộp thoại vừa xuất hiện. Nếu người chơi mở một bảng trợ giúp modal, adapter phải:

- Chuyển input sang đúng ngữ cảnh.
- Đặt focus rõ ràng.
- Cho đóng bằng đường điều khiển tương đương.
- Khi đóng, khôi phục focus hợp lý.
- Ngăn cạnh nhấn mở bảng lọt sang hành động gameplay.

Ví dụ JavaScript dùng trợ giúp không modal và không tự pause. Khi bảng đang mở, nó chỉ không tính thời gian đọc vào thời gian “kẹt”. Bản engine có thể chọn pause cho game chơi đơn, nhưng phải định nghĩa lại phần nào còn cập nhật; không giả định mở bảng đồng nghĩa mọi signal, âm thanh và tác vụ bất đồng bộ đều dừng.

### 6.3. Lời gợi ý phải thuộc đúng trạng thái

“Xoay hai lần” có thể đúng trước một thao tác và sai sau thao tác ấy. Vì vậy, mỗi yêu cầu lời gợi ý có:

- ID phiên lesson do chủ phiên cấp.
- Số lượt chạy.
- Giai đoạn.
- Token lần thử.
- Revision của nội dung.

Khi xoay, thử sai, thử lại, bỏ qua hoặc đổi ngữ cảnh liên quan, ticket cũ không còn hợp lệ. Xác nhận trình bày tới muộn không được gán cho bố cục mới. Mô hình không liên lạc mạng; ticket minh họa việc phòng callback giao diện hoặc tác vụ nội bộ hoàn thành muộn.

### 6.4. Yêu cầu trình bày không phải bằng chứng đã đọc

Khi cấp 2 được yêu cầu, mô hình ghi `solutionRequested`. Chỉ khi adapter xác nhận đúng ticket mới ghi `solutionAcknowledged`. Nếu thiếu ack, kết quả được giữ ở nhóm `presentation-uncertain`. Không nâng thành “có hỗ trợ chắc chắn”, cũng không hạ thành “độc lập”.

Ack chỉ có nghĩa adapter báo đã thực hiện hợp đồng trình bày. Nó không chứng minh người chơi nhìn thấy, nghe hết hay hiểu nội dung. Nếu adapter dùng animation fade-in, thời điểm gọi ack phải được định nghĩa; không được ack ngay khi tạo node chưa gắn vào cây giao diện.

XAG 114 tập trung vào ngữ cảnh và nhãn UI. Với lesson này, mỗi nút gợi ý cần nói rõ nó mở nhắc quy tắc hay lời giải; đó là quyết định có ý nghĩa, không phải hai nút cùng nhãn “Tiếp”. [Xbox XAG 114: UI context](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-114-ui-context).

## 7. Ví dụ hoàn chỉnh: bốn giai đoạn của máng chữ L

### 7.1. Dữ kiện cố định và phạm vi mô hình

Máng có bốn mã hướng `0, 1, 2, 3`. Một hành động `rotate` cộng một theo modulo 4. Mã hướng chỉ là chỉ số trong mô hình; bản hiển thị phải ánh xạ nó sang mũi tên/nhãn có nghĩa. Không dùng số nguyên này làm thông tin duy nhất cho người chơi.

`pump` thử dẫn nước ngay tại trạng thái hiện tại:

- Nếu hướng hiện tại trùng `goal`: gameplay xác nhận giải được giai đoạn.
- Nếu không: trả `try-again`, tăng bộ đếm thử sai và đưa máng về `start`.
- Không tiêu vật tư, không trừ điểm, không mất tiến triển ở giai đoạn trước.
- `retry` chủ động cũng đặt lại hướng, nhưng không tăng số lần bơm sai.
- Mọi giai đoạn có thể `skip`; hồ sơ ghi bỏ qua chứ không giả thành giải.

| Giai đoạn | `start` | `goal` | Cơ hội chính | Chính sách chuyển |
|---|---:|---:|---|---|
| `demo` | 0 | 1 | Quan sát minh họa và mục tiêu | Chọn tiếp tục hoặc bỏ qua; không ghi bằng chứng giải |
| `practice` | 0 | 1 | Một vòng đọc–xoay–thử | Giải có/không gợi ý đều được tiếp tục |
| `check` | 0 | 2 | Dùng quan hệ với dữ kiện đích mới | Không tự phát lời giải, vẫn được hỏi |
| `transfer` | 1 | 3 | Đổi hướng đầu để phá mẹo lặp chuỗi | Giải hoặc bỏ qua đều kết thúc lượt, kết quả ghi riêng |

Đầu ra mong muốn của **lượt minh họa trong mã**:

- Một lần lời giải cấp 2 được xác nhận ở `practice`.
- `check` và `transfer` được giải mà không yêu cầu lời giải cấp 2.
- Ba puzzle giải xong, không bỏ qua.
- Hồ sơ không bao giờ sử dụng từ “mastered”.

Hướng chuyển giao 1→3 vẫn cần hai lần xoay, giống số lần ở kiểm tra gần 0→2. Điều được thay là trạng thái đầu/đích chứ không đơn giản cộng thêm số bước. Sau này nên thêm những biến thể có khoảng quay khác và nhiều lời giải để kiểm tra việc người chơi có chỉ đang ghi nhớ một chuỗi hay không.

**Sản phẩm đầu-cuối để nghiệm thu:** một tệp `tutorial-sequence.cjs` chứa toàn bộ chương trình ở mục 8, tạo bốn giai đoạn theo bảng trên và xuất bản tóm tắt ở mục 9. Lượt chuẩn phải cho `finished=true`, `solved=3`, `skipped=0`, `supported=1`, `independent=2`, `uncertain=0`; bản dựng không được hiển thị chúng thành điểm “đã hiểu”. Ca ngoại lệ đi cùng là yêu cầu lời giải rồi retry trước ack: ticket cũ bị từ chối, và lần giải sau vẫn được ghi `presentation-uncertain`, không tự thành `independent-trace`. Các assertion chỉ nghiệm thu hợp đồng này, chưa nghiệm thu hình ảnh nước, input thật hay hiệu quả học.

### 7.2. Vì sao chọn thiết kế này?

**Thứ nhất, tách lựa chọn hướng khỏi thử nước.** Người chơi có thời gian dự đoán trước khi xác nhận. Nếu xoay làm nước chảy ngay, mô hình có thể vẫn tốt nhưng bài học quan sát sẽ khác.

**Thứ hai, cho sai rồi thử lại ngay.** Nó làm chi phí một thử nghiệm thấp để người chơi có thể đối chiếu quy tắc. Đây không phải khuyến nghị loại mọi hậu quả khỏi mọi trò chơi; nó phù hợp với mục tiêu của tình huống đầu.

**Thứ ba, không lấy mức hỗ trợ làm khóa nội dung.** Hồ sơ hỗ trợ phục vụ kiểm tra thiết kế. Một người dùng lời giải vẫn có thể muốn tiếp tục trải nghiệm. Một bài kiểm tra gần khác hoặc vùng luyện tập tự chọn có thể cung cấp thêm thông tin, nhưng không được âm thầm bẫy họ trong vòng “học lại”.

**Thứ tư, giữ nhãn “không chắc” khi trình bày thiếu bằng chứng.** Hệ thống không được biến một callback mất thành thành tích độc lập. Điều này quan trọng khi đổi scene, đóng UI hoặc đổi thiết bị ngay sau khi mở gợi ý.

**Thứ năm, tách mã mô hình khỏi adapter.** Hàm `solve` trong test biết `goal` để tạo dữ kiện kiểm thử. Nó không phải một hàm trợ giúp đặt trong client cho người chơi và không được đem dùng làm bằng chứng người chơi tự suy luận.

### 7.3. Luồng quyết định

```mermaid
flowchart TD
    A["Vào giai đoạn với mục tiêu hiện tại"] --> B["Kiểm tra scene, input và trình bày sẵn sàng"]
    B --> C{"Có cơ hội hành động?"}
    C -->|Không| D["Không tăng thời gian kẹt"]
    D --> B
    C -->|Có| E["Người chơi xoay hoặc thử nước"]
    E --> F{"Gameplay xác nhận giải?"}
    F -->|Chưa| G["Phản hồi vị trí nước và thử lại"]
    G --> H{"Xin trợ giúp?"}
    H -->|Không| B
    H -->|Có| I["Tạo ticket gợi ý theo trạng thái"]
    I --> J{"Ack còn đúng ngữ cảnh?"}
    J -->|Không| K["Giữ trạng thái trình bày chưa chắc"]
    J -->|Có| L["Ghi loại nội dung đã trình bày"]
    K --> B
    L --> B
    F -->|Có| M["Ghi kết quả và điều kiện hỗ trợ"]
    M --> N["Sang dữ kiện mới hoặc kết thúc lượt"]
```

Ngoài nhánh giải, `skip` là một chuyển trạng thái do người chơi yêu cầu và tạo hồ sơ không có bằng chứng giải. Nó không đi qua nhánh “gameplay xác nhận giải”.

## 8. Ví dụ JavaScript tự chứa

Lưu nguyên khối dưới vào một tệp như `tutorial-sequence.cjs` trong môi trường thực hành của bạn, rồi chạy `node tutorial-sequence.cjs`. Không cần npm hay thư viện bên ngoài.

**Hợp đồng của chương trình:**

- `sessionId` phải khác cho những instance lesson có callback có thể còn sống đồng thời. Chủ phiên chịu trách nhiệm cấp ID; test dùng bộ đếm cục bộ có tính xác định.
- Mỗi lời gọi `tick` nhận mili giây nguyên trong đoạn đóng `[0,1000]`. Khe hở lớn hơn phải được adapter xử lý theo chính sách thời gian, không nhét vào một frame giả.
- `run` và token là số nguyên an toàn; chương trình từ chối tăng vượt miền ID thay vì cho tràn số.
- Không cho gọi trực tiếp helper nội bộ từ adapter. Ví dụ dùng class cho dễ đọc, không phải ranh giới bảo mật chống mã độc.
- Các bộ đếm hành vi bão hòa ở giới hạn ghi trong mã. Hồ sơ cuối chỉ có tối đa bốn giai đoạn trong một lượt. Đây là bounded teaching model, không phải kho phân tích lâu dài.
- `resetRun` xóa hồ sơ của lượt hiện tại và tăng `run`. Nếu cần lưu, adapter phải chụp và lưu bản tóm tắt theo chính sách riêng trước khi gọi; chương trình không lưu xuống đĩa.

```javascript
"use strict";
const assert = require("node:assert/strict");
const STAGES = Object.freeze([
  Object.freeze({id:"demo", kind:"demo", start:0, goal:1}),
  Object.freeze({id:"practice", kind:"puzzle", start:0, goal:1}),
  Object.freeze({id:"check", kind:"puzzle", start:0, goal:2}),
  Object.freeze({id:"transfer", kind:"puzzle", start:1, goal:3})
]);
const ENV_KEYS = [
  "focused", "paused", "worldReady", "inputReady",
  "presentationReady", "helpReady"
];
const clone = x => JSON.parse(JSON.stringify(x));
const next = x => {
  if (!Number.isSafeInteger(x) || x >= Number.MAX_SAFE_INTEGER) {
    throw new RangeError("identity exhausted");
  }
  return x + 1;
};
const capAdd = (x, n, cap) => Math.min(cap, x + n);

class Lesson {
  constructor(sessionId) {
    if (typeof sessionId !== "string" || !/^[A-Za-z0-9:_-]{1,64}$/.test(sessionId)) {
      throw new TypeError("unique session ID required");
    }
    this.sessionId = sessionId;
    this.run = 0;
    this.env = {
      focused:true, paused:false, worldReady:true, inputReady:true,
      presentationReady:true, helpReady:true
    };
    this.autoOffers = true;
    this.resetRun();
  }
  resetRun() {
    this.run = next(this.run);
    this.index = 0;
    this.records = [];
    this.attempt = 0;
    this.cueRevision = 0;
    this.prepareStage();
  }
  get stage() { return STAGES[this.index] ?? null; }
  invalidateCue() {
    this.cueRevision = next(this.cueRevision);
    this.cue = null;
    this.cueAcked = false;
    this.helpOpen = false;
  }
  prepareStage() {
    this.attempt = next(this.attempt);
    this.orientation = this.stage?.start ?? 0;
    this.failures = 0;
    this.rotations = 0;
    this.activeMs = 0;
    this.stalledMs = 0;
    this.stageSolutionSeen = false;
    this.stageSolutionRequested = false;
    this.stageAttempts = 1;
    this.invalidateCue();
  }
  canAct() {
    const e = this.env;
    return !!this.stage && e.focused && !e.paused && e.worldReady
      && e.inputReady && e.presentationReady;
  }
  opportunity() {
    return this.canAct() && this.stage.kind === "puzzle" && !this.helpOpen;
  }
  setEnv(patch) {
    if (!patch || typeof patch !== "object" || Array.isArray(patch)) {
      throw new TypeError("environment patch");
    }
    for (const [key,value] of Object.entries(patch)) {
      if (!ENV_KEYS.includes(key) || typeof value !== "boolean") {
        throw new TypeError("environment field");
      }
    }
    const changed = Object.entries(patch).some(([k,v]) => this.env[k] !== v);
    if (changed) {
      this.invalidateCue();
      Object.assign(this.env, patch);
    }
  }
  setAutoOffers(value) {
    if (typeof value !== "boolean") throw new TypeError("autoOffers");
    this.autoOffers = value;
  }
  tick(ms) {
    if (!Number.isSafeInteger(ms) || ms < 0 || ms > 1000) {
      throw new RangeError("tick must be integer milliseconds in [0,1000]");
    }
    if (this.opportunity()) {
      this.activeMs = capAdd(this.activeMs, ms, 1_000_000_000);
      this.stalledMs = capAdd(this.stalledMs, ms, 12_000);
    }
  }
  get offer() {
    return !!this.stage && this.stage.kind === "puzzle"
      && this.autoOffers && (this.stalledMs >= 6000 || this.failures >= 2);
  }
  get goalText() {
    if (!this.stage) return "Lượt hướng dẫn đã kết thúc.";
    if (this.stage.kind === "demo") return "Quan sát máng dẫn tới chậu.";
    return "Dẫn nước tới chậu được ghi nhãn; có thể thử lại miễn phí.";
  }
  requestHint(level) {
    if (![1,2].includes(level)) throw new RangeError("hint level");
    const e = this.env;
    if (!this.stage || this.stage.kind !== "puzzle" || !e.focused
        || !e.presentationReady || !e.helpReady) return null;
    this.invalidateCue();
    const turns = (this.stage.goal - this.orientation + 4) % 4;
    if (level === 2) this.stageSolutionRequested = true;
    this.cue = Object.freeze({
      session:this.sessionId, run:this.run, stage:this.stage.id, attempt:this.attempt,
      revision:this.cueRevision, level,
      text:level === 1
        ? "Xem mũi tên trên máng và nhãn chậu; có thể mở sơ đồ quy tắc."
        : "Từ vị trí hiện tại, xoay " + turns + " lần rồi chọn Thử dẫn nước."
    });
    this.helpOpen = true;
    return clone(this.cue);
  }
  ackHint(ticket) {
    if (!this.cue || this.cueAcked || !this.env.focused
        || !this.env.presentationReady || !this.env.helpReady
        || JSON.stringify(ticket) !== JSON.stringify(this.cue)) return false;
    this.cueAcked = true;
    if (this.cue.level === 2) this.stageSolutionSeen = true;
    return true;
  }
  closeHint() { this.invalidateCue(); }
  resetAttempt(failed) {
    const attempt = next(this.attempt);
    this.invalidateCue();
    this.attempt = attempt;
    this.stageAttempts = capAdd(this.stageAttempts, 1, 999_999);
    this.orientation = this.stage.start;
    if (failed) this.failures = capAdd(this.failures, 1, 999_999);
    this.stalledMs = 0;
    // activeMs, rotations and stageSolutionSeen are stage-wide, not reset here.
  }
  finishStage(outcome) {
    const s = this.stage;
    this.records.push({
      stage:s.id, outcome, attempts:this.stageAttempts, attemptToken:this.attempt,
      failures:this.failures, rotations:this.rotations,
      activeMs:this.activeMs,
      solutionRequested:this.stageSolutionRequested,
      solutionAcknowledged:this.stageSolutionSeen,
      evidence:outcome !== "solved" ? "no-solve-evidence"
        : this.stageSolutionSeen ? "supported-trace"
        : this.stageSolutionRequested ? "presentation-uncertain" : "independent-trace"
    });
    this.index += 1;
    this.prepareStage();
  }
  act(action) {
    if (!["continue","rotate","pump","retry","skip"].includes(action)) {
      throw new TypeError("unknown action");
    }
    if (!this.canAct()) return "blocked";
    const s = this.stage;
    if (action === "skip") {
      this.finishStage("skipped");
      return "skipped";
    }
    if (s.kind === "demo") {
      if (action !== "continue") return "not-applicable";
      this.finishStage("continued-demo");
      return "continued";
    }
    if (action === "continue") return "not-applicable";
    if (action === "retry") {
      this.resetAttempt(false);
      return "reset";
    }
    if (action === "rotate") {
      this.orientation = (this.orientation + 1) % 4;
      this.rotations = capAdd(this.rotations, 1, 999_999);
      this.stalledMs = 0;
      this.invalidateCue();
      return "rotated";
    }
    if (this.orientation !== s.goal) {
      this.resetAttempt(true);
      return "try-again";
    }
    this.finishStage("solved");
    return "solved";
  }
  snapshot() {
    return clone({
      session:this.sessionId, run:this.run, stage:this.stage?.id ?? "finished",
      orientation:this.orientation, goal:this.stage?.goal ?? null,
      attempt:this.attempt, stageAttempts:this.stageAttempts, failures:this.failures,
      rotations:this.rotations, activeMs:this.activeMs,
      stalledMs:this.stalledMs, offer:this.offer, helpOpen:this.helpOpen,
      solutionRequested:this.stageSolutionRequested,
      solutionAcknowledged:this.stageSolutionSeen,
      records:this.records, env:this.env
    });
  }
  summary() {
    return {
      finished:!this.stage,
      solved:this.records.filter(x => x.outcome === "solved").length,
      skipped:this.records.filter(x => x.outcome === "skipped").length,
      supported:this.records.filter(x => x.evidence === "supported-trace").length,
      independent:this.records.filter(x => x.evidence === "independent-trace").length,
      uncertain:this.records.filter(x => x.evidence === "presentation-uncertain").length
    };
  }
}

let checks = 0;
function eq(a,b) { assert.deepEqual(a,b); checks += 1; }
function bad(fn) { assert.throws(fn); checks += 1; }
let sessionCounter = 0;
function fresh() {
  const x = new Lesson("test-" + (++sessionCounter));
  x.act("continue"); return x;
}
function solve(x) {
  const n = (x.stage.goal - x.orientation + 4) % 4;
  for (let i=0;i<n;i++) eq(x.act("rotate"),"rotated");
  eq(x.act("pump"),"solved");
}

// A normal run: one supported success, then two without a solution cue.
const demo = fresh();
for (let i=0;i<5;i++) demo.tick(1000);
demo.tick(999); eq(demo.snapshot().offer,false);
demo.tick(1); eq(demo.snapshot().offer,true);
eq(demo.snapshot().helpOpen,false); // Offer never opens the panel by itself.
const hint = demo.requestHint(2);
eq(demo.snapshot().solutionAcknowledged,false);
eq(demo.ackHint(hint),true);
eq(demo.ackHint(hint),false);
demo.closeHint();
solve(demo); solve(demo); solve(demo);
eq(demo.summary(),{
  finished:true,solved:3,skipped:0,supported:1,independent:2,uncertain:0
});
eq(demo.act("pump"),"blocked");

// Ready/paused/reading gates do not create "stuck" time.
for (const key of ["focused","worldReady","inputReady","presentationReady"]) {
  const x=fresh(); x.setEnv({[key]:false}); x.tick(1000);
  eq(x.snapshot().activeMs,0);
  eq(x.act("rotate"),"blocked");
  x.setEnv({[key]:true}); x.tick(10); eq(x.snapshot().activeMs,10);
}
{
  const x=fresh(); x.setEnv({paused:true}); x.tick(1000);
  eq(x.snapshot().stalledMs,0); eq(x.act("pump"),"blocked");
  x.setEnv({paused:false});
  x.requestHint(1); x.tick(1000); eq(x.snapshot().activeMs,0);
  x.closeHint(); x.tick(1000); eq(x.snapshot().activeMs,1000);
  x.setAutoOffers(false);
  for(let i=0;i<10;i++) x.tick(1000);
  eq(x.snapshot().offer,false);
  eq(x.requestHint(1) !== null,true); // Manual help remains available.
}

// Failures/retries do not erase a previously acknowledged solution.
{
  const x=fresh(), h=x.requestHint(2);
  eq(x.ackHint(h),true); x.closeHint();
  eq(x.act("pump"),"try-again");
  eq(x.snapshot().solutionAcknowledged,true);
  eq(x.act("pump"),"try-again");
  eq(x.snapshot().offer,true);
  eq(x.act("retry"),"reset");
  solve(x);
  eq(x.snapshot().records[1].evidence,"supported-trace");
}
{
  const x=fresh(), h=x.requestHint(2);
  x.act("retry"); eq(x.ackHint(h),false);
  solve(x);
  eq(x.snapshot().records[1].evidence,"presentation-uncertain");
  // A requested solution with no valid acknowledgement is not independent evidence.
}

// Old, changed, or unavailable presentations cannot acknowledge new evidence.
for (const change of [
  x=>x.act("rotate"), x=>x.act("skip"),
  x=>x.setEnv({focused:false}), x=>x.setEnv({helpReady:false}),
  x=>x.resetRun()
]) {
  const x=fresh(), h=x.requestHint(2);
  change(x); eq(x.ackHint(h),false);
}
{
  const x=fresh(), h=x.requestHint(2);
  const forged={...h,level:1}; eq(x.ackHint(forged),false);
  eq(x.ackHint(h),true);
  const snap=x.snapshot(); snap.env.paused=true;
  eq(x.snapshot().env.paused,false);
  x.setEnv({helpReady:false}); eq(x.requestHint(2),null);
}
{
  const x=fresh();
  const before=x.snapshot();
  bad(()=>x.setEnv({focused:false, typo:true}));
  eq(x.snapshot(),before);
  for(const ms of [-1,1001,NaN,Infinity,1.5]) bad(()=>x.tick(ms));
  bad(()=>x.act("win")); bad(()=>x.requestHint(3));
  eq(x.snapshot(),before);
}

// Repeating a success cannot advance the next stage without solving its layout.
{
  const x=fresh(); solve(x);
  eq(x.snapshot().stage,"check");
  eq(x.act("pump"),"try-again");
  eq(x.snapshot().stage,"check");
  eq(x.summary().solved,1);
}

{
  const a=fresh(), b=fresh(), h=a.requestHint(2);
  b.requestHint(2); eq(b.ackHint(h),false);
  bad(()=>new Lesson(""));
}

// All four logical orientations, bounded run history, predictable replay.
for(let r=0;r<200;r++) {
  const x=fresh();
  for(let k=0;k<3;k++) {
    const before=x.snapshot().stage;
    for(let n=0;n<4;n++) eq(x.act("rotate"),"rotated");
    eq(x.snapshot().orientation,x.stage.start);
    eq(x.snapshot().stage,before);
    solve(x);
  }
  eq(x.summary().solved,3);
  eq(x.snapshot().records.length,4);
  const old=x.requestHint(2); eq(old,null);
  x.resetRun();
  eq(x.snapshot().records.length,0);
  eq(x.summary().finished,false);
}
{
  const x=new Lesson("skip-run");
  for(let n=0;n<4;n++) eq(x.act("skip"),"skipped");
  eq(x.summary(),{
    finished:true,solved:0,skipped:4,supported:0,independent:0,uncertain:0
  });
}
console.log(JSON.stringify({
  summary:demo.summary(),
  evidence:demo.snapshot().records.map(x=>[x.stage,x.evidence]),
  checks
},null,2));


```

## 9. Đọc kết quả: kiểm thử hợp đồng, không kiểm thử trí óc con người

### 9.1. Kết quả của lượt minh họa

Chạy nguyên chương trình cho đầu ra:

```json
{
  "summary": {
    "finished": true,
    "solved": 3,
    "skipped": 0,
    "supported": 1,
    "independent": 2,
    "uncertain": 0
  },
  "evidence": [
    ["demo", "no-solve-evidence"],
    ["practice", "supported-trace"],
    ["check", "independent-trace"],
    ["transfer", "independent-trace"]
  ],
  "checks": 6279
}
```

Khoảng trắng của JSON không ảnh hưởng ý nghĩa. `checks` đếm số assertion được gọi; không phải 6.279 người chơi hay 6.279 cơ chế. Vòng lặp 200 lần chủ yếu kiểm tra tính ổn định của cùng một họ chuyển trạng thái. Nó không tạo độ đa dạng hành vi tương đương 200 người.

Dấu vết chính:

1. `fresh()` tạo một instance mới và chọn tiếp tục ở `demo`. Hồ sơ đầu không có bằng chứng giải.
2. Năm giây cộng 999 ms cơ hội chưa chạm ngưỡng lời mời.
3. Thêm 1 ms đạt 6.000 ms: `offer=true`, nhưng `helpOpen=false`. Không có hộp thoại nào tự bật.
4. Cấp 2 được yêu cầu. Trước ack, `solutionAcknowledged=false`.
5. Ack đúng ticket được chấp nhận một lần. Ack lặp trả `false`.
6. Test xoay tới hướng đích và thử nước; `practice` được ghi `supported-trace`.
7. Hai giai đoạn tiếp theo giải mà không yêu cầu cấp 2, nên có nhãn `independent-trace` theo phạm vi của mô hình.

### 9.2. Những invariant quan trọng

**Không chuyển giai đoạn do UI tự báo hoàn tất.** Chỉ nhánh `pump` đúng hướng hoặc hành động rõ ràng `skip/continue` gọi kết thúc giai đoạn. Mã ví dụ không có sự kiện “đã xem hint” làm tự giải puzzle.

**Không nhân đôi tiến triển vì bấm lại.** Sau một lần giải, trạng thái đầu của giai đoạn sau khác trạng thái đã giải. Một lần `pump` thừa không giải giai đoạn mới. Đây không phải cơ chế chống trùng thông điệp mạng; adapter gameplay phân tán vẫn cần ID và giao thức riêng.

**Không xóa lịch sử lời giải khi thử lại.** `stageSolutionSeen` và `stageSolutionRequested` tồn tại suốt giai đoạn. Nếu người chơi xem lời giải ở lần thử đầu rồi thử lại, lần giải sau vẫn có ngữ cảnh hỗ trợ. Một lần thử mới không tự xóa ký ức của con người.

**Không tự biến thiếu ack thành độc lập.** Nếu lời giải đã được yêu cầu nhưng ack bị mất hoặc lỗi thời, kết quả vẫn là `presentation-uncertain`. Đối với một phân tích tác dụng của gợi ý, nhóm này cần được báo riêng.

**Không tính pause và đọc trợ giúp thành thời gian kẹt.** Đây là quy tắc chính sách đã chọn; nếu bản engine làm khác, số liệu engine không so trực tiếp với mô hình này.

**Không cho snapshot trả về làm cửa sửa trạng thái.** Test sửa `snap.env.paused` rồi xác nhận instance không đổi. Tuy vậy, các property nội bộ của class vẫn công khai trong JavaScript; mục tiêu là minh họa ranh giới adapter, không cung cấp cơ chế chống can thiệp.

### 9.3. Trường hợp biên đã được thử và chưa được thử

Được thử bằng assertion:

- Ngưỡng 5.999/6.000 ms.
- Focus, pause, tài nguyên, input và trình bày chưa sẵn sàng.
- Đọc gợi ý, tắt lời mời tự động và mở trợ giúp thủ công.
- Gợi ý chưa xác nhận, xác nhận lặp và ticket bị sửa.
- Xoay, thử lại, bỏ qua, reset lượt hoặc đổi môi trường trước khi ack.
- Callback thuộc session khác.
- Bốn vòng hướng quay trở lại cùng trạng thái.
- Snapshot bị bên ngoài sửa và input không hợp lệ.
- Hoàn thành tất cả puzzle hoặc bỏ qua toàn bộ.
- Lịch sử không phát triển vô hạn trong một lượt cố định bốn giai đoạn.

Chưa được thử trong chương trình:

- Mũi tên có dễ đọc trên nền thực tế hay không.
- Nhãn có đủ nghĩa khi dùng narration hay không.
- Nút mở trợ giúp có nhận focus đúng trên tay cầm hay không.
- Mô phỏng nước trong engine có khớp hướng logic hay không.
- Khả năng điều khiển bằng thiết bị thay thế.
- Sự hiểu quy tắc, khả năng ghi nhớ sau một ngày hoặc sự thú vị.
- Đồng bộ nhiều người chơi, lưu/khôi phục phiên, crash recovery.
- Giới hạn số an toàn sau một thời gian vận hành không thực tế.
- Render Mermaid hay kết quả thị giác của bất kỳ bố cục nào.

Tài liệu không coi các khoảng trống này là PASS. Chúng là các mục cần có bằng chứng ở lớp tương ứng.

## 10. Tích hợp vào engine mà không để tutorial điều khiển sai gameplay

### 10.1. Phân vai các thành phần

Một kiến trúc nhỏ có thể gồm:

- **PuzzleController:** sở hữu trạng thái máng, đường nước và kết quả giải theo luật thế giới.
- **InputRouter:** biến thiết bị thành action, quản lý focus và cạnh nhấn.
- **TutorialDirector:** chọn mục tiêu, đọc kết quả và quyết định lời mời trợ giúp.
- **HintPresenter:** dựng text/icon/narration theo preference, xác nhận ticket theo hợp đồng trình bày.
- **ProgressStore:** lưu những gì được phép giữ qua session, theo phiên bản nội dung.
- **TelemetryAdapter:** ghi sự kiện tối thiểu khi có sự đồng ý và mục đích rõ ràng.

Mã một class ở trên gộp puzzle và director để bài chạy độc lập. Khi tách, đừng chuyển quyền xác nhận `solved` sang presenter. Presenter cũng không nên tự đặt hướng máng bằng cách sửa field trong director.

### 10.2. Kết nối bằng sự kiện đã xác nhận

Trong Godot, signal là cơ chế để một node phản ứng khi node khác phát một sự kiện. Có thể dùng signal đã đặt tên rõ như `route_confirmed` hoặc `attempt_rejected` để giảm liên kết trực tiếp giữa UI và puzzle. Signal tự nó không xác nhận tính đúng đắn hoặc bảo đảm giao dịch; nguồn phát vẫn phải là thành phần sở hữu luật. [Godot 4.5: Using signals](https://docs.godotengine.org/en/4.5/getting_started/step_by_step/signals.html).

Payload nên chứa ít nhất:

- Instance/generation của puzzle.
- Giai đoạn hoặc challenge ID.
- Revision của trạng thái được xác nhận.
- Kết quả và nguyên nhân có thể diễn giải.
- Mã định danh kết quả nếu adapter có thể giao lặp.

Một signal `animation_finished` có ích cho trình bày nhưng không thay `route_confirmed`. Có thể animation bị bỏ qua, bị đổi tốc độ, không chạy trong headless test hoặc cùng một animation dùng cho nhiều kết quả.

### 10.3. Gợi ý input theo mapping hiện tại

Godot `InputMap` quản lý action và các `InputEvent` gắn với action, có các phương thức đọc/sửa danh sách gán. Vì vậy, prompt nên được tạo từ lớp action/glyph hiện tại, không nhúng một mã phím cố định vào text dịch. Các nhãn sự kiện thô chưa chắc đã là chuỗi phù hợp cho người chơi; lớp trình bày cần xử lý thiết bị và bản địa hóa. [Godot 4.5: InputMap](https://docs.godotengine.org/en/4.5/classes/class_inputmap.html).

Khi đổi mapping trong lúc gợi ý đang mở:

1. Không đổi ý nghĩa quy tắc nước.
2. Tăng revision trình bày hoặc dựng lại nội dung cần glyph mới.
3. Hủy ticket cũ nếu nó không còn đại diện cho nội dung đang dùng.
4. Tránh để nút vừa dùng chốt mapping trở thành một lần `pump`.
5. Kiểm tra cả đường mở lại hướng dẫn và đường khôi phục input.

Không ghi “sai nút 10 lần” thành “không hiểu cơ chế” trước khi xác nhận mapping và focus.

### 10.4. Pause và clock là một hợp đồng riêng

Trong Godot, `SceneTree.paused` và process mode quyết định phần xử lý của node. Tài liệu cũng nêu signal vẫn có thể gọi hàm kết nối khi node không đang process. Do đó, director không nên dựa duy nhất vào việc một timer đã dừng để tin mọi callback cũng dừng. Hãy kiểm tra ngữ cảnh/puzzle generation ở đầu callback. [Godot 4.5: Pausing games and process mode](https://docs.godotengine.org/en/4.5/tutorials/scripting/pausing_games.html).

Với game chơi đơn, một bảng hướng dẫn do người chơi mở có thể pause simulation nhưng để UI tiếp tục xử lý. Với một phiên chia sẻ, bảng cục bộ có thể không pause thế giới. Khi đó:

- Đặt nhân vật ở vùng đọc an toàn hoặc cho tùy chọn khác phù hợp luật.
- Không tuyên bố “đồng hồ đã dừng” nếu chỉ HUD ngừng đếm.
- Tính lại tính hợp lệ của gợi ý khi thế giới thay đổi phía sau.
- Phân biệt clock của simulation, UI và thời lượng đo trong báo cáo.
- Không giả định cùng một chính sách được dùng cho mọi chế độ.

### 10.5. Lưu tiến triển nhưng không lưu một kết luận quá mạnh

Một bản ghi thực dụng có thể giữ:

- Phiên bản bài hướng dẫn.
- Giai đoạn đã hoàn thành/bỏ qua.
- Các mục mục tiêu được phép xem lại.
- Loại hỗ trợ được yêu cầu/xác nhận nếu cần cho chức năng và có chính sách dữ liệu.
- Trạng thái thế giới tối thiểu để khôi phục hợp lệ.

Không cần lưu mọi frame input. Không lưu một flag `knows_everything=true` chỉ vì một chậu nhận nước. Nếu bản cập nhật đổi quy tắc xoay, việc giữ flag “đã xong tutorial cũ” không chứng minh người chơi biết quy tắc mới. Có thể cho một recap ngắn chủ động mở hoặc một biến thể thử tự chọn, thay vì xóa hết tiến triển và buộc học lại.

Chương trình không cài schema lưu. Nếu dùng bài để luyện checkpoint, phải xác nhận việc khôi phục trả lại được puzzle, inventory, input và trình bày tương thích; chỉ lưu hướng máng chưa chắc đủ.

## 11. Kiểm tra thiết kế bằng người chơi, không ép người chơi xác nhận thiết kế

### 11.1. Tách ba câu hỏi nghiên cứu

1. **Khả năng thao tác:** người chơi có tìm, đọc và thực hiện được hành động không?
2. **Hiểu quan hệ:** họ có dự đoán hoặc giải thích được thay đổi theo quy tắc không?
3. **Chuyển giao:** họ có vận dụng được quan hệ ở biến thể mới không?

Không gộp ba câu này vào một điểm “tutorial quality”. Một người không thực hiện được thao tác do input có thể vẫn giải thích đúng quan hệ. Một người thao tác nhanh có thể đang dùng mẹo. Một người chọn trợ giúp có thể đang muốn tiết kiệm thời gian chứ không phải bị mắc kẹt.

### 11.2. Kịch bản quan sát nhỏ

Chuẩn bị:

- Bản dựng và phiên bản nội dung cố định.
- Tùy chọn tiếp cận có thể chọn trước khi thử.
- Một tình huống luyện và một biến thể chưa hiện lời giải cụ thể.
- Quyền dừng, nghỉ, bỏ qua hoặc hỏi trợ giúp.
- Mẫu ghi điều đã quan sát, tách khỏi diễn giải của người quan sát.

Cho người chơi tự thử. Nếu cần nghĩ thành tiếng, giải thích đây là một phương pháp quan sát có thể làm đổi cách họ chơi; không dùng thời gian của buổi này như số đo tốc độ tự nhiên. Không đứng bên cạnh liên tục nhắc “nhìn cái mũi tên kia” rồi ghi là hoàn thành độc lập.

Sau phần thử, có thể hỏi:

- “Bạn nghĩ điều gì làm nước tới chậu?”
- “Nếu hướng đầu của máng khác đi một bước thì bạn sẽ thử gì?”
- “Phản hồi nào giúp bạn biết lần thử chưa đúng?”
- “Có thông tin nào bạn biết là tồn tại nhưng không đọc hoặc thao tác được?”

Câu hỏi nên cho người chơi nói theo cách hiểu của họ, không chỉ đồng ý với lời giải bạn đọc sẵn. Không yêu cầu họ chịu đựng khó chịu để hoàn thành thử nghiệm.

### 11.3. Ghi dữ liệu đủ để điều tra

Một schema quan sát tối thiểu, tùy phạm vi đồng ý:

| Trường | Ý nghĩa | Rủi ro diễn giải |
|---|---|---|
| Build/challenge version | Biết đang thử luật/bố cục nào | Gộp các bản khác nhau có thể tạo kết luận giả |
| Gameplay-ready và input-ready | Có cơ hội thực hiện hay chưa | “Đã vào scene” chưa chắc được chơi |
| Thời gian cơ hội | Miền thời gian đã công bố | Không phải thời gian chú ý hoặc thời gian học |
| Kết quả solve/skip/stop/not-ready | Những kết quả khác nhau | Không biến stop hoặc not-ready thành thất bại |
| Gợi ý requested/acknowledged | Nội dung nào được yêu cầu/xác nhận | Ack không chứng minh hiểu |
| Retry/failure loại nào | Bơm sai khác thử lại chủ động | Không quy mọi reset thành lỗi |
| Điều kiện input/presentation | Cài đặt và rào cản liên quan | Không suy chẩn đoán hay đặc điểm nhạy cảm |
| Ghi chú quan sát | Sự kiện có thời điểm cụ thể | Không chép giả định tâm lý như sự thật |

Báo số lượng mẫu của từng nhóm. Với mẫu nhỏ, một thay đổi tỉ lệ lớn có thể chỉ là một người. Không công bố đoạn ghi hình, dữ liệu nhận dạng hay chi tiết không cần thiết chỉ để chứng minh một lần thử; tuân thủ mục đích, phạm vi đồng ý và quyền rút lại.

### 11.4. Chọn cách sửa tương ứng với bằng chứng

- **Không thấy điểm tương tác:** sửa bố cục, tương phản, nhãn, khoảng cách hoặc đường truy cập.
- **Thấy nhưng không biết hành động:** sửa prompt action, mapping và ví dụ tương tác.
- **Thao tác được nhưng đoán ngẫu nhiên:** tăng khả năng đọc quan hệ và phản hồi, không nhất thiết thêm nhiều chữ.
- **Giải bài mẫu nhưng sai biến thể:** kiểm tra liệu ví dụ có vô tình dạy một chuỗi thay vì quy tắc.
- **Hiểu nhưng không đủ thời gian:** xét lại mục tiêu thời gian và tùy chọn, không coi đó là lỗi suy luận.
- **Liên tục cần lời giải vì nước hiển thị sai:** sửa luật/trình bày trước, không huấn luyện người chơi bỏ qua thông tin game.

GDC có bài trình bày của Asher Vollmer về việc chuẩn bị, dạy và quan sát khi tutorial hóa cơ chế mới. Trang chương trình xác nhận phạm vi đó; chuỗi, mã và số liệu nhà kính trong bài này là một bài tập độc lập, không phải bản sao thuật toán từ bài nói. [GDC: Prime, Teach, Observe](https://www.gdcvault.com/play/1020512/Prime-Teach-Observe-Tutorializing-Innovative).

### 11.5. Giới hạn thời gian của trợ giúp khác với thử thách gameplay

Thông báo mục tiêu và hướng dẫn không nên bị buộc biến mất chỉ vì hết một khoảng đọc mặc định. Khi cần, cho người chơi kiểm soát hoặc xem lại. XAG 116 phân biệt thời hạn UI không phải cơ chế chơi cốt lõi với giới hạn vốn thuộc gameplay. Điều đó không có nghĩa mọi thử thách thời gian đều bị cấm, cũng không có nghĩa mọi tutorial tự hết thời gian đều hợp lý. [Xbox XAG 116: Time limits](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-116-time-limits).

Ở ví dụ, 6.000 ms chỉ mở khả năng hiện lời mời; nó không giải tự động, không kết thúc màn và không làm mất cơ hội. Người chơi không cần đọc hay chấp nhận lời mời trước một deadline.

## Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân có thể kiểm tra | Cách sửa có thể thực hiện |
|---|---|---|
| Người chơi đóng bảng rồi đứng yên | Hướng dẫn nói input nhưng không nói quan hệ/mục tiêu | Thêm mục tiêu bền vững và tình huống cho thấy hành động làm đổi điều gì |
| Qua màn mẫu nhưng không qua biến thể | Bài đầu thưởng cho một chuỗi cố định | Đổi trạng thái đầu/đích, chấp nhận mọi lời giải hợp lệ, hỏi dự đoán sau khi chơi |
| Càng sai càng phải đi lại xa | Điểm thử lại đặt trước một đoạn không liên quan | Đưa checkpoint hoặc reset cục bộ sát quan hệ cần học, giữ preference |
| Báo “đã xem hướng dẫn” khi vừa mở UI | Đánh đồng request, dựng node và trình bày | Có ticket/ack rõ nghĩa; nếu thiếu bằng chứng giữ nhóm chưa chắc |
| Lời giải hai lần xoay hiện sau khi đã xoay | Callback không gắn attempt/revision | Vô hiệu ticket khi trạng thái thay đổi; dựng lại gợi ý từ snapshot hiện tại |
| Bảng trợ giúp tự cướp thao tác đang giữ | Dùng một cạnh input cho nhiều context | Lời mời không modal; khi mở UI thật, đổi context và có release barrier |
| Nhắc liên tục khi người chơi đọc chậm | Đếm wall time và không biết panel đang mở | Chỉ đếm miền cơ hội đã định nghĩa; có tắt lời mời và trợ giúp thủ công |
| Người dùng chữ lớn bị gắn “cần lời giải” | Gộp accessibility với solution assist | Tách loại kênh/điều khiển khỏi nội dung tiết lộ quy tắc |
| Thử lại xóa lịch sử trợ giúp | Bằng chứng chỉ gắn attempt cuối | Giữ mức hỗ trợ theo giai đoạn; delayed transfer là dữ kiện mới, không xóa hồi tố |
| Skip được báo “100% đã hiểu” | Tiến triển trải nghiệm và bằng chứng học dùng chung flag | Ghi outcome riêng; mở nội dung theo chính sách nhưng không chế thành công |
| UI pause nhưng sự kiện cũ vẫn giải puzzle | Chỉ dừng timer, không kiểm tra generation | Đặt quyền xác nhận ở gameplay và kiểm tra ID/lượt trước xử lý |
| Bài kiểm tra “khó hơn” không biết khó ở đâu | Đổi camera, thời gian, số máng và input cùng lúc | Ghi vector yêu cầu, đổi một giả thuyết chính mỗi vòng thử |
| Kết quả số học đúng nhưng người chơi không biết nước đã reset | Logic và animation phản hồi không cùng contract | Kiểm tra bản engine bằng hành động sai cụ thể, giữ thông báo trạng thái reset |
| 100% pass trong test được coi là hiệu quả giáo dục | Test biết trước `goal`, không có người đọc hình | Giữ assertion cho hợp đồng; thu bằng chứng sử dụng/hiểu/chuyển giao riêng |

Các nguyên nhân trong bảng là giả thuyết điều tra, không phải cách gán lỗi tự động cho người chơi. Để kiểm tra, hãy ghi lại một trình tự cụ thể rồi tái hiện ở lớp tương ứng.

## Bài thực hành

Mỗi bài dưới là một ca độc lập. Khi tính trạng thái, tạo instance/lượt mới theo dữ kiện bài đó. Không cộng dồn thao tác hoặc gợi ý từ bài khác.

### Bài 1 — Viết một chuỗi dạy mà không tăng mọi biến

Bạn có một mechanic mới: xoay máng theo bốn hướng, rồi thử dẫn nước tới chậu. Input “Tương tác” và đi bộ đã quen. Tình huống mẫu có một máng, không có đồng hồ và thử lại miễn phí.

Hãy nộp một bảng bốn hàng: quan sát, luyện tập, kiểm tra gần, chuyển giao. Mỗi hàng cần nêu:

- Quyết định người chơi thực hiện.
- Điều kiện được giữ.
- Dữ kiện thay đổi có chủ đích.
- Kết quả nào đủ để đi tiếp.
- Kết luận nào không được suy ra.

Không được dùng việc tắt chữ lớn, phụ đề hoặc input thay thế như cách tăng độ khó. Viết thêm một phép quan sát có thể bác bỏ giả thuyết “người chơi hiểu quan hệ hướng”.

### Bài 2 — Lời giải đã yêu cầu nhưng callback tới muộn

Tạo một `Lesson("exercise-2")` rồi gọi `act("continue")` để vào `practice`. Tất cả môi trường mặc định. Sau đó chạy đúng thứ tự:

1. `act("pump")` khi chưa xoay.
2. `h = requestHint(2)`.
3. `act("retry")`.
4. `ackHint(h)`.
5. `act("rotate")`.
6. `act("pump")`.

Hãy xác định:

- Kết quả từng hành động gameplay.
- Ack có được chấp nhận không.
- Giai đoạn sau bước cuối.
- `failures`, `rotations`, `attempts` của record `practice`.
- `solutionRequested`, `solutionAcknowledged` và nhãn evidence của record đó.

Không dùng `snapshot().failures` ở giai đoạn mới để trả lời số lỗi của giai đoạn cũ.

### Bài 3 — Chỉ tính miền thời gian cơ hội

Tạo một instance mới và vào `practice`. Chưa xoay hay bơm. Làm như sau:

- Gọi `tick(1000)` bốn lần.
- Đặt `paused=true`; gọi `tick(1000)` bảy lần.
- Đặt `paused=false`.
- Mở `requestHint(1)` và ack ticket hợp lệ.
- Gọi `tick(1000)` mười lần khi trợ giúp vẫn mở.
- Đóng trợ giúp.
- Gọi `tick(1000)` rồi `tick(999)`.
- Chụp trạng thái; sau đó gọi `tick(1)` và chụp lại.
- Tắt `autoOffers`, rồi yêu cầu gợi ý cấp 1 thủ công.

Tính `activeMs`, `stalledMs`, `offer` tại hai lần chụp. Sau khi tắt tự động, trợ giúp thủ công có còn dùng được không? Vì sao không được diễn giải tổng 23.000 ms gọi tick thành thời gian người chơi không hiểu cơ chế?

### Bài 4 — Phân loại bốn ca hỗ trợ

Mỗi ca bắt đầu từ `practice` mới, cùng `start=0, goal=1`. Cuối mỗi ca, xoay đủ để về goal rồi `pump`.

- **A:** `helpReady=false`, gọi `requestHint(2)`; sau đó `helpReady=true` rồi giải.
- **B:** yêu cầu cấp 2 hợp lệ; không ack; thử lại; ack ticket cũ; rồi giải.
- **C:** yêu cầu cấp 2; ack hợp lệ; thử lại; rồi giải.
- **D:** yêu cầu cấp 1; ack hợp lệ; đóng trợ giúp; rồi giải.

Nộp bảng `requested`, `acknowledged`, `evidence` của mỗi ca. Có được dùng ca D để chứng minh người chơi không cần bất kỳ hỗ trợ nào không? Nếu cấp 1 của bản engine sau này chỉ thẳng hướng đúng, cần sửa hợp đồng nào?

### Bài 5 — Một sự kiện cũ không thuộc mọi màn

Tạo `Lesson("exercise-5-A")`, vào `practice` và yêu cầu `h=requestHint(2)`. Không ack. Tiếp theo xoay một lần và thử nước, rồi gọi `ackHint(h)`. Sau đó gọi `resetRun()` và lại gọi `ackHint(h)`.

Tạo instance khác `Lesson("exercise-5-B")`, vào `practice`, yêu cầu cấp 2 của instance mới; thử đưa `h` từ instance A vào `ackHint` của instance B.

Nêu kết quả ba lần ack cũ, nhãn evidence của `practice` ở A trước khi reset và lý do ID session phải do chủ phiên cấp khác nhau. Viết một quy tắc cho adapter về thời điểm ack, đồng thời nêu vì sao quy tắc đó vẫn không chứng minh một người đã đọc hiểu.

### Bài 6 — Không gộp bỏ qua, dừng và chưa sẵn sàng

Đây là dữ liệu giả định, không có người tham gia thật. Có tám hàng A–H:

| Hàng | Tình huống | Kết quả | Lời giải cấp 2 | Ghi chú |
|---|---|---|---|---|
| A | Có cơ hội, đã thử | Giải xong | Không yêu cầu | 32 giây cơ hội |
| B | Có cơ hội, đã thử | Giải xong | Ack hợp lệ | 55 giây cơ hội |
| C | Có cơ hội, đã thử | Giải xong | Request nhưng thiếu ack | 48 giây cơ hội |
| D | Có cơ hội, đã thử | Tự chọn dừng trước khi giải | Không yêu cầu | 20 giây cơ hội |
| E | Chọn bỏ qua trước khi thử | Bỏ qua | Không yêu cầu | Không có attempt |
| F | Input chưa sẵn sàng | Không bắt đầu | Không yêu cầu | Rào cản bản dựng |
| G | Có cơ hội, đã thử | Giải xong | Không yêu cầu trong hệ thống | Người quan sát đã chỉ lời giải trực tiếp |
| H | Rút dữ liệu khỏi phân tích theo phạm vi đồng ý | Không đưa vào tính toán | Không đưa vào tính toán | Dữ liệu giả định phải được loại theo đề |

Hãy báo:

1. Số hàng còn trong phạm vi phân tích.
2. Số hàng có cơ hội và thực sự thử; số giải xong trong nhóm đó.
3. Số bỏ qua, dừng và chưa sẵn sàng, giữ từng loại riêng.
4. Số dấu vết được mã chương trình gọi independent/supported/uncertain trong bốn hàng giải xong.
5. Vì sao G không thể được diễn giải là hoàn thành không dùng lời giải, dù không có request trong chương trình.
6. Một bước sửa bản dựng và một phép kiểm tra lại cho vòng thử sau.

<details>
<summary>Đáp án và hướng tự đối chiếu sáu bài</summary>

**Bài 1 — Bảng đầu ra mẫu.** Các cài đặt tiếp cận, input action và phản hồi nhất quán được giữ trong cả bốn hàng; chúng không phải biến tạo độ khó.

| Tình huống | Quyết định và dữ kiện đổi | Điều kiện giữ ổn định | Đủ để đi tiếp | Không được suy ra |
|---|---|---|---|---|
| Quan sát | Chủ động xem quan hệ hoặc chọn tiếp tục | Một máng, không đồng hồ, có thể xem lại | Tiếp tục hoặc bỏ qua, ghi outcome riêng | Đã xem/đã hiểu chỉ từ đóng UI |
| Luyện tập | Chọn hướng trong ca 0→1 rồi thử nước | Input quen, thử lại miễn phí, lời giải theo yêu cầu | Gameplay xác nhận chậu nhận nước hoặc người chơi bỏ qua | Dùng hỗ trợ là thiếu năng lực |
| Kiểm tra gần | Chọn hướng cho đích 2 thay vì 1 | Một máng, đầu 0, cùng camera và luật reset | Giải hợp lệ hoặc skip, giữ lịch sử hỗ trợ | Một lần giải không yêu cầu lời giải là đã làm chủ |
| Chuyển giao | Đọc lại quan hệ từ đầu 1 tới đích 3 | Cùng quy tắc xoay/thử và hỗ trợ tiếp cận | Giải hợp lệ hoặc skip; outcome không trộn nhau | Vận dụng được ở mọi màn hoặc mọi thời điểm |

**Bài 1.** Một phương án hợp lệ là cho xem quan hệ xoay–hướng trong demo nhưng không tính giải; practice 0→1 có lời giải chủ động; check 0→2 giữ số máng, camera, input và thử lại; transfer 1→3 đổi dữ kiện hướng đầu/đích. Điều kiện chuyển của puzzle là tuyến nước được gameplay xác nhận; bỏ qua là outcome riêng. Không suy “đã hiểu” từ đóng bảng hoặc “không thể học” từ mở trợ giúp. Quan sát bác bỏ có thể là người chơi xoay đúng ở practice nhưng ở một biến thể khác vẫn lặp lại chuỗi cũ dù mũi tên cho kết quả khác. Không cần kết luận về năng lực; hãy xem lại cách tín hiệu và quy tắc được trình bày.

**Bài 2.** `pump` đầu trả `try-again`: failures lên 1, hướng reset về 0. Yêu cầu gợi ý tạo ticket có số lần xoay là 1. `retry` trả `reset` và đổi attempt/revision. Ack cũ trả `false`. `rotate` trả `rotated`, hướng thành 1; `pump` trả `solved` và sang `check`. Record practice có `failures=1`, `rotations=1`, `attempts=3`: lần vào giai đoạn, lần sau bơm sai và lần retry chủ động. `solutionRequested=true`, `solutionAcknowledged=false`, evidence là `presentation-uncertain`. Token `attemptToken` là định danh toàn lượt, không phải số lần thử của một giai đoạn. Record cũ nằm ở vị trí 1 vì vị trí 0 là demo.

**Bài 3.** Bốn tick đầu cho 4.000 ms. Bảy tick pause và mười tick mở trợ giúp không tăng bộ đếm cơ hội. Sau đóng, thêm 1.000+999 ms cho `activeMs=5999`, `stalledMs=5999`, `offer=false`. Thêm 1 ms cho cả hai là 6.000, `offer=true`. Tắt tự động làm offer không hiện nhưng `requestHint(1)` thủ công vẫn tạo ticket nếu các điều kiện UI sẵn sàng. Chuỗi có 21.000 ms gọi tick trước ba tick cuối và 23.000 ms tổng sau tick 1; không thể gọi nó là thời gian không hiểu. Pause và đọc trợ giúp có ý nghĩa khác; chương trình cũng không đo sự chú ý.

**Bài 4.**

| Ca | requested | acknowledged | evidence |
|---|---|---|---|
| A | false | false | independent-trace |
| B | true | false | presentation-uncertain |
| C | true | true | supported-trace |
| D | false đối với cấp 2 | false đối với cấp 2 | independent-trace |

Ca A yêu cầu bị từ chối khi help chưa sẵn sàng, nên chưa có ticket lời giải hợp lệ. Ca B không bị đổi thành độc lập chỉ vì callback mất. Ca C giữ lịch sử đã xác nhận xuyên retry. Ca D vẫn có hướng dẫn quy tắc cấp 1 và có thể dùng input/nhãn tiếp cận; nhãn chỉ nói không yêu cầu lời giải cụ thể theo quy ước. Nếu cấp 1 tiết lộ hướng đúng, phải đổi phân loại nội dung/hỗ trợ, test và cách đọc số liệu, không chỉ đổi tên hiển thị.

**Bài 5.** Ba ack cũ đều `false`: xoay đã vô hiệu revision trước khi giải, reset đổi run, instance khác có session ID khác. Trước reset, record practice là `presentation-uncertain` vì đã yêu cầu lời giải nhưng không có ack hợp lệ. Adapter có thể ack khi nội dung tương ứng thật sự gắn vào ngữ cảnh hiển thị/narration theo một hợp đồng đã công bố, trước khi coi ticket đó hoàn thành. Tuy nhiên, hoàn tất hợp đồng render hoặc enqueue narration không đo tri giác hoặc hiểu biết. Nếu tái sử dụng session ID cho hai instance cùng token, cơ chế nhận dạng không còn đủ; chủ phiên phải tránh việc đó. Sau reset, records của lượt cũ bị xóa theo phạm vi mô hình, không còn để đọc trực tiếp.

**Bài 6.** Loại H theo đề, còn 7 hàng. Có 5 hàng thực sự thử trong điều kiện có cơ hội: A, B, C, D, G. Bốn hàng giải xong: A, B, C, G, tức 4/5 về kết quả thao tác trong mẫu giả định này. E là 1 bỏ qua; D là 1 tự dừng; F là 1 không sẵn sàng. Không đổi chúng thành ba lần “học thất bại”. Trong bốn hàng giải, mã có thể gắn independent cho A và G, supported cho B, uncertain cho C. G có lời giải ngoài hệ thống nên không thể dùng nhãn mã làm bằng chứng không hỗ trợ. A cũng chỉ là một quan sát trong một điều kiện, chưa chứng minh làm chủ. Một sửa đổi cần thiết là khắc phục input-ready ở F; vòng sau tái hiện với thiết bị đó. Một kiểm tra thiết kế khác là dùng biến thể chưa hiện lời giải, không để người quan sát vô tình chỉ đường, và hỏi dự đoán sau hành động.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao đóng một bảng điều khiển không đủ để đánh dấu hiểu cơ chế?
2. Khi nào một thay đổi “khó hơn” thực ra đang thay đổi kỹ năng được kiểm tra?
3. Vì sao vừa có dữ kiện `requested` vừa có `acknowledged`?
4. Nếu một lời giải đã được xác nhận rồi người chơi retry, bạn nên giữ hay xóa lịch sử hỗ trợ?
5. Lời mời trợ giúp tự động có khác gì bảng trợ giúp tự bật?
6. Hai lần solve ở hai giai đoạn khác nhau có thể bị nhầm do một callback không có generation như thế nào?
7. Vì sao một nhãn “independent” trong log chưa đủ để kết luận không có hỗ trợ?
8. Một test số học về hướng máng cần được bổ sung bằng bằng chứng nào ở engine và ở người chơi?

<details>
<summary>Gợi ý trả lời</summary>

1. Đó chỉ là sự kiện điều khiển UI. Có thể nội dung chưa hiển thị, người chơi bỏ qua, đã biết từ trước hoặc không tiếp cận được nội dung. Cần quan sát hành động và chuyển giao theo mục tiêu rõ ràng.
2. Khi thêm giới hạn thời gian, điều khiển mới, camera khó đọc hoặc mất hỗ trợ tiếp cận mà không gọi tên. Nếu muốn kiểm tra đọc tuyến, hãy giữ các yếu tố đó ổn định; nếu muốn dạy kỹ năng mới, giới thiệu và đo riêng.
3. Một yêu cầu có thể bị hủy, lỗi tài nguyên hoặc tới sai ngữ cảnh. Ack cho biết adapter báo hoàn thành hợp đồng trình bày; thiếu ack phải giữ chưa chắc. Cả hai vẫn không đo được hiểu biết.
4. Giữ theo giai đoạn, vì retry không xóa điều đã được tiết lộ. Một lần kiểm tra chuyển giao khác có thể cung cấp dữ kiện mới, không sửa lại lịch sử cũ.
5. Lời mời chỉ cho biết có trợ giúp và không đổi input/focus. Bảng tự bật có thể cướp thao tác, che quy tắc hoặc cắt chuỗi suy nghĩ; nên do người chơi chọn hoặc có ngữ cảnh/mục đích đặc biệt được thiết kế rõ.
6. Callback từ puzzle cũ có thể được nhận như thành công của puzzle mới, mở cửa hoặc gắn evidence sai. Gắn instance/run/stage/revision và xác nhận ở thành phần sở hữu gameplay giúp phân biệt.
7. Nó thường chỉ nói không có một loại request được ghi trong một phạm vi. Có thể có hướng dẫn ở nơi khác, trợ giúp trực tiếp, lời giải cũ, đoán mò hoặc rò rỉ thông tin ngoài log.
8. Engine cần kiểm tra trạng thái, đường nước, mũi tên, input/focus, pause và callback thực. Người chơi cần cho thấy họ đọc được thông tin, dự đoán/giải thích quan hệ hoặc vận dụng ở biến thể; thu bằng chứng với quyền dừng và điều kiện tiếp cận phù hợp.

</details>

## Checklist nghiệm thu

- [ ] Mục tiêu nêu hành vi/quyết định cụ thể và quan hệ cần nhận ra.
- [ ] Bố cục đầu cho người chơi nhìn hoặc tiếp cận đủ thông tin trước khi phải hành động.
- [ ] Quy tắc, input và phản hồi nhất quán; prompt dùng mapping hiện tại.
- [ ] Thử sai cho biết chuyện gì xảy ra và cách thử lại, không che trạng thái reset.
- [ ] Các giai đoạn có khác biệt dữ kiện có chủ đích, không chỉ đổi màu trang trí.
- [ ] Các kênh tiếp cận được giữ qua kiểm tra và retry; không bị gắn nhầm là lời giải.
- [ ] Mục tiêu có thể xem lại, trợ giúp thủ công tồn tại và lời mời tự động có thể tắt.
- [ ] Bảng/gợi ý không cướp input hoặc focus; callback cũ bị từ chối.
- [ ] Gameplay xác nhận solve, còn UI chỉ trình bày; skip/stop/not-ready không thành solve giả.
- [ ] Thời gian cơ hội, request, ack và dữ kiện ngoài hệ thống được giải thích đúng phạm vi.
- [ ] Test code có ca sai, retry, skip, pause, stale ticket và phiên khác; kết quả được chạy lại từ mã đã lưu.
- [ ] Kết luận về hiểu biết, khả năng tiếp cận và cảm giác chơi chờ bằng chứng từ bản dựng/người chơi, không suy từ assertion.
- [ ] Hồ sơ giữ đúng phiên bản và điều kiện; không thu thêm dữ liệu cá nhân chỉ vì công cụ cho phép.
- [ ] Mọi đường học lại, quay lại và bỏ qua vẫn dẫn tới một trạng thái game hợp lệ.

Một tình huống dạy tốt không bắt người chơi làm đúng kịch bản của tác giả. Nó làm cho quy tắc có thể khám phá, thử nghiệm và vận dụng, trong khi hệ thống thành thật về điều nó biết và điều nó chưa biết.

## Tài liệu tham khảo

Các nguồn dưới được đối chiếu khi soạn bài. Chúng hỗ trợ nguyên tắc hoặc API được dẫn; không chứng nhận ngưỡng 6.000 ms, bố cục máng, mã JavaScript hay hiệu quả học tập của ca nhà kính.

1. [Xbox XAG 109: Objective clarity](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-109-objective-clarity) — mục tiêu có thể xem lại, gợi ý theo nhu cầu và tutorial có thể truy cập lại.
2. [Xbox XAG 114: UI context](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-114-ui-context) — ngữ cảnh, nhãn và thao tác UI đủ nghĩa.
3. [Xbox XAG 116: Time limits](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-116-time-limits) — thời hạn tương tác UI và phạm vi khác với cơ chế chơi cốt lõi.
4. [GDC 2014: Prime, Teach, Observe — Asher Vollmer](https://www.gdcvault.com/play/1020512/Prime-Teach-Observe-Tutorializing-Innovative) — trang chương trình của bài nói gốc về hướng dẫn cơ chế và lặp thiết kế; bài này không tuyên bố đã tái hiện nội dung video.
5. [Godot 4.5: Using signals](https://docs.godotengine.org/en/4.5/getting_started/step_by_step/signals.html) — cơ chế sự kiện giữa các node để tích hợp nguyên mẫu.
6. [Godot 4.5: InputMap](https://docs.godotengine.org/en/4.5/classes/class_inputmap.html) — quản lý action và input đã gán; cần lớp glyph/localization phù hợp.
7. [Godot 4.5: Pausing games and process mode](https://docs.godotengine.org/en/4.5/tutorials/scripting/pausing_games.html) — phạm vi pause, process mode và lưu ý signal vẫn có thể gọi hàm.
