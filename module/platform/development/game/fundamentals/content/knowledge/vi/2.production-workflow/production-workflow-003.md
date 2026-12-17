# Chọn cơ chế cốt lõi và xác định sản phẩm khả dụng tối thiểu

> Trọng tâm của bài học là giữ lại tương tác tạo nên trải nghiệm đáng kiểm chứng, rồi bao quanh tương tác ấy bằng một vòng chơi đủ trọn vẹn. Nguyên tắc cốt lõi: giảm phạm vi nội dung và số hệ thống, nhưng không cắt mất khả năng chơi, hiểu kết quả và thu thập bằng chứng cho quyết định tiếp theo.

## Mục tiêu học tập

- Mô tả cơ chế cốt lõi bằng hành động, luật, phản hồi và sự đánh đổi của người chơi.
- Phân biệt cơ chế, vòng chơi cốt lõi và vòng lặp cập nhật kỹ thuật.
- Chọn một phạm vi MVP gắn với người chơi, giả thuyết, điều kiện thử và tiêu chí ra quyết định.
- Tách tính năng bắt buộc, phần phụ thuộc và ý tưởng có thể hoãn mà không làm hỏng phép thử.
- Lập bản đặc tả tối thiểu có luồng bắt đầu, chơi, kết thúc, chơi lại và xử lý biên rõ ràng.

## 1. Bắt đầu từ động từ của người chơi

Một ý tưởng như “game phiêu lưu 3D có chế tạo, khám phá và chơi cùng bạn” chưa giúp nhóm quyết định phải làm gì trước. Nó chứa nhiều hướng sản xuất, nhưng chưa chỉ ra hành động nào tạo ra giá trị chính của một phiên chơi.

Trong bài học này, **cơ chế cốt lõi** là một hành động hoặc một tập nhỏ hành động gắn với luật mà người chơi lặp lại để tạo ra hệ quả quan trọng. Đó là một định nghĩa làm việc để thiết kế và thu hẹp phạm vi; nhóm cần thống nhất cách dùng từ trong dự án của mình.

Có thể viết một cơ chế bằng mẫu:

> Người chơi **làm gì**, dựa trên **thông tin nào**, dưới **ràng buộc nào**, để tạo **thay đổi trạng thái nào**, rồi nhận **phản hồi gì**?

Ví dụ:

| Mô tả còn mơ hồ | Mô tả có thể đưa vào nguyên mẫu |
| :--- | :--- |
| Game về giao hàng | Người chơi chọn thứ tự các điểm giao khi nhiên liệu có hạn; mỗi lần đi làm giảm nhiên liệu và thay đổi thời gian còn lại |
| Game có vật lý | Người chơi kéo một khối làm điểm tựa để vượt khoảng trống; vị trí khối quyết định đường đi có còn an toàn không |
| Game đổi hình | Người chơi đổi giữa hai hình để khớp cổng sắp tới; hình tại thời điểm chạm cổng quyết định đi tiếp hay kết thúc lượt |
| Game giải đố ánh sáng | Người chơi xoay gương trong số lượt giới hạn để nối tia sáng với đích; hệ thống cho thấy đường tia sau mỗi lần xoay |

Tên thể loại, engine, chất lượng mô hình và số màn không thay thế phần mô tả này. Chúng là các quyết định khác, cần thiết ở thời điểm thích hợp nhưng chưa giải thích được người chơi đang lựa chọn điều gì.

### Cơ chế không đồng nghĩa với nút bấm

Phím Space có thể dùng để nhảy, đổi hình hoặc xác nhận. Bản thân phím không tạo ra cơ chế. Cơ chế nằm ở quan hệ giữa ý định, quy tắc áp dụng và hệ quả:

- “Nhấn Space” là thao tác đầu vào.
- “Chuyển từ hình tròn sang hình vuông trước khi qua cổng” là hành động được luật diễn giải.
- “Giữ hình hiện tại hay đổi theo cổng tiếp theo” là quyết định trong tình huống cụ thể.
- “Cổng mở, số cổng qua tăng và cổng mới xuất hiện” là phản hồi về kết quả.

Một hành động không có ràng buộc hoặc hệ quả phân biệt vẫn có thể tạo cảm giác dễ chịu, nhưng không được mặc định là đã tạo ra kiểu thử thách mà nhóm mong muốn.

## 2. Tách ba tầng: cơ chế, vòng chơi và vòng cập nhật

Ba tầng này liên quan với nhau nhưng phục vụ các câu hỏi khác nhau.

| Tầng | Câu hỏi cần trả lời | Ví dụ với game đổi hình |
| :--- | :--- | :--- |
| Cơ chế | Hành động nào làm trạng thái thay đổi theo luật? | Đổi hình và đối chiếu hình với cổng |
| Vòng chơi cốt lõi | Người chơi quan sát, quyết định, hành động và học từ kết quả ra sao? | Nhìn cổng → chọn giữ/đổi → qua cổng → đọc phản hồi → chuẩn bị cổng tiếp |
| Vòng cập nhật kỹ thuật | Chương trình nhận input, mô phỏng và vẽ theo thời gian như thế nào? | Đọc sự kiện bàn phím, cập nhật đồng hồ, xét cổng, vẽ giao diện |

Một chương trình có thể chạy vòng cập nhật ổn định mà vòng chơi vẫn nghèo lựa chọn. Ngược lại, một ý tưởng vòng chơi tốt vẫn cần triển khai đúng để phản hồi không sai hoặc chậm đến mức làm méo kết quả thử.

Khi thu nhỏ dự án, hãy giữ vòng chơi từ góc nhìn người tham gia. Cắt một kho đồ lớn có thể hợp lý; cắt luôn phản hồi nhặt đồ có thể khiến người chơi không biết hành động đã thành công hay chưa.

```mermaid
flowchart TD
    A["Ý định trải nghiệm"] --> B["Hành động và luật cốt lõi"]
    B --> C["Vòng chơi có thể quan sát"]
    C --> D["Các phụ thuộc bắt buộc"]
    D --> E["Phạm vi thử tối thiểu"]
    E --> F["Người chơi thử trong điều kiện xác định"]
    F --> G["Bằng chứng về hiểu luật và lựa chọn"]
    G --> H{"Quyết định tiếp theo"}
    H -->|"Giữ và cải tiến"| E
    H -->|"Đổi giả thuyết"| A
    H -->|"Dừng hướng này"| I["Lưu kết luận và giới hạn"]
```

