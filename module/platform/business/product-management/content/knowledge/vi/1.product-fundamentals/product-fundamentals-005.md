# Các giai đoạn trước ra mắt, tìm độ phù hợp và mở rộng sản phẩm

> **Trọng tâm bài học:** Nhận diện giai đoạn của một sản phẩm bằng loại bất định còn lại và bằng chứng về giá trị, không bằng ngày ra mắt hay tuổi công ty. **Nguyên tắc cốt lõi:** Chỉ tăng mức đầu tư khi đã biết mình cần kiểm chứng điều gì; giá trị lặp lại ở một phân khúc chưa tự bảo đảm có thể mở rộng sang mọi khách hàng.

## Mục tiêu học tập

- Phân biệt trước ra mắt, tìm độ phù hợp và mở rộng bằng câu hỏi quyết định cùng loại bằng chứng tương ứng.
- Thiết kế một phép thử có giả thuyết, phạm vi, điều kiện dừng và quyết định sau thử nghiệm.
- Tính tỷ lệ kích hoạt, duy trì và trả phí với mẫu số, phân khúc và cửa sổ quan sát nhất quán.
- Đánh giá giới hạn của tín hiệu PMF, phân biệt tương quan giữa các cohort với quan hệ nhân quả.
- Lập hồ sơ quyết định tiếp tục, điều chỉnh hoặc giảm tốc dựa trên giá trị, kinh tế và năng lực phục vụ.

Một sản phẩm không đi từ ý tưởng đến tăng trưởng chỉ bằng việc hoàn thành danh sách tính năng. Ở mỗi giai đoạn, nhóm phải giải quyết một loại bất định khác nhau: vấn đề có đáng giải quyết không, giải pháp có tạo ra giá trị lặp lại không, và doanh nghiệp có thể cung cấp giá trị đó cho nhiều người hơn một cách bền vững không.

Trong quản lý sản phẩm, nhận biết đúng giai đoạn giúp chọn đúng câu hỏi, ưu tiên đúng việc và dùng đúng số liệu. Chạy chiến dịch thu hút hàng nghìn người khi chưa có ai quay lại thường chỉ làm tăng chi phí. Ngược lại, tiếp tục phỏng vấn khám phá vô thời hạn khi đã có nhu cầu rõ ràng và năng lực phục vụ tốt có thể khiến nhóm bỏ lỡ cơ hội mở rộng.

## 1. Ba giai đoạn và ba câu hỏi trung tâm

| Giai đoạn | Câu hỏi cần trả lời | Công việc trọng tâm | Loại bằng chứng có ích |
|---|---|---|---|
| Trước ra mắt | Ai có vấn đề đáng giải quyết, và giải pháp tối thiểu nào có thể giúp họ? | Khám phá vấn đề, chọn phân khúc, kiểm chứng giả thuyết, chuẩn bị vận hành | Hành vi hiện tại, chi phí của vấn đề, thử nghiệm giải pháp, cam kết thực tế |
| Tìm độ phù hợp sản phẩm–thị trường | Một nhóm khách hàng có liên tục nhận được đủ giá trị để ở lại hoặc tiếp tục mua không? | Cải thiện giá trị cốt lõi, kích hoạt, duy trì, mức giá và định vị | Cohort sử dụng lặp lại, kết quả khách hàng đạt được, gia hạn hoặc mua lại, lý do rời bỏ |
| Mở rộng | Có thể tái tạo kết quả đó cho nhiều khách hàng hơn mà vẫn kiểm soát chất lượng và kinh tế không? | Kênh tăng trưởng, hệ thống vận hành, năng lực kỹ thuật, tổ chức và hiệu quả chi phí | Khả năng tái tạo theo kênh, hiệu quả theo cohort, chất lượng dịch vụ, chi phí và năng lực phục vụ |

“Ra mắt” là một sự kiện đưa sản phẩm tới một nhóm người dùng, không phải bằng chứng rằng sản phẩm đã phù hợp thị trường. Sản phẩm có thể ra mắt thử nghiệm, ra mắt công khai rồi vẫn phải quay lại sửa giả thuyết vấn đề hoặc phân khúc.

Ba giai đoạn cũng không phải ba căn phòng đóng kín. Nhóm vẫn nghiên cứu nhu cầu khi đã mở rộng; vẫn cần chú ý độ tin cậy trong thử nghiệm đầu tiên. Điểm khác nhau nằm ở **bất định ưu tiên cần giảm** và **mức đầu tư hợp lý**, không nằm ở việc một hoạt động chỉ được phép xuất hiện ở một giai đoạn.

Một cách nhìn đơn giản:

```mermaid
flowchart TD
    A["Giả thuyết về khách hàng và vấn đề"] --> B["Thử giải pháp trong phạm vi hẹp"]
    B --> C{"Có tạo được giá trị ban đầu?"}
    C -->|Chưa| A
    C -->|Có| D["Theo dõi giá trị lặp lại theo cohort"]
    D --> E{"Bằng chứng lặp lại đủ cho phân khúc?"}
    E -->|Chưa| B
    E -->|Có| F["Thử tái tạo thu hút, phục vụ và thu giá trị"]
    F --> G{"Kinh tế và chất lượng trong giới hạn?"}
    G -->|Chưa| F
    G -->|Có| H["Mở rộng có kiểm soát"]
    H --> I["Theo dõi cohort mới và chỉ số bảo vệ"]
    I -->|Xuất hiện vấn đề giá trị| D
    I -->|Nút thắt vận hành| F
```

Vòng quay lại không có nghĩa là làm y hệt phép thử cũ: nhóm phải sửa giả thuyết, giải pháp hoặc điều kiện phục vụ dựa trên kết quả vừa học được.

Một doanh nghiệp đang lớn có thể đồng thời có sản phẩm cốt lõi ở giai đoạn mở rộng và một dòng sản phẩm mới ở giai đoạn trước ra mắt. Không nên dùng tình trạng của công ty để tự suy ra tình trạng của mọi sản phẩm.

## 2. Trước ra mắt: kiểm chứng điều gì trước khi đầu tư lớn?

### 2.1. Bắt đầu bằng phân khúc và tình huống sử dụng

“Mọi người đều cần quản lý công việc tốt hơn” không đủ cụ thể để định hướng sản phẩm. Cần xác định được:

- **Người gặp vấn đề:** Ai trực tiếp trải nghiệm khó khăn? Trong hoàn cảnh nào?
- **Công việc cần hoàn thành:** Họ muốn đạt kết quả gì, không chỉ muốn có tính năng gì?
- **Giải pháp hiện tại:** Họ dùng công cụ khác, thao tác thủ công, thuê người hay chấp nhận không giải quyết?
- **Mức độ đáng giải quyết:** Vấn đề xảy ra thường xuyên đến đâu, gây mất thời gian, tiền bạc hoặc rủi ro gì?
- **Người quyết định và người trả tiền:** Có trùng với người sử dụng không?
- **Rào cản thay đổi:** Vì sao họ chưa đổi sang một cách làm khác?

Ví dụ, thay vì “phần mềm cho quán cà phê”, một điểm bắt đầu rõ hơn là: “Chủ quán có một đến ba điểm bán cần đối chiếu tiền cuối ca; nhân viên đang gửi ảnh sổ ghi chép qua tin nhắn, khiến chủ quán khó xác định nguyên nhân chênh lệch.” Chủ quán có thể là người mua nhưng nhân viên mới là người sử dụng hằng ngày. Nếu giải pháp tiện cho chủ mà làm nhân viên mất thêm công, khả năng được dùng thực tế sẽ thấp.

### 2.2. Tách giả thuyết vấn đề, giải pháp và kinh doanh

Một ý tưởng thường chứa nhiều giả thuyết khác nhau. Cần tách chúng để biết thử nghiệm thất bại đang bác bỏ điều gì.

| Nhóm giả thuyết | Ví dụ | Cách kiểm chứng ban đầu |
|---|---|---|
| Vấn đề và nhu cầu | Việc đối chiếu cuối ca thường xuyên gây khó khăn cho phân khúc đã chọn | Tìm hiểu các lần gần nhất, xem cách xử lý và dấu vết công việc khi được cho phép |
| Giá trị của giải pháp | Một biểu mẫu chốt ca có bước giải thích chênh lệch giúp họ hoàn thành công việc tốt hơn | Thử quy trình mẫu hoặc dịch vụ thủ công hỗ trợ, quan sát kết quả |
| Khả năng sử dụng | Nhân viên có thể hoàn thành quy trình trong điều kiện làm việc thực tế | Thử tác vụ, quan sát lỗi, thời gian và điểm cần trợ giúp |
| Khả thi và vận hành | Nhóm có thể lưu dữ liệu đúng, hỗ trợ khách và xử lý sự cố với nguồn lực hiện có | Thử luồng đầu cuối, kiểm tra phương án hỗ trợ và phục hồi |
| Khả năng kinh doanh | Chủ quán sẵn sàng trả tiền ở mức có thể duy trì dịch vụ | Thử đề nghị trả phí hoặc pilot có điều kiện rõ ràng; theo dõi thanh toán và tiếp tục sử dụng |

Phỏng vấn có thể giúp hiểu hoàn cảnh nhưng không tự chứng minh người dùng sẽ duy trì sử dụng. Một lần thanh toán có giá trị hơn lời khen về mức sẵn lòng mua, nhưng cũng chưa chứng minh khả năng gia hạn. Không có một phép thử đơn lẻ nào thay thế mọi loại bằng chứng.

### 2.3. Chọn phép thử theo rủi ro, không theo độ đẹp của bản demo

Trước mỗi thử nghiệm, nên ghi ngắn gọn:

```text
Phân khúc:
Giả thuyết rủi ro nhất:
Hành vi/kết quả cần quan sát:
Cách thử và thời gian quan sát:
Điều kiện được tính là thành công:
Điều kiện phải dừng hoặc sửa:
Giới hạn của bằng chứng:
Quyết định sẽ đưa ra sau thử nghiệm:
```

Chọn cách thử rẻ nhất nhưng đủ phù hợp với câu hỏi:

- **Phỏng vấn về trải nghiệm đã xảy ra:** tốt cho việc hiểu vấn đề và cách xoay xở, yếu hơn khi dùng để dự đoán hành vi mua trong tương lai.
- **Trang giới thiệu và đăng ký quan tâm:** giúp kiểm tra thông điệp, nguồn tiếp cận và mức quan tâm ban đầu; chưa chứng minh người đăng ký sẽ dùng được hoặc quay lại.
- **Nguyên mẫu tương tác:** giúp kiểm tra cách hiểu và khả năng hoàn thành tác vụ; chưa chứng minh độ tin cậy của sản phẩm thật.
- **Dịch vụ có người hỗ trợ thủ công:** giúp kiểm tra liệu kết quả có đáng giá trước khi tự động hóa; phải tách giá trị sản phẩm khỏi giá trị của sự chăm sóc đặc biệt.
- **Pilot với sản phẩm chạy được:** giúp quan sát quy trình thật, lặp lại và vận hành; thường tốn kém hơn và cần phạm vi hỗ trợ rõ ràng.

Không dùng thử nghiệm để khiến người tham gia hiểu sai mức độ sẵn sàng của sản phẩm. Nếu mới thu thập đăng ký, cần nói rõ chưa cung cấp dịch vụ; nếu có đặt cọc, cần nêu điều kiện hoàn tiền và thực hiện đúng cam kết. Chỉ thu thập dữ liệu cần thiết, xin phép khi quan sát tài liệu hoặc thao tác của khách hàng.

### 2.4. Hiểu đúng sản phẩm khả dụng tối thiểu

Sản phẩm khả dụng tối thiểu, thường gọi là MVP, là một phiên bản hoặc cách cung cấp giá trị đủ để học về giả thuyết quan trọng trong điều kiện thực tế. “Tối thiểu” nói về phạm vi, không cho phép bỏ qua tính an toàn, tính đúng đắn của dữ liệu hay lời hứa cơ bản với người dùng.

Với ví dụ chốt ca, MVP có thể chỉ gồm tạo một ca, nhập số tiền cần đối chiếu, ghi lý do chênh lệch và để chủ quán xem kết quả. Nó chưa cần quản lý kho, chương trình khách hàng thân thiết hay báo cáo nhiều chi nhánh. Tuy nhiên, việc mất dữ liệu chốt ca hoặc hiển thị sai số tiền có thể phá hỏng ngay giá trị cốt lõi nên không thể được coi là phần có thể bỏ qua.

Ưu tiên tính năng ở giai đoạn này nên xét cả **giá trị cho khách hàng** và **giá trị học hỏi**. Một chức năng đẹp nhưng không kiểm chứng giả thuyết nào quan trọng thường kém ưu tiên hơn một luồng ngắn giúp biết người dùng có thật sự hoàn thành công việc hay không.

### 2.5. Chuẩn bị một lần ra mắt có thể học được

Trước khi mở pilot, cần đủ điều kiện để biết chuyện gì đã xảy ra và hỗ trợ khi có vấn đề:

1. Chọn rõ nhóm được mời, điều kiện tham gia và phạm vi sản phẩm.
2. Viết lời hứa giá trị đúng với khả năng hiện tại.
3. Định nghĩa sự kiện cần đo, mẫu số và kết quả thành công của khách hàng.
4. Có hướng dẫn bắt đầu, đầu mối hỗ trợ và cách ghi nhận phản hồi.
5. Kiểm tra luồng cốt lõi, dữ liệu, quyền truy cập và phương án xử lý sự cố.
6. Xác định ai quyết định mở rộng, tạm dừng hoặc thu hẹp pilot.

Đầu ra mong muốn không phải “đã có một ứng dụng”, mà là một giả thuyết đủ rõ, một giải pháp có thể thử, và một thiết kế học hỏi có khả năng thay đổi quyết định đầu tư tiếp theo.

## 3. Tìm độ phù hợp: giá trị phải được chứng minh qua hành vi lặp lại

### 3.1. Độ phù hợp sản phẩm–thị trường là gì?

Độ phù hợp sản phẩm–thị trường, thường gọi là product–market fit hoặc PMF, là tình trạng một sản phẩm đáp ứng đủ tốt một nhu cầu có ý nghĩa của một thị trường cụ thể để tạo ra nhu cầu và việc sử dụng hoặc mua hàng có thể duy trì. Trong thực hành, đây là một kết luận dựa trên nhiều bằng chứng, không phải một chứng chỉ có ngưỡng cố định cho mọi sản phẩm.

Luôn hỏi thêm: phù hợp **với ai**, **cho công việc gì**, **trong hoàn cảnh nào**, **với mức giá và cách cung cấp nào**? Một giải pháp có thể phù hợp với quán một điểm bán nhưng không phù hợp chuỗi lớn cần phân quyền phức tạp. Kết quả tốt ở nhóm được người sáng lập hỗ trợ trực tiếp cũng chưa chắc tái hiện được ở người tự đăng ký.

PMF không vĩnh viễn. Thói quen khách hàng, đối thủ, chi phí hoặc nền tảng phân phối thay đổi đều có thể làm giảm mức phù hợp.

### 3.2. Phân biệt thu hút, kích hoạt và duy trì

- **Thu hút:** Người dùng biết đến và bắt đầu tiếp cận sản phẩm bằng cách nào?
- **Kích hoạt:** Họ đã thực hiện hành động đầu tiên thể hiện việc chạm tới giá trị cốt lõi chưa?
- **Duy trì:** Họ có tiếp tục thực hiện hành vi có giá trị trong những khoảng thời gian phù hợp không?
- **Thu giá trị:** Doanh nghiệp có nhận lại giá trị qua trả phí, gia hạn hoặc cơ chế kinh doanh tương ứng không?