Sơ đồ không yêu cầu mọi dự án đi qua đúng một chuỗi công cụ. Nó nhấn mạnh việc đưa kết quả thử trở lại quyết định thiết kế, thay vì chỉ làm thêm tính năng.

## 3. MVP cần tối thiểu theo câu hỏi nào?

**MVP**, viết tắt của *Minimum Viable Product*, được dùng trong phát triển sản phẩm để nhấn mạnh học từ việc đưa một phiên bản giới hạn tới người dùng với công sức phù hợp. Điểm cần giữ là vòng **xây dựng → đo/quan sát → học → quyết định**, không phải thi đua làm bản có ít tính năng nhất. Có thể đối chiếu cách giải thích về học hỏi đã được kiểm chứng trong [Agile Alliance: Minimum Viable Product](https://agilealliance.org/glossary/mvp/).

Trong phạm vi bài học, một MVP game là **phiên bản giới hạn đủ cho nhóm người chơi mục tiêu trải nghiệm giá trị chính và giúp nhóm kiểm tra một giả thuyết quan trọng**. Cách dùng này cần được ghi rõ: một bản thử kín để học về vòng chơi không tự chứng minh đã đủ điều kiện phát hành đại trà hoặc bán hàng.

Một bản MVP nên trả lời được sáu câu:

1. **Cho ai?** Người nào sẽ chơi và bằng thiết bị nào?
2. **Giá trị gì?** Họ được trải nghiệm điều gì đáng để tham gia?
3. **Điều chưa biết là gì?** Giả thuyết nào đang cản quyết định đầu tư tiếp?
4. **Cần xây phần nào?** Vòng chơi và các phụ thuộc tối thiểu là gì?
5. **Quan sát gì?** Bằng chứng nào giúp phân biệt hiểu luật, thích cơ chế và chỉ cố hoàn thành vì được yêu cầu?
6. **Quyết định gì sau thử?** Giữ, sửa, đổi hướng hay dừng, với giới hạn kết luận nào?

### Đừng gộp mọi bản dựng nhỏ thành một tên

| Loại sản phẩm làm ra | Mục đích chính trong cách dùng của bài học | Điều chưa thể kết luận chỉ từ nó |
| :--- | :--- | :--- |
| Thử nghiệm kỹ thuật | Kiểm tra một khả năng như xử lý nhiều đối tượng | Người chơi thấy vòng chơi có giá trị |
| Nguyên mẫu cơ chế | Kiểm tra một hành động hoặc một ý tưởng còn chưa rõ | Toàn bộ trải nghiệm và quy trình sản xuất đều khả thi |
| MVP thử kín | Đưa giá trị chính đủ trọn vẹn tới nhóm mục tiêu để học | Sản phẩm phù hợp mọi người chơi hoặc có thị trường bền vững |
| Vertical slice | Kiểm chứng một lát cắt đại diện của chất lượng và quá trình sản xuất dự kiến | Có thể nhân rộng toàn bộ nội dung đúng hạn mà không cần ước lượng thêm |

Ranh giới tên gọi có thể khác giữa các nhóm. Hãy ghi mục đích và điều kiện nghiệm thu thay vì chỉ tranh luận tên bản dựng. Trong bài viết trực tiếp của mình, [Rami Ismail phân biệt nguyên mẫu ý tưởng và vertical slice thiên về kiểm chứng sản xuất](https://ltpf.ramiismail.com/prototypes-and-vertical-slice/); đây là một góc nhìn thực hành hữu ích, không phải quy định bắt mọi dự án dùng cùng mô hình.

## 4. Chọn cơ chế để thử trước

Nếu ý tưởng có nhiều cơ chế, chưa cần khẳng định tất cả đều là “cốt lõi”. Hãy thực hiện một lượt sàng lọc có thể giải thích được.

### Bước 1: Viết trải nghiệm mong muốn thành tình huống

So sánh hai câu:

- “Người chơi cảm thấy thú vị.”
- “Người chơi nhìn trước một nguy cơ, quyết định khi nào đổi trạng thái, rồi nhận ra vì sao mình vượt qua hoặc mắc lỗi.”

Câu thứ hai chưa chứng minh thiết kế tốt, nhưng chỉ ra quan hệ cần quan sát. Nó giúp loại các tính năng không tác động tới quan hệ đó trong lần thử hiện tại.

### Bước 2: Liệt kê những hành động ứng viên

Chỉ dùng vài động từ rõ: đổi, kéo, xoay, chọn, nối, đặt, giữ, tránh. Với từng động từ, bổ sung:

- Hệ quả khi làm và khi không làm.
- Thông tin mà người chơi có trước quyết định.
- Nguồn khó khăn: giới hạn thời gian, tài nguyên, thông tin hoặc không gian.
- Dấu hiệu người chơi đang học, không chỉ bấm ngẫu nhiên.

Nếu hai ứng viên tạo cùng hệ quả, chúng có thể chỉ là hai cách nhập liệu chứ không phải hai hướng trải nghiệm riêng.

### Bước 3: Loại theo điều kiện cứng trước khi chấm điểm

Một bảng xếp hạng “độ vui 9/10” không biến ý kiến thành bằng chứng. Trước tiên, loại hoặc tách riêng các phương án:

- Không phục vụ giả thuyết hiện tại.
- Phụ thuộc vào hạ tầng hoặc nội dung chưa thể có trong giới hạn lần thử.
- Không thể cho người chơi nhận ra hệ quả trong phạm vi cho phép.
- Vi phạm một ràng buộc đã được nhóm xác định, chẳng hạn lần thử phải chơi ngoại tuyến.

Sau đó mới so sánh các phương án còn lại theo chi phí dự kiến, rủi ro và lượng thông tin có thể học. Ghi rõ đâu là ước lượng, đâu là kết quả thử thật.

### Bước 4: Chọn rủi ro cần học, không chỉ chọn phần dễ làm

Một thao tác rất dễ lập trình có thể không trả lời câu hỏi quan trọng nhất. Nếu giá trị dự kiến nằm ở phối hợp hai người, nguyên mẫu một người có thể kiểm tra điều khiển nhưng chưa kiểm tra được phối hợp. Hãy gọi đúng giới hạn đó.

Ví dụ cho ba ứng viên của một game ngắn:

| Ứng viên | Điều muốn học | Phụ thuộc lớn | Quyết định cho lần thử đổi hình ngoại tuyến |
| :--- | :--- | :--- | :--- |
| Đổi hình qua cổng | Người chơi đọc tín hiệu và chủ động chuẩn bị kịp không? | Nhãn cổng, input và quy tắc đối chiếu | Chọn làm trước |
| Nâng cấp khả năng giữa các lượt | Người chơi muốn theo đuổi tiến trình dài không? | Nhiều lượt, cân bằng tài nguyên và dữ liệu lưu | Hoãn; là giả thuyết khác |
| Hai người truyền trạng thái cho nhau qua mạng | Hợp tác có tạo giá trị chính không? | Hai máy khách, đồng bộ và xử lý mất kết nối | Ngoài phạm vi thử này; cần phép thử riêng nếu trở thành mục tiêu chính |

Chọn phương án đầu không có nghĩa hai phương án sau kém. Nó có nghĩa lần thử này chưa được thiết kế để trả lời chúng.

## 5. Cắt tính năng theo hành trình đầu-cuối

Một cách thu nhỏ dễ gây lỗi là cắt theo từng bộ phận: chỉ làm điều khiển, hoặc chỉ làm giao diện, hoặc chỉ làm sinh màn. Những phần đó hữu ích cho thử nghiệm riêng, nhưng không tạo thành phiên chơi tự hoàn tất.

Với một MVP thử kín, hãy lần theo hành trình:

> Mở bản dựng → biết phải làm gì → bắt đầu → thực hiện hành động lõi → nhận kết quả → kết thúc → chơi lại hoặc rời đi.

Ở mỗi bước, hỏi: “Nếu bỏ phần này, người chơi có trải nghiệm sai giá trị đang kiểm chứng hoặc nhóm có mất bằng chứng cần thu không?”

### Ba nhóm nên tách rõ

1. **Trực tiếp tạo giá trị:** hành động và luật đang kiểm chứng.
2. **Hỗ trợ bắt buộc:** input hoạt động, phản hồi đọc được, bắt đầu/kết thúc, chơi lại, lỗi không phá lượt và cách ghi nhận quan sát.
3. **Mở rộng hoặc cải thiện về sau:** thêm màn, bộ sưu tập, thứ hạng, nhiều nhân vật, nhiều thiết bị, trừ khi chính chúng là trọng tâm giả thuyết.

Phần hỗ trợ bắt buộc có thể không mới lạ nhưng vẫn cần làm. Người chơi không đọc được biểu tượng, không biết mình đã thua hoặc bị mất tiến độ do một lỗi tái diễn sẽ đưa ra phản hồi về một trải nghiệm khác với trải nghiệm nhóm định thử.

“Dùng hình khối tạm” cũng không đồng nghĩa với “bỏ qua khả năng đọc”. Nếu luật dùng màu, hãy thêm ký hiệu hoặc hình dạng phù hợp để thông tin thiết yếu không chỉ phụ thuộc màu sắc. Nếu giả thuyết liên quan âm thanh, không thể tắt toàn bộ âm thanh rồi coi lần thử là đại diện đầy đủ.

### Đừng hoãn một phụ thuộc chỉ vì tên của nó nghe phức tạp

Với game đơn chơi ngoại tuyến, tài khoản có thể chưa cần. Với trải nghiệm mà giá trị chính là gặp lại nhóm bạn và giữ trạng thái chung qua nhiều phiên, danh tính và lưu trạng thái có thể là phần bắt buộc.

Phải truy từ giả thuyết tới phụ thuộc. Không có danh sách cố định kiểu “MVP luôn bỏ đăng nhập”, “MVP luôn chỉ có một màn” hoặc “MVP luôn không có âm thanh”.

## 6. Ưu tiên bằng lý do và công suất thực tế

Một danh sách “bắt buộc” chiếm gấp đôi nguồn lực không phải kế hoạch tối thiểu khả thi. Cần xem tổng chi phí của cả vòng đầu-cuối, gồm tích hợp, thử lỗi và chuẩn bị buổi chơi thử.

Ví dụ sau là **ước lượng giả định của nhóm minh họa**, tính bằng giờ công cộng dồn. Nó không phải thời gian chuẩn để xây game, cũng không chuyển trực tiếp thành số giờ lịch khi nhiều người làm song song.

| Gói việc cho bản thử đổi hình | Ước lượng giờ công | Vì sao giữ? |
| :--- | ---: | :--- |
| Luật hình, cổng và trạng thái phiên | 6 | Đây là quan hệ đang kiểm chứng |
| Bàn phím, nút đổi và nhãn điều khiển | 4 | Người chơi phải thực hiện được hành động |
| Chuỗi cổng, đồng hồ và thông tin cổng kế | 5 | Cần cơ hội quan sát và chuẩn bị |
| Bắt đầu, kết thúc và chơi lại | 4 | Cần một phiên chơi khép kín |
| Tích hợp bản dựng chạy trên máy thử | 4 | Các phần rời phải hoạt động cùng nhau |
| Ca nghiệm thu và xử lý biên | 5 | Tránh diễn giải lỗi thành vấn đề của cơ chế |
| Chuẩn bị phiên thử và bảng ghi nhận | 4 | Phải thu được bằng chứng cho quyết định |
| **Tổng dự kiến** | **32** | |
| Khoảng dự phòng trong ngân sách minh họa | 8 | Dành cho bất định, không phải cam kết dùng hết |
| **Giới hạn giờ công của lần thử** | **40** | 32 + 8 = 40 |

Nếu sau tích hợp, việc bắt buộc thực tế cần 45 giờ, không được vẫn báo phạm vi 40 giờ chỉ vì từng hạng mục nhỏ nghe có vẻ đơn giản. Nhóm cần giảm cách hiện thực, thay cách thử hoặc điều chỉnh giới hạn với người quyết định.

Các lựa chọn giảm phạm vi hợp lý có thể gồm:

- Dùng một chuỗi cổng cố định thay cho bộ sinh ngẫu nhiên.
- Dùng hai hình học và chữ thay cho nhiều nhân vật có animation.
- Dùng một màn hướng dẫn tĩnh ngắn thay cho chuỗi hướng dẫn nhiều cảnh.
- Ghi kết quả bằng bảng quan sát tại máy thử thay cho hệ phân tích trực tuyến.

Không nên giảm bằng cách bỏ xét cổng cuối, bỏ trạng thái thua hay bỏ chơi lại. Chúng làm hỏng phiên thử chứ không chỉ làm sản phẩm bớt rộng.

## 7. Sản phẩm mẫu: hồ sơ MVP “Trạm Đổi Dấu”

Đây là **tình huống tự xây dựng cho bài học**. Các thời lượng, số người và ngưỡng dưới đây là quy ước thử của ví dụ, chưa phải dữ liệu người chơi thật hoặc tiêu chuẩn ngành. Sản phẩm của mục này là một hồ sơ phạm vi và nghiệm thu có thể giao cho người làm nguyên mẫu, không phải tuyên bố game đã được triển khai.

### 7.1. Người chơi, giả thuyết và giới hạn

- **Người chơi mục tiêu của lần thử:** người trưởng thành quen thao tác trình duyệt, chơi một mình bằng bàn phím hoặc chuột trên máy tính.
- **Giá trị dự kiến:** một thử thách ngắn về nhận biết và chuẩn bị trạng thái trước nguy cơ kế tiếp.
- **Giả thuyết H1:** sau khi đọc một câu hướng dẫn và tự trải nghiệm, người chơi có thể giải thích rằng hình hiện tại phải khớp cổng tại thời điểm đi qua.
- **Giả thuyết H2:** sau lượt đầu, một số người chủ động muốn thử lại để áp dụng điều vừa học.
- **Phạm vi kiểm chứng:** mức dễ hiểu và tín hiệu quan tâm ban đầu tới cơ chế. Chưa kiểm chứng giữ chân dài hạn, doanh thu, chơi mạng hay tính phù hợp trên điện thoại.
- **Thiết bị thử:** cùng một cấu hình máy và kích thước hiển thị do nhóm ghi trong biên bản, để dễ truy vấn đề điều khiển hoặc trình bày.

H2 cần được quan sát mà không ép người chơi chơi lại để “hoàn thành bài”. Một người đồng ý thử lại khi người hướng dẫn yêu cầu chưa phải bằng chứng tự nguyện.

### 7.2. Luật của một phiên

1. Khi bắt đầu, người chơi ở hình **tròn**, trạng thái `playing`, số cổng qua bằng 0 và thời gian chơi bằng 0.
2. Chỉ có hai hình: **tròn** và **vuông**. Mỗi lần kích hoạt “Đổi dấu” sẽ chuyển sang hình còn lại.
3. Sáu cổng cần lần lượt các hình `vuông, tròn, tròn, vuông, tròn, vuông`.
4. Các thời điểm đi qua cổng là giây `3, 5, 7, 9, 11, 13` của thời gian chơi. Cổng kế tiếp và hình cần khớp luôn được hiển thị trước khi xét nó; bản thử này không có cổng bí mật.
5. Tại mỗi thời điểm xét cổng, khớp hình thì tăng số cổng qua một lần. Không khớp thì chuyển sang `lost` và hiển thị hình cần có cùng hình đã dùng.
6. Qua đủ sáu cổng thì chuyển sang `won`. Trạng thái kết thúc không nhận lệnh đổi hình làm thay đổi kết quả.
7. “Chơi lại” tạo một phiên mới đúng trạng thái ban đầu; không giữ cổng đã qua hoặc thời gian cũ.
8. Khi cửa sổ mất tiêu điểm, tạm dừng thời gian chơi và yêu cầu người chơi bấm “Tiếp tục”. Không tính khoảng mất tiêu điểm thành thời gian phản ứng của người chơi.

Nhóm cần nhất quán về biên thời gian. Trong hồ sơ này, lệnh đổi hình phải được chấp nhận **trước** thời điểm xét cổng; nếu lệnh và cổng có cùng mốc thời gian trong mô hình sự kiện, xử lý cổng trước. Không dùng tốc độ vẽ khung hình làm luật thắng/thua.

Với input bàn phím, giữ phím không được tự đổi qua lại liên tục do sự kiện lặp của hệ điều hành. Với cả chuột và bàn phím, giao diện phải cho biết trạng thái đã được chấp nhận. Tắt hoặc vô hiệu hóa đổi hình khi đã kết thúc chỉ là lớp giao diện; logic cũng cần bảo vệ trạng thái kết thúc.

### 7.3. Phạm vi có và không có

| Giữ trong MVP thử kín | Hoãn khỏi lần thử | Vì sao? |
| :--- | :--- | :--- |
| Hai hình, một thao tác đổi và chuỗi sáu cổng | Thêm bốn hình hoặc nhiều tổ hợp | Cần biết hai trạng thái có đọc được trước khi tăng tải nhận thức |
| Nhãn chữ và ký hiệu hình rõ | Bộ skin, vật liệu, animation trang trí | Không phục vụ trực tiếp H1/H2 ở bản này |
| Luồng bắt đầu, thắng/thua và chơi lại | Chiến dịch, bản đồ màn, lưu tiến trình | Phiên ngắn tự hoàn tất; chưa học về tiến trình dài |
| Tạm dừng khi mất tiêu điểm | Đồng bộ xuyên thiết bị | Giữ điều kiện thử công bằng mà không thêm dịch vụ tài khoản |
| Ghi lượt thử tại chỗ bằng mã người thử | Tài khoản, bảng xếp hạng và phân tích trực tuyến | Không cần kết nối mạng để trả lời hai giả thuyết |

Bỏ một hệ thống khỏi MVP không đồng nghĩa với giả lập nó một cách gây hiểu nhầm. Nếu có nút “Bảng xếp hạng” không hoạt động, nó có thể làm người thử tưởng sản phẩm bị hỏng. Lần thử này không hiển thị nút đó.

### 7.4. Dữ liệu và dấu vết đủ để tái hiện

Tối thiểu cần phân biệt:

- Trạng thái: `ready`, `playing`, `paused`, `won`, `lost`.
- Hình hiện tại, số cổng đã qua và thời gian chơi.
- Cổng đang chờ: thứ tự, hình cần khớp và thời điểm xét.
- Sự kiện: bắt đầu, đổi hình được chấp nhận, xét cổng, tạm dừng, tiếp tục và kết thúc.

Một bản ghi minh họa cho một lượt thắng:

| Thời gian chơi | Hành động hoặc sự kiện | Hình sau xử lý | Số cổng qua | Trạng thái |
| ---: | :--- | :--- | ---: | :--- |
| 0,0 | Bắt đầu | Tròn | 0 | `playing` |
| 2,5 | Đổi dấu | Vuông | 0 | `playing` |
| 3,0 | Xét cổng 1: vuông | Vuông | 1 | `playing` |
| 4,2 | Đổi dấu | Tròn | 1 | `playing` |
| 5,0 | Xét cổng 2: tròn | Tròn | 2 | `playing` |
| 7,0 | Xét cổng 3: tròn | Tròn | 3 | `playing` |
| 8,0 | Đổi dấu | Vuông | 3 | `playing` |
| 9,0 | Xét cổng 4: vuông | Vuông | 4 | `playing` |
| 10,0 | Đổi dấu | Tròn | 4 | `playing` |
| 11,0 | Xét cổng 5: tròn | Tròn | 5 | `playing` |
| 12,0 | Đổi dấu | Vuông | 5 | `playing` |
| 13,0 | Xét cổng 6: vuông | Vuông | 6 | `won` |

Giữ hình tròn từ cổng 2 tới cổng 3 là hành động có chủ đích hợp lệ. Không được thiết kế phản hồi khiến người chơi tưởng lúc nào cũng phải bấm đổi trước mỗi cổng.

Không cần đưa tên thật, email hoặc thông tin ngoài mục đích thử vào bảng quan sát. Với ví dụ này, mã người thử và mã phiên là đủ để nhóm đối chiếu các lượt tại chỗ; không có yêu cầu tự động gửi dữ liệu ra ngoài.

### 7.5. Nghiệm thu chức năng trước khi hỏi người chơi

| Mã | Điều kiện và thao tác | Kết quả cần đạt |
| :--- | :--- | :--- |
| A01 | Bắt đầu từ màn sẵn sàng | Hình tròn, đồng hồ 0, cổng qua 0, cổng 1 hiển thị |
| A02 | Dùng chuỗi hành động trong bảng lượt thắng | Kết thúc `won` sau cổng 6, số cổng qua là 6 |
| A03 | Không đổi hình từ đầu | Thua ở cổng 1 tại thời gian chơi 3 giây, không tăng số cổng qua |
| A04 | Giữ hình tròn qua cả cổng 2 và cổng 3 sau khi đã qua cổng 1 | Hai cổng đều được ghi nhận; không bắt buộc đổi nếu hình đã khớp |
| A05 | Gửi lệnh đổi ở đúng mốc xét cổng 1 khi trước đó vẫn là hình tròn | Cổng được xét trước theo quy ước biên; phiên thua, không sửa ngược kết quả |
| A06 | Đã `lost` hoặc `won`, tiếp tục gửi lệnh đổi | Kết quả, bộ đếm và lịch sử cổng không thay đổi |
| A07 | Tạm dừng ở thời gian chơi 2 giây, chờ ngoài cửa sổ 10 giây rồi tiếp tục | Thời gian chơi tiếp tục từ 2 giây; cổng 1 chưa bị xét do thời gian chờ |
| A08 | Từ phiên đã kết thúc, chọn “Chơi lại” | Có phiên mới; không dùng bộ đếm hay trạng thái cổng cũ |

Chỉ đưa bản dựng vào buổi thử khi các ca bắt buộc này đạt trong điều kiện đã ghi. Một ca đạt không chứng minh mọi cấu hình máy đều đạt. Nếu phiên có lỗi kỹ thuật làm sai luật, đánh dấu dữ liệu bị ảnh hưởng thay vì cộng nó vào kết luận về trải nghiệm như thể không có lỗi.

### 7.6. Kế hoạch quan sát và quyết định

Để minh họa cách đặt ngưỡng, nhóm dự kiến một vòng thử nhỏ với **6 người phù hợp mô tả mục tiêu**, mỗi người tự chơi một lượt sau hướng dẫn. Sau đó hỏi họ diễn giải quy tắc bằng lời của mình, rồi cho biết họ có thể thử lại hoặc kết thúc mà không có phần thưởng vì chơi thêm.

Quy ước sơ bộ của ví dụ:

- H1 được coi là **đủ tín hiệu để đi tiếp trong vòng này** nếu ít nhất 5/6 người giải thích đúng điều kiện khớp tại thời điểm qua cổng, không được người hướng dẫn nhắc đáp án.
- H2 có tín hiệu ban đầu nếu ít nhất 4/6 người tự chọn thử lại sau lời mời trung tính.
- Nếu nhiều người không đọc được hình hoặc không nhận ra lệnh đã được nhận, ưu tiên sửa giao diện/input rồi thử lại; chưa kết luận cơ chế thiếu hấp dẫn.
- Nếu hiểu luật nhưng phần lớn không muốn thử lại, hỏi về tình huống cụ thể và xem lại lựa chọn hoặc nhịp độ trước khi thêm tiến trình dài.

Đây là ngưỡng ra quyết định nội bộ trên mẫu nhỏ, không phải kết luận thống kê về thị trường. Chưa có kết quả thực tế nên hồ sơ chỉ ghi **kế hoạch**, không ghi “H1/H2 đã được xác nhận”.

### 7.7. Phân tích các quyết định thiết kế

1. **Chuỗi cố định thay ngẫu nhiên:** giúp tái hiện cùng lỗi và so sánh cách người chơi hiểu tình huống. Đổi lại, các lượt sau có hiệu ứng ghi nhớ, nên dữ liệu chơi lại không đại diện cho việc gặp cổng mới liên tục.
2. **Hai hình có chữ và ký hiệu:** giảm khối lượng làm nội dung nhưng vẫn giữ thông tin cần cho quyết định. Chỉ tô hai màu rồi bỏ ký hiệu có thể làm nhiễu kết quả H1.
3. **Phiên ngắn có kết thúc và chơi lại:** tạo điều kiện quan sát việc áp dụng điều vừa học mà không cần chiến dịch. Điều này chưa nói gì về động lực quay lại sau nhiều ngày.
4. **Không có mạng và tài khoản:** phù hợp giả thuyết thử tại máy về cơ chế đơn chơi. Quyết định này sẽ không đủ nếu giá trị chính chuyển sang hợp tác hoặc cạnh tranh đồng thời.
5. **Tạm dừng và quy ước biên rõ:** tránh để mất tiêu điểm hoặc thứ tự xử lý không nhất quán trở thành “thử thách” ngoài thiết kế.

## 8. Khi nào nên giữ, sửa hay đổi phạm vi?

Kết quả của một MVP không chỉ có “thành công” và “thất bại”. Hãy phân loại điều đã học:

| Điều quan sát | Cách diễn giải thận trọng | Bước tiếp theo có thể chọn |
| :--- | :--- | :--- |
| Người thử không biết thao tác | Chưa tách được vấn đề tiếp cận khỏi vấn đề cơ chế | Sửa hướng dẫn/input, giữ phần lớn luật để thử lại |
| Hiểu thao tác nhưng không hiểu vì sao thua | Phản hồi, quy tắc biên hoặc mô hình tinh thần có vấn đề | Làm rõ nguyên nhân tại đúng tình huống và kiểm tra lại |
| Hiểu luật, thực hiện đúng nhưng không thấy đáng chơi tiếp | Cơ chế hoặc nhịp độ chưa tạo giá trị mong muốn cho nhóm này | Thử một thay đổi có giả thuyết, hoặc dừng hướng trước khi thêm hệ thống lớn |
| Có người thích, có người không, khác biệt theo mục tiêu chơi | Mô tả nhóm mục tiêu có thể quá rộng | Tìm hiểu khác biệt và thiết kế vòng thử phù hợp hơn |
| Phiên bị giật hoặc lỗi khiến thao tác tới muộn | Điều kiện kỹ thuật làm méo trải nghiệm | Sửa lỗi và xác minh lại trước khi diễn giải kết quả |

Nếu cần thay đổi giả thuyết, hãy cập nhật mục đích, phạm vi, tiêu chí và dữ liệu cần thu cùng nhau. Không giữ bảng nghiệm thu cũ rồi âm thầm gọi một sản phẩm khác là “bản MVP ban đầu”.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
| :--- | :--- | :--- |
| Giữ hàng chục tính năng nhưng mỗi tính năng chỉ làm một nửa | Tối thiểu hóa từng phần thay vì một hành trình; nhóm có nhiều đoạn dở dang nhưng người thử chưa tự hoàn tất được phiên nào | Chọn một đường đi từ bắt đầu tới kết quả và chơi lại; nghiệm thu đường đi đó trước khi nhận thêm màn hoặc hệ thống |
| Cắt mọi phản hồi để tiết kiệm | Người thử phải đoán luật hoặc đoán input đã được nhận chưa; dữ liệu không còn phản ánh đúng cơ chế định thử | Giữ nhãn trạng thái, phản hồi hành động được chấp nhận và lý do thắng/thua; chỉ hoãn hiệu ứng trang trí không truyền thông tin thiết yếu |
| Thêm kho đồ hoặc cửa hàng để cứu một cơ chế chưa rõ | Nhiều động lực thay đổi cùng lúc nên không biết người chơi quan tâm vì phần nào; phạm vi tăng trước khi học được điều chính | Ghi yêu cầu mới thành giả thuyết riêng; thử tách biệt hoặc hoãn nó, giữ luật và điều kiện của phép thử hiện tại nhất quán |
| Chỉ đếm số người hoàn tất | Hoàn tất có thể do hiểu luật, thử ngẫu nhiên hoặc làm theo người điều phối; dễ báo nhầm rằng người chơi tự hiểu | Ghi thao tác, lời giải thích sau phiên và mọi lần trợ giúp; không xếp lượt được nhắc đáp án vào nhóm tự hiểu luật |
| Đặt ngưỡng sau khi đã xem dữ liệu | Nhóm dễ đổi định nghĩa “đạt” để phù hợp kết quả mong muốn, làm mất khả năng đối chiếu giả thuyết ban đầu | Viết ngưỡng và hành động tiếp theo trước buổi thử; nếu phải đổi, lưu lý do và dùng tiêu chí mới cho vòng tiếp theo, không sửa ngược kết quả cũ |
| Cho rằng bản nhỏ được miễn ổn định hoặc quyền dùng tài nguyên | Lỗi chơi lại, kết quả sai hay tài nguyên không được phép dùng vẫn có thể phá buổi thử; giảm số tính năng không loại bỏ những vấn đề này | Giảm độ rộng nội dung nhưng vẫn chạy ca biên, xác minh nguồn tài nguyên và chặn phiên không đạt điều kiện bắt buộc trước khi mời người thử |

## Bài thực hành

### Bài 1. Viết lại một ý tưởng thành cơ chế

Ý tưởng: “Game dọn kho 2D có mở khóa nhân vật, trang trí, xếp hạng và chơi hợp tác”. Lần thử hiện tại chỉ muốn kiểm tra xem người chơi có thích lập kế hoạch vị trí để mở đường trong không gian chật hay không.

Đầu ra: một câu mô tả hành động–luật–hệ quả; một vòng chơi tối đa sáu bước; ba tính năng hoãn có lý do; hai phụ thuộc bắt buộc để người mới có thể tự hoàn tất một màn nhỏ. Không được lấy thể loại hoặc mỹ thuật làm mô tả cơ chế.

### Bài 2. Thu gọn phạm vi khi thiếu nguồn lực

Một lần thử chỉ kiểm chứng việc người chơi lập kế hoạch vị trí khối để mở đường trong không gian chật. Nhóm có giới hạn 24 giờ công. Ước lượng giả định hiện tại gồm: luật kéo khối 5 giờ; input và phản hồi 4 giờ; một màn 3 giờ; bắt đầu/kết thúc/chơi lại 3 giờ; tích hợp và nghiệm thu 4 giờ; chuẩn bị/ghi nhận chơi thử 2 giờ; năm màn bổ sung 8 giờ; bảng xếp hạng trực tuyến 10 giờ.

Đầu ra: tính tổng toàn bộ và tổng phần nên giữ cho mục đích thử này; chọn những phần hoãn; ghi khoản còn lại dưới giới hạn và một rủi ro khiến ước lượng có thể đổi. Không được bỏ kiểm thử để làm tổng trông vừa ngân sách.

### Bài 3. Tách điều kiện thử khỏi giá trị cơ chế

Trong một phiên giả định “Trạm Đổi Dấu”, H1 yêu cầu ít nhất 5/6 người giải thích đúng quy tắc hình phải khớp cổng mà không được nhắc đáp án; H2 cần ít nhất 4/6 người tự chọn chơi lại. Kết quả ghi nhận: 4/6 người **nói** muốn chơi lại; 3 người phải được người hướng dẫn nhắc rằng hình phải khớp cổng; hai người nói không nhận ra thao tác Space đã đổi hình. Chưa có biên bản xác nhận ai đã tự bắt đầu lượt chơi lại.

Đầu ra: viết một kết luận được phép và hai kết luận chưa được phép; đề xuất một sửa đổi tập trung vào vấn đề hiện có; chỉ ra một điều kiện cần giữ nhất quán khi thử lại. Không suy ra rằng toàn bộ 6 người có cùng nguyên nhân chỉ từ dữ kiện trên.

### Bài 4. Giữ đúng giá trị khi thiết kế một MVP hợp tác

Nhóm có hai người thử ngồi cùng máy tính và một bàn phím. Giá trị cần kiểm chứng là **họ trao đổi để phối hợp**, không phải phản xạ của một người. Cơ chế được chọn: người A giữ phím A để duy trì công tắc; người B nhấn phím B khi công tắc đang được giữ để mở cửa. Thả A trước khi B được nhận thì cửa chưa mở. Một lần mở cửa kết thúc phiên; không có mạng, tài khoản hay tiến trình dài. Nếu cửa sổ mất tiêu điểm, trạng thái giữ phím cũ không còn đáng tin cậy.

Đầu ra là một phiếu phạm vi có: giả thuyết quan sát được; luồng bắt đầu → phối hợp → kết quả → chơi lại; ba phần bắt buộc và ba phần hoãn kèm lý do; ít nhất ba ca nghiệm thu, trong đó có nhấn B khi chưa giữ A và mất tiêu điểm trong lúc giữ A. Nêu một cách ghi nhận giúp phân biệt hai người thực sự phối hợp với một người làm thay cả hai. Không coi kết quả của một người chơi hai phím là bằng chứng đạt giả thuyết hợp tác.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1:** Một câu hợp lệ là “Người chơi đẩy khối từng ô, dưới giới hạn không gian và luật không đẩy xuyên tường, để mở đường tới đích; bản đồ cập nhật vị trí và báo bước không hợp lệ”. Vòng chơi có thể là quan sát lối bị chặn → dự tính bước đẩy → thực hiện → đọc bố trí mới → sửa kế hoạch → tới đích. Hoãn trang trí, xếp hạng và mở khóa nhân vật vì không kiểm tra trực tiếp giả thuyết lập kế hoạch không gian. Hai phụ thuộc cần giữ là phản hồi luật đẩy và điều kiện kết thúc/chơi lại khi kẹt. Cơ chế “đẩy” là một lựa chọn minh họa; có thể chọn “kéo” nếu bổ sung quy tắc và đầu ra nhất quán.

**Bài 2:** Tổng toàn bộ là 5 + 4 + 3 + 3 + 4 + 2 + 8 + 10 = **39 giờ công**. Giữ sáu gói đầu là **21 giờ**, còn **3 giờ** trong giới hạn 24. Hoãn năm màn thêm và xếp hạng trực tuyến. Một rủi ro cụ thể là người mới liên tục kéo khối vào vị trí không thể phục hồi với luật đang thử; nhóm cần đổi bố trí hoặc cách chơi lại, làm tăng việc nghiệm thu. Ba giờ còn lại là khoảng dự phòng theo ví dụ, không bảo đảm mọi lỗi sẽ được giải quyết trong đó.

**Bài 3:** Có tín hiệu quan tâm được phát biểu khi 4 người nói muốn chơi lại, nhưng dữ liệu về tự hiểu luật và tính rõ của input có vấn đề. H1 không đạt ngưỡng 5/6 tự hiểu vì ít nhất 3 người đã cần nhắc; H2 chưa thể chốt vì lời nói chưa phải hành vi tự chơi lại. Vì vậy cũng chưa được suy ra cơ chế đã phù hợp thị trường. Có thể tăng độ rõ của biểu tượng hình hiện tại và phản hồi đổi hình rồi thử lại với cùng luật cổng, nhịp độ và hướng dẫn thống nhất. Cần ghi riêng những lần có trợ giúp; hai người không nhận ra Space có thể nằm trong hoặc ngoài nhóm ba người được nhắc, vì dữ kiện không cho phép suy ra giao của hai nhóm.

**Bài 4:** Một phiếu hợp lệ có thể ghi như sau:

- **Giả thuyết:** sau hướng dẫn vai trò, hai người tự thỏa thuận hoặc dùng tín hiệu cho nhau để A giữ công tắc rồi B mở cửa, không được người điều phối nói lúc phải bấm. Đó là điều cần quan sát, chưa phải kết quả đã có.
- **Luồng:** sẵn sàng và đọc vai → cả hai xác nhận bắt đầu → A giữ/nhả, B chọn lúc nhấn → cửa báo mở hoặc lý do chưa mở → phiên kết thúc khi cửa mở → chơi lại đưa cửa đóng và xóa trạng thái giữ phím. Cần có cách dừng buổi thử mà không buộc tiếp tục.
- **Bắt buộc:** (1) hai vai và trạng thái công tắc/cửa rõ để biết ai tác động gì; (2) input giữ/nhả đúng với phản hồi chấp nhận/từ chối, vì đây là quan hệ phối hợp; (3) kết thúc, chơi lại và xử lý mất tiêu điểm để phiên cũ không làm sai phiên sau.
- **Hoãn:** mạng vì hai người đang cùng máy; tài khoản vì không kiểm tra danh tính hay lưu qua phiên; nhiều phòng và mỹ thuật trang trí vì một tình huống rõ đã đủ cho vòng thử phối hợp ban đầu.

| Ca nghiệm thu | Kết quả mong đợi và lý do |
| :--- | :--- |
| B nhấn khi A chưa được giữ | Cửa vẫn đóng, báo cần giữ công tắc; không bỏ qua điều kiện phối hợp |
| A giữ rồi B được nhận trong khi A còn giữ | Cửa mở đúng một lần, phiên kết thúc; input tiếp theo không tăng số lần mở |
| A thả trước khi B được nhận | Cửa không mở; việc từng giữ A không phải quyền mở cửa tồn tại mãi |
| Mất tiêu điểm trong khi giữ A, rồi quay lại | Xóa trạng thái giữ cũ, dừng tương tác và yêu cầu tiếp tục rõ ràng; sau khi tiếp tục, B đơn lẻ vẫn không mở cửa cho tới khi có thao tác giữ A mới |
| Chơi lại sau khi đã mở cửa | Cửa đóng, không giữ phím, chưa có kết quả của phiên mới; không dùng lại cờ thắng cũ |

Quan sát riêng ai tác động mỗi phím, các lời trao đổi/tín hiệu, thứ tự thao tác và mọi lần làm thay hoặc trợ giúp. Nếu một người bấm cả hai, vẫn có thể dùng lượt đó để kiểm tra chức năng nhưng phải đánh dấu không phù hợp phép thử hợp tác; không cộng nó thành bằng chứng hai người đã phối hợp. Kết quả cần ghi cả trường hợp không có trao đổi: mở cửa thành công chưa tự chứng minh kiểu phối hợp mà giả thuyết yêu cầu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tên phím điều khiển hoặc tên thể loại chưa đủ mô tả một cơ chế cốt lõi?
2. Một chương trình cập nhật và vẽ ổn định có chứng minh vòng chơi tạo ra những lựa chọn có ý nghĩa không? Vì sao?
3. Bản MVP và vertical slice trả lời hai câu hỏi khác nhau như thế nào trong cách dùng của bài học?
4. Có thể dùng một danh sách tính năng cố định như “luôn hoãn tài khoản và âm thanh” để thu gọn mọi MVP không? Cần truy từ đâu để quyết định?
5. Nếu vòng thử “Trạm Đổi Dấu” đạt ngưỡng H1 nhưng không đạt ngưỡng H2, nhóm được phép kết luận gì và nên tránh kết luận gì?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–5</summary>

1. Phím là phương tiện nhập, còn thể loại là nhãn khái quát. Cơ chế phải chỉ ra hành động được luật diễn giải, thông tin/ràng buộc và thay đổi trạng thái cùng phản hồi; cùng một phím hoặc thể loại có thể chứa những lựa chọn rất khác nhau.
2. Không. Đó mới là bằng chứng về một mặt của hoạt động kỹ thuật; các hành động có thể vẫn cho cùng hệ quả hoặc người chơi không đọc được khác biệt. Cần kiểm tra lựa chọn, sự đánh đổi và cách người chơi hiểu kết quả trong tình huống thực của lần thử.
3. MVP thử kín trong bài đưa giá trị chính đủ trọn vẹn tới nhóm mục tiêu để học từ hành vi. Vertical slice nhấn mạnh một lát cắt đại diện của chất lượng và quy trình sản xuất. Một bên có tín hiệu về giá trị không tự bảo đảm bên kia có khả năng sản xuất hàng loạt đúng hạn; tên gọi phải đi kèm mục đích và tiêu chí.
4. Không. Truy từ giả thuyết, người chơi và điều kiện sử dụng tới các phụ thuộc của hành trình đầu-cuối. Tài khoản có thể hoãn ở thử đơn chơi tại máy nhưng cần khi kiểm tra trạng thái chung qua nhiều phiên; âm thanh có thể là chính thông tin cần thử chứ không chỉ trang trí.
5. Có tín hiệu rằng nhóm người thử trong điều kiện đã ghi hiểu quy tắc, còn ý muốn tự chơi lại chưa đạt ngưỡng nội bộ của vòng này. Nên xem lại lời giải thích và hành vi, thử thay đổi có giả thuyết về lựa chọn/nhịp độ hoặc cân nhắc dừng hướng. Không suy ra cơ chế đã có thị trường, cũng không kết luận mọi người đều chán; mẫu nhỏ và các ngưỡng này không đại diện cho toàn bộ người chơi.

</details>

## Checklist nghiệm thu phạm vi MVP

- [ ] Mô tả cơ chế bằng hành động, thông tin, luật, hệ quả và phản hồi; không chỉ ghi nút hoặc tên thể loại.
- [ ] Ghi rõ người chơi mục tiêu, thiết bị, cách tham gia và điều kiện thử của đúng vòng kiểm chứng.
- [ ] Liên kết từng giả thuyết với hành vi cần quan sát và một quyết định cụ thể sau thử.
- [ ] Truy đủ phụ thuộc bắt buộc của luồng mở bản dựng, bắt đầu, chơi, kết thúc và chơi lại/rời đi.
- [ ] Tách phần giữ và phần hoãn bằng lý do gắn với giả thuyết; không để nút giả gây hiểu nhầm về phạm vi.
- [ ] Tính cả tích hợp, nghiệm thu, chuẩn bị chơi thử và dự phòng trong giới hạn nguồn lực đã ghi.
- [ ] Có quy ước cho input ở biên, phiên đã kết thúc, chơi lại và gián đoạn/mất tiêu điểm khi tình huống có chúng.
- [ ] Viết ca nghiệm thu có đầu vào và kết quả mong đợi đủ tái hiện; chặn phiên thử khi lỗi làm sai luật.
- [ ] Tách thao tác thực, lời nói dự định, trợ giúp và lỗi kỹ thuật trong biên bản; chỉ thu dữ liệu cần cho phép thử.
- [ ] Đặt ngưỡng trước khi xem kết quả, ghi giới hạn của mẫu/điều kiện và không biến tín hiệu thử kín thành bằng chứng phát hành hoặc phù hợp thị trường.

## Ghi nhớ khi chốt một phạm vi

Một cơ chế cốt lõi tốt để bắt đầu là cơ chế giúp nhóm học được điều quan trọng về trải nghiệm với phạm vi có thể làm và có thể thử. MVP giữ một giá trị chính đủ trọn vẹn cho người chơi, cùng mức ổn định và phản hồi cần để diễn giải kết quả. Sau mỗi vòng, điều cần tăng trước là mức rõ ràng của quyết định, không nhất thiết là số tính năng.

## Tài liệu tham khảo

- [Agile Alliance: Minimum Viable Product](https://agilealliance.org/glossary/mvp/) — tra mục đích học hỏi đã được kiểm chứng và phân biệt MVP với cách hiểu đơn thuần là tập tính năng nhỏ.
- [Unity Learn: Plan and scope your prototype](https://learn.unity.com/pathway/creative-core/unit/prototyping/tutorial/plan-and-scope-your-prototype-3?version=6.3) — hướng dẫn chính thức về xác định tương tác quan trọng, phụ thuộc và ưu tiên phạm vi nguyên mẫu.
- [Rami Ismail: Prototypes & Vertical Slice](https://ltpf.ramiismail.com/prototypes-and-vertical-slice/) — bài viết từ người làm game về mục đích khác nhau của thử ý tưởng và kiểm chứng khả năng sản xuất.