Đăng ký không tự động là kích hoạt. Mở ứng dụng không tự động là nhận giá trị. Với công cụ chốt ca, một mốc kích hoạt khả dĩ là quán hoàn thành ca đầu tiên và chủ quán xem được kết quả, thay vì chỉ tạo tài khoản.

Nhịp duy trì phải phù hợp với công việc. Công cụ dùng mỗi ca có thể cần theo dõi theo tuần hoặc ngày; công cụ khai thuế theo mùa không nên bị đánh giá bằng việc phải mở hằng ngày. Với sản phẩm ít có nhu cầu mua lại, kết quả hoàn thành công việc, chất lượng dịch vụ, giới thiệu và khả năng tiếp cận nhu cầu mới có thể quan trọng hơn tỷ lệ quay lại ngắn hạn.

### 3.3. Dùng cohort để tránh bị tăng trưởng tổng che khuất

Cohort là một nhóm người dùng hoặc tài khoản có chung một điều kiện bắt đầu, chẳng hạn cùng kích hoạt trong một tuần. Theo dõi từng cohort giúp thấy liệu nhóm đến sau có nhận và duy trì giá trị tốt hơn không.

Ví dụ định nghĩa cho một thử nghiệm, không phải tiêu chuẩn áp dụng chung:

> Một quán được tính là “duy trì ở tuần 4” nếu đã kích hoạt trong tuần bắt đầu và có ít nhất ba ca được chốt hợp lệ trong tuần thứ tư sau tuần kích hoạt. Mẫu số là toàn bộ quán đã kích hoạt trong cohort ban đầu.

```text
Tỷ lệ duy trì tuần 4
= Số quán trong cohort đạt điều kiện ở tuần 4
  / Tổng số quán đã kích hoạt trong cohort đó
```

Nếu 20 quán kích hoạt và 12 quán đạt điều kiện tuần 4, tỷ lệ là 12/20 = 60%. Không đổi mẫu số thành số quán còn hoạt động ở tuần 3 vì như vậy đã bỏ mất những quán rời sớm. Cũng không so cohort mới được một tuần với cohort đã có đủ bốn tuần quan sát.

Tỷ lệ tổng có thể tăng chỉ vì nhóm vừa mua thêm nhiều lượt đăng ký mới. Vì thế, cần xem cả số lượng tuyệt đối, tỷ lệ, cơ cấu phân khúc, nguồn khách và tuổi của cohort. Tập dữ liệu nhỏ thường chỉ cho bằng chứng định hướng; một vài khách hàng có thể làm tỷ lệ dao động rất lớn.

### 3.4. Kết hợp số liệu với lý do phía sau

Các tín hiệu ủng hộ độ phù hợp có thể gồm:

- Người dùng lặp lại công việc cốt lõi mà không cần liên tục thúc ép.
- Khách hàng mô tả được kết quả cụ thể họ nhận được, thay vì chỉ nhận xét giao diện đẹp.
- Có gia hạn, mua lại hoặc tiếp tục trả tiền theo chu kỳ phù hợp.
- Khách hàng chủ động giới thiệu và người được giới thiệu cũng nhận được giá trị.
- Một phân khúc rõ ràng có kết quả tốt qua nhiều cohort, không chỉ ở một nhóm quan hệ quen biết.

Tín hiệu cảnh báo gồm lượt đăng ký cao nhưng ít kích hoạt; kích hoạt tốt nhưng nhanh chóng ngừng dùng; chỉ dùng khi có trợ cấp hoặc người sáng lập làm thay; người trả tiền không thấy kết quả; khách hàng phải dùng thêm cách làm cũ để hoàn thành phần việc quan trọng.

Không xem bất kỳ tín hiệu nào là điều kiện đủ. Giới thiệu có thể do phần thưởng; trả phí có thể do hợp đồng chưa đến hạn hủy; tỷ lệ sử dụng cao có thể do bắt buộc trong tổ chức. Cần hỏi “cơ chế nào đang tạo ra con số này?” trước khi kết luận.

Phỏng vấn người ở lại và người rời bỏ giúp phân biệt:

- Sản phẩm giải sai vấn đề.
- Giải đúng vấn đề nhưng thao tác quá khó.
- Người dùng chưa tới được giá trị vì khâu bắt đầu kém.
- Giá trị có nhưng không đủ so với giá hoặc chi phí chuyển đổi.
- Nhu cầu tạm thời đã kết thúc, nên không quay lại là điều bình thường.

### 3.5. Điều chỉnh định vị và lộ trình từ bằng chứng

Ở giai đoạn tìm độ phù hợp, lộ trình nên thể hiện các kết quả cần cải thiện và giả thuyết cần kiểm chứng, không chỉ liệt kê tính năng theo tháng.

Ví dụ:

| Vấn đề quan sát | Hướng ưu tiên | Kết quả cần kiểm chứng |
|---|---|---|
| Quán đăng ký nhưng nhân viên không hiểu cách bắt đầu | Giảm bước thiết lập, dùng dữ liệu mẫu, cải thiện hướng dẫn | Nhiều quán hoàn thành ca đầu tiên hơn trong cùng cửa sổ quan sát |
| Nhân viên chốt ca nhưng chủ quán không đọc kết quả | Làm rõ thông tin chênh lệch, cải thiện cách thông báo | Chủ quán xem và xử lý các ca cần chú ý thường xuyên hơn |
| Nhóm một điểm bán dùng tốt, nhóm nhiều điểm bán bỏ sớm | Thu hẹp định vị trước; nghiên cứu riêng nhu cầu chuỗi | Tái tạo giá trị ở phân khúc ưu tiên thay vì mở rộng tính năng thiếu căn cứ |

Không thêm mọi yêu cầu để giữ mọi khách hàng. Cần phân biệt yêu cầu làm mạnh giá trị cốt lõi cho phân khúc mục tiêu với yêu cầu kéo sản phẩm sang một thị trường khác.

## 4. Mở rộng: nhân rộng một cơ chế đã có bằng chứng

### 4.1. Mở rộng không chỉ là mua thêm lưu lượng

Mở rộng có thể là tăng số khách trong phân khúc hiện tại, thêm một kênh thu hút, thêm khu vực địa lý, thêm phân khúc hoặc thêm trường hợp sử dụng. Những hướng này có mức rủi ro khác nhau.

Tăng khách trong cùng phân khúc qua một kênh đã biết thường khác với bán cho khách doanh nghiệp lớn có quy trình mua, bảo mật và hỗ trợ mới. Mỗi lần đổi phân khúc, mức giá hoặc cách phân phối quan trọng đều cần kiểm chứng lại các giả thuyết liên quan. Không lấy PMF ở thị trường cũ làm bằng chứng thay thế.

Để mở rộng có cơ sở, nhóm cần hiểu được một vòng lặp có thể tái tạo:

```text
Tiếp cận đúng khách → khách bắt đầu → nhận giá trị
       → duy trì hoặc mua lại → doanh nghiệp thu giá trị
       → có nguồn lực phục vụ và thu hút khách tiếp theo
```

Nếu một mắt xích chỉ chạy nhờ nỗ lực đặc biệt của một cá nhân, cần kiểm tra xem có thể chuẩn hóa, tự động hóa hoặc bố trí nguồn lực tương ứng không.

### 4.2. Kiểm tra cả kinh tế lẫn năng lực phục vụ

Một sản phẩm được yêu thích vẫn có thể không mở rộng bền vững nếu chi phí thu hút và phục vụ vượt xa giá trị thu được. Ngược lại, giảm chi phí bằng cách làm hỏng trải nghiệm cốt lõi cũng có thể phá hủy độ phù hợp vừa đạt được.

Các chỉ số cần lựa chọn theo mô hình kinh doanh, có thể gồm:

- **Chi phí thu hút khách hàng trả phí (CAC):** Tổng chi phí thu hút thuộc phạm vi đã định nghĩa chia cho số khách trả phí mới tương ứng. Cần nói rõ đã tính chi phí nhân sự bán hàng, công cụ và khuyến mại hay chưa.
- **Lãi đóng góp trên khách hàng:** Doanh thu trừ các chi phí biến đổi phục vụ khách hàng theo định nghĩa nhất quán, như hạ tầng theo mức dùng, xử lý thanh toán và hỗ trợ biến đổi.
- **Thời gian hoàn vốn thu hút:** Thời gian tích lũy lãi đóng góp để bù chi phí thu hút. Phép chia CAC cho lãi đóng góp hằng tháng chỉ là ước tính đơn giản nếu mức đóng góp tương đối ổn định và khách vẫn còn sử dụng.
- **Rời bỏ, gia hạn và mở rộng doanh thu:** Giúp hiểu khách có tiếp tục trả tiền và tăng mức sử dụng không; phải tách tác động tăng giá hoặc bán thêm khỏi việc mất khách.
- **Năng lực phục vụ:** Số giờ hỗ trợ, thời gian thiết lập, lỗi ảnh hưởng luồng cốt lõi, độ trễ và thời gian xử lý sự cố.

Ví dụ minh họa: chi phí thu hút một quán trả phí là 600.000 đồng; doanh thu mỗi tháng là 150.000 đồng; chi phí biến đổi tương ứng là 50.000 đồng. Lãi đóng góp ước tính là 100.000 đồng/tháng, nên thời gian hoàn vốn đơn giản là 600.000/100.000 = 6 tháng. Nếu nhiều quán rời đi sau hai tháng, giả định “có sáu tháng đóng góp” không còn đúng. Chỉ số hoàn vốn này cũng không tự chứng minh doanh nghiệp có lãi vì chưa tính toàn bộ chi phí cố định và thời điểm thu, chi tiền.

Không nên dự phóng giá trị trọn đời khách hàng quá chính xác khi dữ liệu duy trì còn ngắn hoặc biến động. Quan sát dòng đóng góp thực tế của cohort đã đủ tuổi thường hữu ích hơn một con số lớn tạo từ giả định lạc quan.

### 4.3. Tăng có kiểm soát và dùng chỉ số bảo vệ

Khi tăng ngân sách hoặc lượng khách, ngoài chỉ số chính cần có chỉ số bảo vệ để tránh đạt tăng trưởng bằng cách làm hỏng chất lượng.

| Thử mở rộng | Chỉ số chính có thể chọn | Chỉ số bảo vệ |
|---|---|---|
| Tăng chi tiêu ở một kênh | Số khách trả phí mới phù hợp phân khúc | CAC, kích hoạt, duy trì theo cohort của kênh đó |
| Tự động hóa khâu bắt đầu | Tỷ lệ khách tự hoàn thành thiết lập | Lỗi thiết lập, thời gian tới giá trị đầu tiên, yêu cầu hỗ trợ |
| Mở sang địa bàn mới | Khách đạt giá trị và tiếp tục trả phí tại địa bàn đó | Chất lượng hỗ trợ, mức phù hợp thông điệp, chi phí phục vụ |
| Đẩy mạnh giới thiệu | Người được giới thiệu kích hoạt và duy trì | Gian lận ưu đãi, chất lượng khách, chi phí thưởng |

Tăng từng bước giúp nhận biết nút thắt mới. Chẳng hạn, từ 20 lên 40 khách có thể làm lộ việc hỗ trợ thủ công không đáp ứng kịp; từ 40 lên 200 khách có thể làm lộ vấn đề phân quyền hoặc độ tin cậy. Những mốc này chỉ minh họa cách tăng dần, không phải quy tắc về quy mô đúng.

Các khoản đầu tư kỹ thuật, dữ liệu, bán hàng và hỗ trợ cần phục vụ nút thắt thật. Xây hệ thống phức tạp quá sớm làm chậm học hỏi; trì hoãn xử lý một rủi ro chất lượng đã rõ lại có thể gây thiệt hại cho khách hàng.

## 5. Quyết định chuyển giai đoạn bằng bằng chứng, không bằng lịch

Không có một tỷ lệ duy trì, số khách hay doanh thu duy nhất đủ để chuyển giai đoạn trong mọi thị trường. Trước mỗi chu kỳ, nhóm cần thống nhất điều kiện ra quyết định phù hợp với nhịp dùng, giá, mức rủi ro và nguồn lực của sản phẩm.

Một bảng kiểm ra quyết định có thể gồm:

| Cửa quyết định | Cần biết trước khi đầu tư tiếp | Kết quả nếu chưa đủ bằng chứng |
|---|---|---|
| Từ khám phá sang thử giải pháp thật | Phân khúc và vấn đề đủ rõ; giải pháp có khả năng tạo giá trị; rủi ro không chấp nhận được đã có phương án xử lý | Làm rõ giả thuyết, thu hẹp phạm vi hoặc đổi cách thử |
| Từ pilot sang tìm độ phù hợp có hệ thống | Đo được giá trị ban đầu; có người dùng thực; biết các điểm rơi trong hành trình | Sửa phép đo hoặc luồng cốt lõi trước khi tăng số người tham gia |
| Từ tìm độ phù hợp sang mở rộng | Giá trị lặp lại ở phân khúc cụ thể qua nhiều cohort; có bằng chứng trả phí phù hợp; cơ chế thu hút và phục vụ có triển vọng tái tạo | Tiếp tục thử trong phân khúc, sửa giá trị hoặc đổi giả thuyết |
| Tiếp tục tăng quy mô | Khách mới vẫn có chất lượng; kinh tế và dịch vụ không xấu đi vượt giới hạn đã thống nhất | Giảm tốc, xử lý nút thắt hoặc quay lại kiểm chứng |

Không nhất thiết phải đạt mức hoàn hảo rồi mới chuyển. Có thể đầu tư một phần để thu thêm bằng chứng, nhưng phải nói rõ phần nào đã biết, phần nào còn là giả định và mức tổn thất có thể chấp nhận.

Nhật ký quyết định ngắn giúp tránh diễn giải lại kết quả theo ý muốn:

```text
Quyết định: tiếp tục / điều chỉnh / đổi hướng / dừng.
Bằng chứng ủng hộ:
Bằng chứng trái chiều:
Giới hạn dữ liệu và giả định còn mở:
Phạm vi đầu tư tiếp theo:
Người chịu trách nhiệm và thời điểm xem lại:
Điều kiện buộc phải xem lại sớm:
```

“Dừng” có thể là dừng một tính năng, một kênh hay một phân khúc, không nhất thiết đóng toàn bộ sản phẩm. “Đổi hướng” cần chỉ rõ giả thuyết nào thay đổi; chỉ đổi màu giao diện mà vẫn giữ vấn đề không có nhu cầu không phải là điều chỉnh chiến lược có ý nghĩa.

## 6. Sản phẩm mẫu: hồ sơ quyết định của Chốt Ca

Toàn bộ tên sản phẩm và số liệu dưới đây là **giả định phục vụ học tập**, không phải dữ liệu thị trường hoặc ngưỡng chuẩn.

### Bước A: trước ra mắt

Nhóm xây “Chốt Ca” cho chủ quán cà phê có một đến ba điểm bán. Qua trao đổi về các ca gần nhất với 12 chủ quán, nhóm thấy một mẫu vấn đề đáng thử: nhân viên đã ghi số liệu nhưng chủ quán mất thời gian hỏi lại để giải thích chênh lệch. Mẫu nhỏ này giúp định hình giả thuyết, chưa đủ để ước tính tỷ lệ gặp vấn đề trong toàn thị trường.

Nhóm thử nguyên mẫu với tám nhân viên thuộc bốn quán. Một số người nhầm số tiền dự kiến với số tiền thực đếm. Nhóm sửa cách đặt nhãn và giải thích, sau đó chuẩn bị pilot chạy được với luồng chốt ca và xem kết quả. Việc thử nguyên mẫu chỉ chứng minh được một phần khả năng thao tác, chưa đủ để tuyên bố người dùng sẽ duy trì.

### Bước B: sau ra mắt thử nghiệm, tìm độ phù hợp

Nhóm theo dõi hai cohort liên tiếp trong cùng phân khúc. Định nghĩa được cố định trước khi đọc kết quả:

- Được mời: quán đáp ứng điều kiện phân khúc và được mời vào pilot.
- Kích hoạt: trong bảy ngày sau lời mời, quán chốt được ca đầu tiên và chủ quán xem kết quả.
- Duy trì tuần 4: trong tuần thứ tư sau tuần kích hoạt, quán có ít nhất ba ca chốt hợp lệ.
- Trả phí: quán đã kích hoạt và thực hiện thanh toán đầu tiên trước khi kết thúc tuần 4; đây chưa phải gia hạn.
- Cả hai cohort đều đã có đủ thời gian quan sát và không bị trộn các quán mới tham gia chưa đủ tuổi.

| Chỉ số | Cohort A | Cohort B |
|---|---:|---:|
| Số quán được mời | 25 | 30 |
| Số quán kích hoạt | 20 | 24 |
| Tỷ lệ kích hoạt trên số được mời | 20/25 = 80% | 24/30 = 80% |
| Số quán duy trì tuần 4 | 12 | 18 |
| Tỷ lệ duy trì tuần 4 trên số kích hoạt | 12/20 = 60% | 18/24 = 75% |
| Số quán trả phí trước hết tuần 4 | 8 | 12 |
| Tỷ lệ trả phí trên số kích hoạt | 8/20 = 40% | 12/24 = 50% |

Sau cohort A, nhóm đã làm rõ hướng dẫn giải thích chênh lệch. Cohort B có kết quả duy trì và trả phí tốt hơn, trong khi tỷ lệ kích hoạt bằng nhau. Đây là tín hiệu đáng nghiên cứu thêm, không tự chứng minh thay đổi hướng dẫn là nguyên nhân: hai cohort có thể khác về quán tham gia, thời điểm hoặc mức hỗ trợ. Muốn khẳng định quan hệ nhân quả cần thiết kế so sánh phù hợp hơn và đủ dữ liệu.

Quyết định hợp lý lúc này là tiếp tục kiểm chứng giá trị lặp lại, theo dõi thêm gia hạn và tìm hiểu người rời bỏ, thay vì dùng bảng trên để tuyên bố đã có PMF cho mọi loại quán. Cũng cần ghi riêng thời gian hỗ trợ từng quán để biết kết quả tốt có phụ thuộc vào việc nhóm làm thay hay không.

### Bước C: thử mở rộng một cơ chế cụ thể

Giả sử các cohort theo dõi tiếp sau đó tiếp tục cho thấy kết quả tốt ở quán một điểm bán; nhóm có bằng chứng gia hạn và hiểu được chi phí phục vụ. Lúc này, một thử nghiệm mở rộng có thể là tăng số khách qua đúng kênh đang hiệu quả, vẫn giữ phân khúc đó và theo dõi riêng cohort mới.

Nhóm không đồng thời thêm nhiều địa bàn, đổi giá và bán cho chuỗi lớn, vì nếu kết quả xấu sẽ khó biết nguyên nhân. Nếu khách mới cần quá nhiều hỗ trợ hoặc duy trì giảm, nhóm giảm tốc để sửa cơ chế bắt đầu hoặc kênh nhắm chọn. Nếu giá trị và kinh tế vẫn được tái tạo, nhóm mới tăng thêm phạm vi đầu tư.

Tình huống cho thấy cùng một sản phẩm nhưng câu hỏi thay đổi theo giai đoạn: ban đầu là “chênh lệch cuối ca có đáng giải quyết không?”, sau đó là “quán có dùng và trả tiền lặp lại không?”, rồi mới tới “có thể phục vụ nhiều quán hơn với chất lượng và chi phí phù hợp không?”.

### Đầu ra hoàn chỉnh tại cuối bước B

Không dùng giả định thuận lợi ở bước C để bổ sung bằng chứng cho bước B. Với đúng dữ liệu A và B hiện có, nhóm có thể bàn giao hồ sơ sau cho người duyệt đầu tư:

| Trường quyết định | Nội dung đã chốt |
|---|---|
| Quyết định hiện tại | Tiếp tục tìm độ phù hợp; chưa duyệt mở rộng thu hút đại trà |
| Phạm vi | Chốt ca cho quán cà phê một đến ba điểm bán như pilot; chưa suy rộng sang chuỗi lớn |
| Bằng chứng ủng hộ | Cả hai cohort kích hoạt 80%; duy trì tuần 4 từ 60% lên 75%; thanh toán đầu tiên từ 40% lên 50% trên số kích hoạt |
| Giới hạn | Mẫu nhỏ, hai cohort không ngẫu nhiên; chưa có dữ liệu gia hạn hoặc chi phí hỗ trợ; chưa tách kết quả một điểm bán và nhiều điểm bán |
| Đầu tư tiếp theo | Giữ phạm vi luồng chốt ca và xem chênh lệch; tuyển cohort kế tiếp trong cùng phân khúc, ghi riêng số điểm bán, kênh và giờ hỗ trợ từng quán |
| Phép đo | Giữ định nghĩa kích hoạt trong bảy ngày và duy trì tuần 4; ghi ngày thanh toán đầu, ngày đến hạn và kết quả gia hạn theo kỳ của từng quán |
| Nghiên cứu bổ sung | Phỏng vấn cả quán ở lại và rời bỏ về lần chốt ca gần nhất, chi phí chuyển đổi và việc nhóm có làm thay không |
| Người chịu trách nhiệm | PM giữ nhật ký quyết định; phụ trách dữ liệu xác nhận cohort; phụ trách hỗ trợ ghi công sức phục vụ; người duyệt pilot quyết định mức đầu tư |
| Thời điểm xem lại | Khi cohort tiếp theo đủ cửa sổ tuần 4 và nhóm trả phí cần theo dõi đã qua kỳ đến hạn gia hạn đầu tiên; không xem một lần trả tiền là gia hạn |
| Điều kiện xem lại sớm | Sai lệch dữ liệu tiền hoặc quyền truy cập: tạm dừng tuyển mới để xử lý; thiếu sự kiện đo: sửa phép đo trước khi kết luận về duy trì |

**Bộ quy tắc ra quyết định đi kèm hồ sơ:** Đọc các dòng từ trên xuống; dòng về an toàn dữ liệu có ưu tiên cao nhất. “Đủ bằng chứng” phải được hội đồng pilot định nghĩa trước vòng thử tiếp theo theo bối cảnh của sản phẩm, không lấy tỷ lệ 75% trong ví dụ làm chuẩn chung.

| Điều kiện quan sát | Hành động | Bằng chứng phải lưu |
|---|---|---|
| Sai số tiền hoặc lộ dữ liệu giữa các quán | Dừng tăng tuyển mới, xử lý sự cố và kiểm tra lại luồng cốt lõi trước khi tiếp tục | Phạm vi ảnh hưởng, kết quả sửa và người xác nhận |
| Cohort chưa đủ tuổi hoặc phép đo không đáng tin | Chờ đủ cửa sổ hoặc sửa dữ liệu; chưa ra kết luận PMF từ cohort đó | Ngày bắt đầu, ngày kết thúc, phần thiếu và nguyên nhân |
| Đo được giá trị ban đầu nhưng chưa có gia hạn hoặc chi phí phục vụ | Tiếp tục kiểm chứng trong phạm vi hẹp, chưa tăng thu hút đại trà | Tỷ lệ có mẫu số, lý do ở lại/rời bỏ, công sức hỗ trợ |
| Giá trị lặp lại, gia hạn và kinh tế có bằng chứng; chất lượng đạt giới hạn đã duyệt | Duyệt thử tăng một kênh trong phân khúc đã chứng minh, theo dõi cohort riêng | Phạm vi ngân sách, giới hạn chất lượng, ngày xem lại và người có quyền giảm tốc |
| Sau khi tăng, chất lượng hoặc chi phí vượt giới hạn đã duyệt | Giảm tốc hoặc quay lại sửa cơ chế; không tiếp tục chỉ vì số đăng ký tăng | Chỉ số bị vi phạm, tác động tới khách và kế hoạch khắc phục |

### Vì sao thiết kế hồ sơ như vậy?

1. **Tách bằng chứng và giả định:** Hàng “giới hạn” ngăn dữ liệu của bước C giả định bị dùng như kết quả thật ở bước B. Nhờ đó, người duyệt thấy rõ mình đang tài trợ việc học gì.
2. **Cố định đơn vị và mẫu số:** Một quán là một tài khoản quan sát; duy trì dùng toàn bộ quán kích hoạt ban đầu. Phân tách số điểm bán và kênh giúp phát hiện kết quả tốt chỉ tập trung ở một nhóm, thay vì quy công cho thay đổi hướng dẫn.
3. **Đặt cửa quyết định trước ngân sách tăng trưởng:** Giữ pilot cho tới khi có bằng chứng lặp lại và khả năng phục vụ giúp tránh mua thêm khách để che tỷ lệ rời bỏ. Cửa an toàn dữ liệu được ưu tiên hơn chỉ số tăng trưởng vì sản phẩm đang xử lý dữ liệu tiền của khách.
4. **Gắn người phụ trách và cửa sổ xem lại:** Có thể kiểm tra được ai cung cấp phần bằng chứng còn thiếu. Ngày đến hạn gia hạn được theo dõi theo hợp đồng từng quán, không gắn tùy tiện vào mốc tuần 4.

### Nhánh ngoại lệ và tiêu chí nghiệm thu

- **Không có quán kích hoạt:** Với cohort có mẫu số kích hoạt bằng 0, ghi duy trì và trả phí trên số kích hoạt là “không áp dụng”, không ghi 0% hoặc 100%. Vẫn có thể báo kích hoạt 0/n nếu n quán đã được mời và cửa sổ bảy ngày đã kết thúc; ưu tiên tìm nguyên nhân chưa tới giá trị.
- **Cohort chưa đủ tuổi:** Giữ trạng thái “chờ quan sát” và lịch đánh giá riêng; không đưa vào mẫu số của kết quả tuần 4 đã trưởng thành. Nếu hệ thống đo bị lỗi, ghi “chưa xác định do thiếu dữ liệu”, không tự coi mọi quán thiếu sự kiện là rời bỏ.
- **Kết quả chỉ tốt nhờ làm thay:** Ghi riêng cohort có hỗ trợ đặc biệt; thử một nhóm với mức hỗ trợ có thể tái tạo trước khi tăng tuyển mới. Không trộn hai cách phục vụ rồi tuyên bố sản phẩm tự phục vụ đã có PMF.

Tiêu chí bàn giao dạng Given–When–Then:

| Given: điều kiện đầu vào | When: lúc đánh giá | Then: kết quả phải xuất hiện |
|---|---|---|
| Cohort A có 20 quán kích hoạt, 12 duy trì tuần 4 và đã đủ tuổi | Tính tỷ lệ duy trì | Hiển thị 12/20 = 60%, không đổi mẫu số sang số quán còn dùng tuần 3 |
| Cohort mới chỉ được quan sát một tuần | Người duyệt mở báo cáo tuần 4 | Hiển thị chờ quan sát, không dùng cohort đó để khẳng định duy trì giảm |
| Không có quán kích hoạt sau cửa sổ bảy ngày | Tính duy trì trên số kích hoạt | Hiển thị không áp dụng kèm mẫu số 0; tạo nhiệm vụ tìm điểm rơi ở khâu bắt đầu |
| Có đủ bảng A/B nhưng chưa có bằng chứng gia hạn và chi phí phục vụ | Duyệt tăng thu hút đại trà | Ghi quyết định tiếp tục kiểm chứng hẹp và nêu rõ hai phần bằng chứng còn thiếu |

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Ra mắt xong thì ghi “đã có thị trường” | Đánh đồng hoàn thành dự án với nhu cầu thực, nên ngừng học quá sớm | Thay tiêu chí “đã xuất bản” bằng ca sử dụng thật và cửa sổ theo dõi tiếp theo; ra mắt chỉ mở cơ hội quan sát hành vi |
| Nhiều đăng ký thì tuyên bố PMF | Thu hút tốt che việc người dùng chưa nhận giá trị; ngân sách tăng nhưng khách không ở lại | Tách bảng đăng ký, kích hoạt, duy trì, kết quả và trả phí theo cohort; với Chốt Ca, chỉ tạo tài khoản chưa được tính kích hoạt |
| Khách khen thì dự báo khách sẽ mua | Lời nói có chi phí thấp, khác với hành vi có ràng buộc; dễ dự báo doanh thu quá mức | Dùng lời khen để hỏi lý do, rồi thử đề nghị trả phí minh bạch; tách thanh toán đầu tiên khỏi gia hạn |
| MVP thì lỗi dữ liệu cũng chấp nhận được | Nhầm tối thiểu phạm vi với tối thiểu chất lượng, làm mất niềm tin và đo sai giá trị | Bỏ quản lý kho nhưng giữ lưu đúng tiền, quyền truy cập và khả năng xem kết quả; kiểm tra luồng đầu cuối trước pilot |
| Tăng trưởng nhanh thì chắc mở rộng lành mạnh | Có thể đang tăng chi tiêu để thay thế khách rời bỏ hoặc để đội hỗ trợ làm thay | Theo dõi cohort theo kênh, CAC, lãi đóng góp và giờ hỗ trợ; đặt giới hạn giảm tốc trước khi tăng ngân sách |
| Một phân khúc tốt thì phân khúc nào cũng tốt | Công việc, người mua và cách cung cấp khác nhau; tổng trung bình che nhóm mới thất bại | Tách thử nghiệm cho chuỗi lớn hoặc địa bàn mới; kiểm chứng lại giả thuyết thay vì dùng kết quả quán một điểm bán để duyệt tất cả |
| Sản phẩm lâu năm thì tự xếp vào mở rộng | Nhầm tuổi sản phẩm với bằng chứng về giá trị lặp lại, dẫn tới ưu tiên sai nút thắt | Viết câu nhận định kèm bằng chứng duy trì, trả phí và năng lực tái tạo; thiếu phần nào thì đưa phần đó vào phép thử tiếp theo |

## Bài thực hành

Các dữ kiện dưới đây độc lập và đều giả định cho học tập. Không cộng dữ liệu giữa các bài hoặc nhập vào hồ sơ Chốt Ca.

### Bài 1. Phân loại bằng chứng trước khi chọn việc

**Đầu vào:** Ba nhóm độc lập báo cáo: A có 15 cuộc phỏng vấn và một nguyên mẫu chưa được dùng trong công việc thật; B có 40 tài khoản kích hoạt, 20 tiếp tục công việc cốt lõi sau tám tuần và 12 thanh toán lần đầu, chưa đo gia hạn; C có ba cohort trưởng thành trong một phân khúc, có gia hạn, nhưng chưa thử khả năng phục vụ lượng khách gấp đôi.

**Đầu ra:** Lập bảng ba dòng, mỗi dòng nêu giai đoạn làm việc hợp lý nhất, một kết luận chưa được phép đưa ra và một việc nên làm tiếp. Không cần đặt ngưỡng PMF chung.

### Bài 2. Tính tỷ lệ và xử lý cửa sổ chưa đủ

**Đầu vào:** Trong một công cụ đặt lịch, kích hoạt là hoàn tất lịch hẹn đầu tiên trong bảy ngày sau lời mời; duy trì tuần 4 là hoàn tất ít nhất một lịch hẹn trong tuần thứ tư sau tuần kích hoạt. Cohort X đã đủ tuổi: 40 tài khoản được mời, 30 kích hoạt, 18 duy trì tuần 4 và 9 thanh toán đầu trước hết tuần 4. Cohort Y có 25 tài khoản được mời, 20 kích hoạt nhưng mới qua tuần 1. Cohort Z kết thúc cửa sổ kích hoạt với 10 tài khoản được mời và 0 kích hoạt; không có sự cố đo lường.

**Đầu ra:** Tính ba tỷ lệ của X: kích hoạt trên số được mời, duy trì và trả phí trên số kích hoạt. Ghi cách báo cáo tuần 4 của Y và các tỷ lệ áp dụng được cho Z. Nêu một sai lệch sẽ xảy ra nếu coi Y chưa có hành vi tuần 4 là rời bỏ.

### Bài 3. Kiểm tra một đề xuất mở rộng

**Đầu vào:** Một sản phẩm thu 150.000 đồng/khách/tháng, chi phí biến đổi phục vụ là 50.000 đồng/khách/tháng. Tổng chi phí thu hút đã xác định cùng phạm vi là 9.000.000 đồng, đem lại 15 khách trả phí mới. Có 8 khách trong nhóm này rời sau hai tháng, mỗi khách đã đóng đủ hai tháng; 7 khách còn lại vẫn ở lại nên chưa biết tổng thời gian sử dụng.

**Đầu ra:** Tính CAC, lãi đóng góp tháng và hoàn vốn đơn giản. Với một khách rời sau hai tháng, tính phần chi phí thu hút chưa được bù bằng đóng góp. Giải thích vì sao chưa thể dự báo mọi khách đều hoàn vốn, rồi nêu hai phép đo cần bổ sung trước khi tăng ngân sách. Không suy ra lãi/lỗ toàn doanh nghiệp từ dữ kiện này.

### Bài 4. Thiết kế cửa quyết định khi dữ liệu thiếu

**Đầu vào:** Sản phẩm quản lý lớp học có hai cohort 30 giáo viên đã đủ tuổi, mỗi cohort có 21 người hoàn tất sổ điểm ở tuần 4. Định nghĩa kích hoạt là hoàn tất sổ điểm đầu tiên; cả 30 người mỗi cohort đã kích hoạt. Tuy nhiên, người sáng lập đã nhập liệu hộ 12 người trong mỗi cohort. Chưa thu phí, chưa ghi giờ hỗ trợ. Nhóm có thể dành hai tuần để thử cơ chế bắt đầu tự phục vụ với 10 giáo viên mới; cửa sổ này chỉ đủ đo kích hoạt trong bảy ngày, không đủ đo duy trì tuần 4. Dữ liệu học sinh phải được bảo vệ và không được trộn giữa tài khoản.

**Đầu ra:** Viết bản quyết định tối đa 250 từ gồm: điều chưa được kết luận, giả thuyết rủi ro, phạm vi thử hai tuần, một chỉ số chính có mẫu số và thời hạn, hai chỉ số bảo vệ, một điều kiện dừng sớm và lịch đánh giá sau đó. Thêm một tiêu chí Given–When–Then cho trường hợp có yêu cầu nhập liệu hộ. Không coi kết quả hai tuần là bằng chứng duy trì dài hạn.

## Câu hỏi tự kiểm tra

1. Vì sao ra mắt là một sự kiện nhưng không phải bằng chứng đủ về PMF?
2. Kích hoạt và duy trì khác nhau ở đâu; vì sao “mở ứng dụng” có thể không đại diện cho cả hai?
3. Nếu tỷ lệ duy trì tổng tăng nhưng phân khúc khách mới thay đổi, có thể kết luận chất lượng sản phẩm đã tăng không? Vì sao?
4. Khác biệt giữa cắt phạm vi MVP và bỏ điều kiện chất lượng thiết yếu là gì?
5. Tại sao trả phí lần đầu, gia hạn và giới thiệu đều cần được đọc trong bối cảnh thay vì coi là dấu chứng nhận PMF?
6. Khi một sản phẩm đổi từ khách cá nhân sang doanh nghiệp lớn, phần giả thuyết nào cần được kiểm chứng lại dù sản phẩm cũ đã được dùng ổn định?

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

**Bài 1.** Một cách phân loại có cơ sở:

| Nhóm | Giai đoạn làm việc | Chưa được kết luận | Việc tiếp theo |
|---|---|---|---|
| A | Trước ra mắt | Nguyên mẫu và lời nói chưa chứng minh sử dụng lặp lại | Thử tác vụ rồi pilot hẹp trên công việc thật, với lời hứa và điều kiện an toàn rõ ràng |
| B | Tìm độ phù hợp | 20/40 ở lại và thanh toán đầu chưa đủ chứng minh PMF hay gia hạn | Tìm lý do ở lại/rời bỏ, đo gia hạn và theo dõi cohort tiếp theo cùng phân khúc |
| C | Chuẩn bị thử mở rộng có kiểm soát | Chưa chứng minh phục vụ gấp đôi vẫn giữ chất lượng và kinh tế | Tăng từng bước trong phạm vi đã có bằng chứng, đo hỗ trợ, chi phí và cohort mới |

Tên giai đoạn phụ thuộc bằng chứng đang có và câu hỏi tiếp theo, không phụ thuộc thời gian tồn tại. C mới có cơ sở thử mở rộng, không có bảo đảm mọi cách tăng quy mô sẽ thành công.

**Bài 2.** X: kích hoạt = 30/40 = 75%; duy trì tuần 4 = 18/30 = 60%; trả phí = 9/30 = 30%. Y: tuần 4 là “chờ quan sát”, không phải 0%; không gộp với X để tính tuần 4 trưởng thành. Z: kích hoạt = 0/10 = 0%; duy trì và trả phí trên số kích hoạt là “không áp dụng, mẫu số 0”. Gán Y là rời bỏ sẽ làm tỷ lệ thấp giả tạo vì cơ hội quan sát chưa xảy ra. Các kết quả của X không chứng minh riêng một thay đổi thiết kế đã gây ra chúng.

**Bài 3.** CAC = 9.000.000/15 = 600.000 đồng/khách; lãi đóng góp = 150.000 − 50.000 = 100.000 đồng/khách/tháng; hoàn vốn đơn giản = 600.000/100.000 = 6 tháng nếu khách còn trả phí và đóng góp ổn định. Một khách rời sau hai tháng mới tạo 200.000 đồng đóng góp, nên còn 400.000 đồng chi phí thu hút chưa được bù. Tám khách rời không đạt thời gian giả định; bảy khách còn lại chưa có đủ quan sát để biết sẽ đạt hay không. Cần đo (1) đường duy trì/gia hạn và đóng góp tích lũy của cohort theo tuổi; (2) CAC cùng chi phí hỗ trợ biến đổi theo kênh khi tăng lượng khách. Các số trên chưa bao gồm toàn bộ chi phí cố định nên không phải kết luận lãi/lỗ doanh nghiệp.

**Bài 4.** Bản quyết định mẫu:

Chưa duyệt mở rộng: tỷ lệ quan sát 21/30 = 70% ở mỗi cohort chưa chứng minh giá trị tự phục vụ, vì 12/30 người được nhập hộ và chưa biết ai trong nhóm này duy trì. Giả thuyết cần thử: giáo viên tự hoàn tất sổ điểm đầu tiên bằng hướng dẫn chuẩn mà không cần đội ngũ nhập liệu hộ. Trong hai tuần, mời 10 giáo viên mới đủ điều kiện, ghi riêng mọi trợ giúp. Chỉ số chính: số giáo viên tự hoàn tất trong bảy ngày trên toàn bộ 10 người được mời; bảo đảm lời mời đủ sớm để hết hai tuần mọi người đều đủ cửa sổ. Nhóm đặt trước mục tiêu thử nghiệm 7/10, chỉ dùng để quyết định sửa hướng dẫn hay tiếp tục theo dõi, không làm ngưỡng PMF. Hai chỉ số bảo vệ: số sự cố truy cập chéo bằng 0; thời gian hỗ trợ không quá 30 phút/người trong cửa sổ, mức thử phải được xác nhận phù hợp nguồn lực trước khi chạy. Dừng tuyển mới khi phát hiện truy cập chéo. PM xem lại sau hai tuần; chỉ đánh giá tuần 4 khi từng cohort đủ tuổi, tiếp tục thử trả phí minh bạch sau đó.

Tiêu chí: **Given** giáo viên thuộc cohort tự phục vụ yêu cầu nhập hộ, **When** hỗ trợ tiếp nhận, **Then** ghi lại nhu cầu và mức trợ giúp, không nhập hộ rồi tính là tự kích hoạt; nếu cần can thiệp để bảo vệ dữ liệu, ưu tiên an toàn và gắn nhãn hỗ trợ đặc biệt. Cách ghi này tránh che phụ thuộc vào người sáng lập. Ngưỡng thử nêu trên là lựa chọn minh họa của nhóm, không phải chuẩn ngành.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. Ra mắt cho phép quan sát hành vi thật nhưng không chứng minh nhu cầu hoặc giá trị lặp lại. Cần theo dõi đúng phân khúc, kết quả, duy trì và cơ chế trả giá trị theo chu kỳ phù hợp.
2. Kích hoạt là lần đầu đạt mốc giá trị đã định nghĩa; duy trì là tiếp tục hành vi có giá trị qua thời gian. Mở ứng dụng có thể chỉ là thao tác vô tình hoặc tìm kiếm thất bại, chưa chứng minh công việc được hoàn thành.
3. Chưa thể kết luận. Cơ cấu khách thay đổi có thể nâng tỷ lệ tổng dù từng nhóm không cải thiện; cần so cohort cùng tuổi và tách phân khúc, kênh, mức hỗ trợ, đồng thời kiểm tra chất lượng đo.
4. Cắt phạm vi là bỏ phần chưa cần để kiểm chứng giá trị, như báo cáo mở rộng. Bỏ chất lượng thiết yếu là làm sai hoặc không an toàn ngay trong luồng đã hứa, như mất dữ liệu tiền; điều đó gây hại và làm phép thử mất ý nghĩa.
5. Thanh toán đầu chưa chứng minh gia hạn; gia hạn có thể chịu tác động hợp đồng chưa thể hủy; giới thiệu có thể do phần thưởng. Cần đối chiếu kết quả thực của khách, điều kiện trả tiền và việc người được giới thiệu có nhận giá trị hay không.
6. Cần kiểm chứng lại công việc, người dùng, người mua và quy trình phê duyệt, mức giá, yêu cầu bảo mật, tích hợp, hỗ trợ và chi phí phục vụ. PMF của thị trường cũ không thay thế bằng chứng cho cơ chế mua và cung cấp mới.

</details>

## Vận dụng mở rộng vào một sản phẩm

Chọn một sản phẩm quen thuộc và viết bản nhận định tối đa một trang:

1. Sản phẩm đang phục vụ phân khúc nào, giải quyết công việc gì và ai trả tiền?
2. Bằng chứng nào cho thấy nó đang ở giai đoạn trước ra mắt, tìm độ phù hợp hay mở rộng? Tách điều quan sát được khỏi suy đoán.
3. Bất định lớn nhất hiện nay là nhu cầu, giá trị, khả năng sử dụng, khả thi, kinh doanh hay khả năng tái tạo?
4. Chọn một phép thử có thể làm thay đổi quyết định, không chỉ tạo thêm hoạt động.
5. Định nghĩa một chỉ số chính, mẫu số, cửa sổ thời gian và một chỉ số bảo vệ.
6. Nêu điều kiện để tiếp tục, điều chỉnh hoặc dừng sau phép thử.

**Gợi ý tự đối chiếu:** Một câu trả lời tốt không chỉ gọi tên giai đoạn mà giải thích vì sao. Nếu chưa có dữ liệu duy trì, không lấy lượt tải để lấp chỗ trống. Nếu sản phẩm chỉ có nhu cầu theo mùa, không áp tỷ lệ quay lại hằng ngày. Nếu chưa biết chi phí thu hút, hãy ghi đó là giả định cần kiểm chứng trước khi tăng chi tiêu.

Đây là khung phản tư tùy chọn để áp dụng sau bốn bài thực hành có dữ kiện cố định. Kết luận có thể là “chưa đủ thông tin”; hãy chỉ ra bằng chứng cần bổ sung thay vì tự điền số liệu cho sản phẩm đã chọn.

## Checklist nghiệm thu

- [ ] Nhận định giai đoạn có kèm bằng chứng và bất định ưu tiên, không chỉ ngày ra mắt hay tuổi sản phẩm.
- [ ] Nêu rõ phân khúc, công việc cốt lõi, người dùng và người trả tiền; không suy rộng vượt phạm vi đã thử.
- [ ] Mỗi phép thử có giả thuyết, hành vi cần quan sát, phạm vi, thời hạn và quyết định dự kiến.
- [ ] Định nghĩa kích hoạt bằng giá trị đầu tiên cụ thể; phân biệt đăng ký và mở ứng dụng với hoàn thành công việc.
- [ ] Mỗi tỷ lệ có tử số, mẫu số và cửa sổ; cohort tuần 4 đã đủ tuổi và không bỏ người rời sớm khỏi mẫu số ban đầu.
- [ ] Mẫu số bằng 0, dữ liệu thiếu và cohort chưa đủ tuổi có nhãn riêng; không bị gán thành 0% hoặc bằng chứng thất bại tùy tiện.
- [ ] Tách thanh toán đầu, gia hạn và tác động ưu đãi; không coi một tín hiệu riêng là bằng chứng đủ về PMF.
- [ ] Hồ sơ mở rộng kiểm tra CAC, đóng góp, giới hạn hoàn vốn và công sức phục vụ; ghi rõ giả định chưa kiểm chứng.
- [ ] Có giới hạn chất lượng, điều kiện giảm tốc/dừng, người có quyền quyết định và cách bảo vệ dữ liệu khách hàng.
- [ ] Nhật ký ghi cả bằng chứng trái chiều, phạm vi đầu tư tiếp theo, người phụ trách và cửa sổ xem lại phù hợp nhịp sử dụng.

## Tổng kết

Điểm cốt lõi của bài học: **trước ra mắt, kiểm chứng đúng vấn đề và cách tạo giá trị; khi tìm độ phù hợp, kiểm chứng giá trị có lặp lại với một thị trường cụ thể; khi mở rộng, kiểm chứng cơ chế đó có thể được tái tạo bền vững ở quy mô lớn hơn.** Giai đoạn giúp chọn việc nên làm tiếp theo, chứ không thay thế việc quan sát và ra quyết định từ bằng chứng.

## Tài liệu tham khảo

Các liên kết dẫn tới trang chính thức của tác giả hoặc tổ chức; tra cứu theo chủ đề nêu dưới đây. Những con số và cửa quyết định minh họa trong bài là thiết kế học tập, không phải ngưỡng do các nguồn này quy định.

1. [The Lean Startup — Eric Ries](https://theleanstartup.com/) — Tra cứu nguyên tắc học hỏi có kiểm chứng, MVP và vòng xây dựng–đo lường–học hỏi để thiết kế phép thử trước khi đầu tư lớn.
2. [Steve Blank — Customer Development](https://steveblank.com/) — Tra cứu phát triển khách hàng, kiểm chứng giả thuyết mô hình kinh doanh và sự khác nhau giữa tìm kiếm mô hình với thực thi, mở rộng mô hình.
3. [Y Combinator — Startup Library](https://www.ycombinator.com/library) — Tra cứu các bài về product–market fit, nói chuyện với người dùng và tăng trưởng; dùng để đối chiếu bằng chứng giá trị với tín hiệu tăng trưởng bề mặt.
