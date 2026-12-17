# Kiểm tra tính nhất quán, công bằng và khả năng khai thác luật

> Kiểm tra luật chơi cần nối ba câu hỏi: hệ thống có thực thi đúng đặc tả, những khác biệt giữa người chơi có đúng chủ đích, và một chuỗi hành động hợp lệ có phá vỡ giới hạn mà thiết kế dựa vào hay không. Nguyên tắc cốt lõi là viết điều cần bảo vệ thành điều kiện quan sát được, rồi lưu lại trạng thái và chuỗi hành động làm điều kiện ấy thất bại.

## Mục tiêu học tập

- Phân biệt lỗi nhất quán, bất lợi có chủ đích, mất cân bằng và hành vi tận dụng luật hợp lệ.
- Chuyển mô tả tự nhiên thành bất biến, hợp đồng hành động và tiêu chí kết thúc có thể kiểm chứng.
- Thiết kế phép thử đổi vai để kiểm tra một cam kết đối xứng cụ thể.
- Tìm chuỗi ngắn làm sai số dư, số lượt, quyền hành động hoặc điều kiện nhận điểm trong mô hình game nhỏ.
- Đọc một báo cáo kiểm thử theo đúng phạm vi bằng chứng, không dùng tỷ lệ thắng hay số ca PASS làm kết luận tuyệt đối.

## 1. Ba câu hỏi khác nhau về cùng một bộ luật

Một nguyên mẫu có thể chạy ổn mà vẫn xử lý sai luật. Ngược lại, chương trình có thể thực thi đúng một bộ luật vốn tạo ra trải nghiệm không mong muốn. Cần tách ít nhất ba lớp đánh giá.

| Lớp đánh giá | Câu hỏi cần trả lời | Dấu hiệu có thể kiểm tra |
| --- | --- | --- |
| Tính nhất quán | Cùng dữ kiện liên quan và cùng chính sách có dẫn tới cùng cách xử lý không? | Không trừ tài nguyên khi lệnh bị từ chối; một lượt chỉ cấp điểm một lần; kết thúc chỉ được chốt theo thứ tự đã công bố |
| Công bằng theo thiết kế | Cơ hội, thông tin và cách phân xử có phù hợp với cam kết của chế độ chơi không? | Hai vai được hứa là đối xứng thực sự có cùng luật; khác biệt vai được mô tả và có cách đối trọng; thông tin thiết yếu được truyền đạt phù hợp |
| Khả năng khai thác luật | Có chuỗi hợp lệ nào khiến người chơi nhận lợi ích trái với giới hạn dự kiến không? | Thu hồi rồi nhận lại cùng phần thưởng; vòng giao dịch tạo tài nguyên ngoài ý định; né chi phí thời gian bằng một nhánh không tăng lượt |

Trong bài này, “khai thác luật” chỉ nói về việc thử các quy tắc của **nguyên mẫu trò chơi tự xây dựng**, không phải khai thác hệ thống thật, vượt quyền hay can thiệp phần mềm của người khác.

### 1.1. Nhất quán không đồng nghĩa với mọi phiên đều giống nhau

Nếu game có ngẫu nhiên, cùng hành động nhưng khác kết quả rút thẻ có thể dẫn tới trạng thái khác. Muốn tái lập lỗi, cần ghi cả dữ kiện ngẫu nhiên liên quan: chuỗi kết quả đã lấy mẫu, trạng thái bộ sinh khi phù hợp, hoặc bản ghi sự kiện đủ để chạy lại.

Đặc tả đúng hơn là: cùng trạng thái có thẩm quyền, cùng lệnh và cùng dữ kiện ngẫu nhiên dùng ở bước đó phải được xử lý theo cùng quy tắc. Cùng một seed cũng chưa đủ nếu bản dựng mới đổi thứ tự hay số lần gọi bộ sinh. Một phép thử tái lập phải ghi phiên bản luật và cách tiêu thụ ngẫu nhiên.

### 1.2. Công bằng không có một con số dùng chung cho mọi game

Một game giải đố chơi đơn có thể cần thử thách dễ dự đoán và phản hồi rõ. Một chế độ đối kháng có thể cam kết cơ hội ban đầu tương đương. Một game bất đối xứng có thể cho hai vai năng lực khác nhau, nhưng mỗi bên vẫn có mục tiêu khả thi và cách tác động tới kết quả.

Không thể lấy “mỗi người thắng 50%” làm định nghĩa duy nhất:

- Người chơi khác trình độ không nhất thiết phải có tỷ lệ thắng ngang nhau.
- Một mẫu nhỏ có thể chênh lệch do ngẫu nhiên.
- Nhóm người tham gia có thể tự chọn vai, thời điểm và đối thủ khác nhau.
- Người đi trước có thể mạnh hơn trong một bản đồ dù tỷ lệ tổng hợp bị các bản đồ khác che lấp.
- Một cơ chế giúp tiếp cận trò chơi có thể thay đổi điều khiển hoặc nhịp thao tác mà không tự động làm sai cam kết của chế độ chơi.

Vì vậy, hãy nêu **công bằng đối với ai, ở cơ hội nào, trong điều kiện nào** trước khi chọn phép đo.

### 1.3. Chiến thuật giỏi không mặc nhiên là lỗi

Một người nhận ra tổ hợp hành động hiệu quả hơn dự kiến có thể đang học tốt hệ thống. Trước khi gọi đó là “lợi dụng”, nhóm thiết kế cần trả lời:

1. Hành vi có vi phạm một quy tắc đã cam kết không?
2. Nếu không, nó có làm mất lựa chọn hoặc phá vòng trải nghiệm mục tiêu không?
3. Hệ quả đến từ lỗi thực thi hay từ chính đặc tả?
4. Sửa hành vi ấy có làm mất một chiến thuật hợp lệ, dễ giải thích không?

Ví dụ: phục hồi năng lượng rồi thu hoạch có thể là đánh đổi có chủ đích. Nó chỉ là lỗi khi người chơi được phục hồi không mất lượt, trong khi thiết kế dựa trên việc mọi lựa chọn đều tiêu tốn một lượt. Bản thân việc nhận thêm điểm sau một chuỗi hành động chưa đủ chứng minh có lỗi.

## 2. Viết điều cần bảo vệ trước khi chạy thử

### 2.1. Tách dữ kiện nguồn khỏi thông tin trình bày

Trạng thái nguồn có thể gồm người đang được hành động, lượt đã hoàn thành, năng lượng và điểm. Giao diện có thể tính “còn hai lượt” từ các dữ kiện này. Nếu vừa lưu lượt đã dùng, vừa lưu lượt còn lại, vừa để animation tự giảm một bản sao, hệ thống có nhiều nơi có thể bất đồng.

Một bảng ngắn nên mô tả nguồn chuẩn:

| Dữ kiện | Ai được thay đổi? | Cách quan sát khi kiểm tra |
| --- | --- | --- |
| Lượt đã hoàn thành | Hàm luật chấp nhận hành động | So sánh trước/sau mỗi lệnh |
| Điểm | Quy tắc cấp điểm trong cùng chuyển trạng thái | Đối chiếu sự kiện được chấp nhận, không đếm hiệu ứng |
| Năng lượng | Chi phí hoặc phục hồi của hành động hợp lệ | Kiểm tra miền giá trị và phương trình cập nhật |
| Người được hành động | Chính sách chuyển lượt | Đối chiếu actor với trạng thái |
| Kết quả phiên | Quy tắc kết thúc | Kiểm tra thời điểm chốt và việc không đổi sau chốt |
| Màu nút, âm thanh | Lớp trình bày | Phải phản ánh kết quả, không tự tạo kết quả |

Không cần cấm mọi dữ liệu dẫn xuất. Điều cần tránh là dữ liệu dẫn xuất trở thành một nguồn có quyền quyết định khác mà không có chính sách đồng bộ rõ ràng.

### 2.2. Bất biến phải nói được trạng thái nào là sai

Bất biến là điều phải đúng ở tất cả trạng thái được mô hình cho là hợp lệ. Ví dụ:

- Năng lượng là số nguyên trong khoảng từ 0 đến 3.
- Điểm không âm và trong nguyên mẫu này luôn là bội số của 2.
- Phiên đang chơi phải có đúng một người được hành động.
- Số lượt không vượt ngân sách của phiên.
- Phiên đã chốt không nhận thêm điểm từ hành động chơi.
- Nếu luật nói lượt bị từ chối không gây tác dụng, toàn bộ trạng thái nguồn phải được giữ nguyên.

Câu “game phải công bằng” chưa phải bất biến có thể tự động kiểm tra. Câu “đổi nhãn P0/P1 đồng thời đổi người bắt đầu thì luật chuyển đổi tương ứng không đổi” là một thuộc tính cụ thể, nhưng chỉ phù hợp nếu thiết kế thực sự cam kết đối xứng theo cách đó.

Một miền giá trị đúng cũng chưa đủ. Điểm có thể vẫn là số chẵn không âm nhưng đã được cộng hai lần. Cần kết hợp:

1. **Bất biến trạng thái:** dữ kiện có ở trong miền hợp lệ không?
2. **Hợp đồng chuyển đổi:** lệnh cụ thể được phép thay đổi trường nào và bao nhiêu?
3. **Đặc tả đầu-cuối:** một chuỗi đầy đủ phải kết thúc ra sao?

### 2.3. Hợp đồng hành động cần đủ cả chấp nhận và từ chối

Ví dụ cho hành động thu hoạch:

- Tiền điều kiện: phiên đang chơi; đúng người; đúng số lượt dự kiến; hành động được hỗ trợ; năng lượng ít nhất 1.
- Hậu điều kiện khi chấp nhận: năng lượng của actor giảm 1, điểm tăng 2, số lượt tăng 1; người kia không mất tài nguyên.
- Hậu điều kiện khi từ chối: không đổi điểm, năng lượng, lượt và kết quả.
- Sự kiện trả về: cho biết đã chấp nhận hay lý do từ chối để giao diện phản hồi đúng.

Một yêu cầu sai lượt không nên được “sửa giúp” thành lượt hiện tại. Nó có thể là yêu cầu cũ được gửi lại. Tự đổi lượt của lệnh sẽ biến một ý định đã hết hiệu lực thành hành động mới.

### 2.4. Bảo vệ sự kết thúc, không chỉ bảo vệ số dư

Kiểm tra cả hai loại điều kiện:

- **Điều không được xảy ra:** năng lượng âm; nhận thưởng hai lần; hành động sau kết thúc làm đổi điểm.
- **Điều cuối cùng phải xảy ra trong phạm vi đã chọn:** sau đủ số hành động hợp lệ, phiên chốt; một vòng xác nhận không chờ mãi do thiếu nhánh chuyển trạng thái.

Nếu “bỏ lượt” cũng hợp lệ nhưng không tăng bộ đếm, người chơi có thể giữ phiên vô hạn. Điều đó có thể đúng với một màn sandbox nhưng sai với chế độ đối kháng giới hạn thời gian. Tiêu chí cần được chọn theo loại game, không theo thói quen viết hàm.

## 3. Kiểm tra công bằng bằng những phép đối chiếu có điều kiện

### 3.1. Đổi vai để kiểm tra một cam kết đối xứng

Với hai người có cùng luật, ta có thể đổi:

- Nhãn P0 và P1.
- Năng lượng và điểm tương ứng.
- Người bắt đầu và actor của lệnh.
- Người thắng trong kết quả.

Sau đó áp dụng cùng quyết định đã được đổi nhãn. Trạng thái mới phải tương ứng. Nếu kết quả khác, có thể có một nhánh xử lý ưu tiên nhãn P0, một điều kiện sai ở người đi trước, hoặc một trường chưa được đổi đúng trong phép thử.

Phép thử này **không yêu cầu** hai người thực hiện chiến thuật khác nhau phải đạt điểm bằng nhau. Nó cũng không chứng minh người đi trước không có lợi thế trong mọi game. Với tài nguyên dùng chung, tầm nhìn khác nhau hay bản đồ có vị trí đặc biệt, cần một mô hình đối chiếu phù hợp hơn.

### 3.2. Đổi chỗ ngồi không thể tự chứng minh chất lượng thông tin

Hai bên có thể được cấp cùng một bản đồ nhưng một bên không đọc được tín hiệu chỉ mã hóa bằng màu. Đó là vấn đề cần được kiểm tra ở giao diện và với điều kiện sử dụng phù hợp, không chỉ trong số dư của lõi luật.

Một số câu hỏi hữu ích:

- Phản hồi từ chối có chỉ rõ điều kiện còn thiếu hay chỉ phát âm báo chung?
- Người chơi có thể xem chi phí trước khi xác nhận không?
- Hai vai có cùng độ rõ của thông tin mà chế độ hứa cung cấp không?
- Tính năng hỗ trợ có làm rõ thao tác, hay vô tình lộ một thông tin vốn được thiết kế là ẩn?
- Với chế độ thi đấu, chính sách hỗ trợ và tùy chỉnh nào được áp dụng và được công bố?

Không suy từ nhu cầu hỗ trợ sang kết luận “không công bằng”. Hãy kiểm tra đúng cam kết của chế độ. [Game Accessibility Guidelines](https://gameaccessibilityguidelines.com/offer-a-wide-choice-of-difficulty-levels/) đề xuất các lựa chọn độ khó phù hợp với nhiều khả năng người chơi. Hướng dẫn ấy không thay thế quy định riêng của giải đấu hay phân tích cân bằng.

### 3.3. Quan sát kết quả theo từng nhóm điều kiện

Nếu thử nghiệm có ngẫu nhiên hoặc người chơi thật, nên ghi bản dựng, chế độ, bản đồ, vai, thứ tự đi và nhóm kinh nghiệm ở mức cần thiết. So sánh tổng tỷ lệ thắng mà bỏ các điều kiện ấy có thể che giấu vấn đề.

Ví dụ giả định: P0 thắng 8/10 phiên trên bản đồ X và 2/10 trên Y. Tổng 10/20 không cho thấy một lợi thế theo nhãn, nhưng cũng không bác bỏ vấn đề trên X. Cần kiểm tra cơ chế chọn bản đồ, vị trí bắt đầu, các quyết định và kích thước mẫu trước khi kết luận.

Không nên thay đổi nhiều tham số cùng lúc chỉ để đưa tỷ lệ tổng hợp về gần 50%. Sau mỗi thay đổi, nhóm cần biết mình đang kiểm chứng giả thuyết nào và giữ lại những điều kiện đối chiếu nào.

## 4. Tìm chuỗi khai thác bằng ngân sách và chu trình

### 4.1. Theo dấu lợi ích cùng với mọi chi phí

Một chuỗi “phục hồi → thu hoạch” tạo điểm nhưng tiêu tốn thời gian. Để biết có phá luật hay không, phải tính đủ ngân sách.

Giả sử:

- Phục hồi: +1 năng lượng, tiêu tốn 1 lượt.
- Thu hoạch: −1 năng lượng, +2 điểm, tiêu tốn 1 lượt.

Chuỗi hai hành động có thay đổi năng lượng ròng bằng 0, nhưng mất 2 lượt để được 2 điểm. Nếu số lượt hữu hạn, đây là một đánh đổi, không phải tài nguyên miễn phí.

Ngược lại, nếu phục hồi không bị tính lượt do lỗi nhánh trả về, người chơi có thể đạt nhiều lần thu hoạch hơn với cùng ngân sách. Cách phát hiện là đối chiếu **điểm trên số lượt và điều kiện hợp lệ**, không chỉ kiểm tra năng lượng không âm.

### 4.2. Những nhóm chuỗi nên thử trong nguyên mẫu tự xây dựng

| Nhóm thử | Chuỗi mô tả | Điều cần bảo vệ |
| --- | --- | --- |
| Lệnh cũ | Chấp nhận một lệnh, gửi lại nguyên lệnh có số lượt cũ | Không biến yêu cầu cũ thành hành động mới |
| Biên tài nguyên | Thu hoạch khi năng lượng bằng 1, rồi bằng 0 | Chấp nhận đúng ở 1; từ chối ở 0 mà không trừ lượt |
| Trần tài nguyên | Phục hồi khi đã ở mức tối đa | Áp dụng đúng chính sách: vẫn tiêu lượt hoặc từ chối, theo đặc tả |
| Kết thúc | Gửi hành động khi phiên đã chốt | Không đổi điểm và kết quả |
| Đổi vai | Chạy trạng thái và lệnh đã đổi nhãn | Không có ưu tiên nhãn ngoài thiết kế |
| Chu trình | Đan xen hành động tạo và tiêu tài nguyên | Không vượt ngân sách hoặc tạo lợi ích trái đặc tả |
| Rẽ nhánh | Lệnh đúng kiểu nhưng sai thời điểm | Nhánh từ chối không để lại cập nhật một phần |

Đây là các phép thử luật trong một mô hình nhỏ. Chúng không thay thế kiểm thử mạng, lưu trữ, đồng bộ hay cơ chế chống gian lận của một sản phẩm trực tuyến.

### 4.3. Lưu phản ví dụ ngắn nhất có thể giải thích

Một báo cáo “spam nút thấy điểm sai” khó sửa hơn bản ghi lỗi giả định sau:

1. Bản luật v1, P0 bắt đầu, năng lượng `[2,2]`, điểm `[0,0]`, lượt 0.
2. P0 thu hoạch với `expectedTurn=0`: chấp nhận, điểm P0 thành 2.
3. Gửi lại cùng lệnh: dự kiến từ chối vì lượt không còn là 0.
4. Quan sát trên bản dựng lỗi: điểm lại tăng.
5. Phạm vi ảnh hưởng: lệnh cũ có thể được thực thi như hành động mới.

Trong nguyên mẫu bên dưới, actor cũng được kiểm tra, nên lệnh lặp ngay sau bước 2 bị chặn vì chưa đến lượt. Vẫn cần kiểm tra số lượt cũ khi actor trở lại lượt kế tiếp, để bảo vệ đúng nguyên nhân chứ không chỉ tình cờ được một điều kiện khác che chắn.

Không cần đưa toàn bộ lịch sử phiên dài vào ca hồi quy. Hãy rút gọn đến chuỗi vẫn gây lỗi, nhưng giữ các dữ kiện làm khác biệt: vai, lượt, trạng thái đầu, thứ tự và phiên bản luật.

## 5. Quy trình kiểm tra một thay đổi luật

```mermaid
flowchart TD
    A["Chọn cam kết của chế độ chơi"] --> B["Viết bất biến và hợp đồng"]
    B --> C["Tạo ca ví dụ có kết quả dự kiến"]
    C --> D["Duyệt chuỗi trong mô hình nhỏ"]
    D --> E["Đối chiếu đổi vai và ngân sách"]
    E --> F{"Có phản ví dụ?"}
    F -->|"Có"| G["Rút gọn và phân loại nguyên nhân"]
    G --> H["Sửa luật hoặc sửa thực thi"]
    H --> C
    F -->|"Chưa thấy"| I["Chơi thử trên điều kiện đại diện"]
    I --> J["Ghi phạm vi bằng chứng và giới hạn"]
```

Các lớp kiểm tra bổ trợ nhau:

- **Ca ví dụ:** người đọc biết chính xác đầu vào và đầu ra mong đợi.
- **Kiểm tra thuộc tính:** áp dụng một điều kiện chung lên nhiều đầu vào, chẳng hạn không sửa trạng thái khi từ chối.
- **Duyệt trạng thái hữu hạn:** đi qua mọi trạng thái đạt tới của mô hình đã giới hạn, thay vì chỉ một chuỗi do người viết nghĩ ra.
- **Đối chiếu mô hình:** so kết quả triển khai với mô hình độc lập ở mức đơn giản hơn khi có thể.
- **Chơi thử:** kiểm tra cách người chơi hiểu luật và điều chỉnh chiến thuật; không thể suy toàn bộ từ số dư.

Một bài kiểm tra chỉ gọi lại đúng hàm đã dùng để tính kết quả rồi coi đó là “đáp án” có thể lặp lại cùng lỗi. Tài liệu [fast-check về kiểm thử dựa trên mô hình](https://fast-check.dev/docs/guides/model-based-testing/) cũng lưu ý không sao chép nguyên hệ thống vào mô hình đối chiếu. Với các ca quan trọng, hãy tính tay, dùng bảng chuyển hoặc một biểu diễn độc lập đủ nhỏ để kiểm tra.

## 6. Ví dụ hoàn chỉnh: kiểm tra luật của “Vườn Hai Ca”

### 6.1. Đặc tả nguyên mẫu

Đây là trò chơi theo lượt giả định, không có giao diện, mạng, lưu trữ hay ngẫu nhiên. Hai người nhận hai khu vườn độc lập. Mục tiêu là đạt nhiều điểm hơn sau đúng bốn lượt hợp lệ của mỗi người.

- Mỗi người bắt đầu với 2 năng lượng, 0 điểm.
- Năng lượng tối đa là 3.
- Hai người luân phiên; tham số `starter` quyết định người bắt đầu.
- Thu hoạch: cần ít nhất 1 năng lượng; mất 1 năng lượng, được 2 điểm.
- Phục hồi: tăng 1 năng lượng, không vượt 3. Kể cả đang ở trần, chọn phục hồi vẫn tiêu tốn lượt.
- Bỏ lượt: không thay năng lượng và điểm, nhưng tiêu tốn lượt.
- Mọi hành động hợp lệ làm tổng số lượt tăng đúng 1.
- Lệnh phải ghi actor và số lượt tổng mà người gửi dự kiến đang xử lý.
- Lệnh sai actor, sai lượt, sai loại hoặc không đủ năng lượng bị từ chối mà không đổi trạng thái.
- Khi tổng số lượt bằng 8, so điểm để chốt P0 thắng, P1 thắng hoặc hòa. Không cấp thêm lượt hay điểm sau đó.

Bỏ lượt được giữ như một lựa chọn chẩn đoán và để mô tả đầy đủ tập lệnh. Trong luật tối giản này, nó không tạo nhiều chiều sâu chiến thuật; chương trình không được giới thiệu như một game đã cân bằng hoặc đủ hấp dẫn để phát hành.

Vì hai khu vườn độc lập, mỗi người có đúng bốn cơ hội hành động và không tranh tài nguyên chung, ta kỳ vọng việc đổi nhãn người chơi cùng người bắt đầu sẽ bảo toàn kết quả tương ứng. Đó là cam kết của **mô hình này**, không phải định lý cho mọi game theo lượt.

### 6.2. Mã chạy độc lập

Lưu đoạn dưới vào `vuon-hai-ca.cjs` rồi chạy `node vuon-hai-ca.cjs` với Node.js có `node:assert/strict`. Mã không cần cài thư viện ngoài; có thể tra các phép xác nhận trong [tài liệu Assert chính thức](https://nodejs.org/api/assert.html). Phần duyệt trạng thái nhỏ nằm trong cùng tệp để người học thấy cả luật lẫn bằng chứng kiểm tra.

```javascript
"use strict";

const assert = require("node:assert/strict");

const MAX_ENERGY = 3;
const TOTAL_TURNS = 8;
const KINDS = ["harvest", "rest", "pass"];

function createGame(starter = 0) {
  if (starter !== 0 && starter !== 1) {
    throw new TypeError("starter must be 0 or 1");
  }
  return {
    starter,
    turn: 0,
    active: starter,
    energy: [2, 2],
    score: [0, 0],
    phase: "playing",
    result: null
  };
}

function invariant(state) {
  assert.ok(state.starter === 0 || state.starter === 1);
  assert.ok(Number.isInteger(state.turn));
  assert.ok(state.turn >= 0 && state.turn <= TOTAL_TURNS);
  assert.equal(state.energy.length, 2);
  assert.equal(state.score.length, 2);

  for (const energy of state.energy) {
    assert.ok(Number.isInteger(energy));
    assert.ok(energy >= 0 && energy <= MAX_ENERGY);
  }
  for (const score of state.score) {
    assert.ok(Number.isInteger(score));
    assert.ok(score >= 0 && score <= 8);
    assert.equal(score % 2, 0);
  }

  if (state.turn < TOTAL_TURNS) {
    assert.equal(state.phase, "playing");
    assert.equal(state.active, (state.starter + state.turn) % 2);
    assert.equal(state.result, null);
  } else {
    assert.equal(state.phase, "done");
    assert.equal(state.active, null);
    const expected = state.score[0] === state.score[1]
      ? "draw"
      : state.score[0] > state.score[1] ? "P0" : "P1";
    assert.equal(state.result, expected);
  }
}

function reject(state, reason) {
  return { accepted: false, reason, state };
}

function step(state, command) {
  invariant(state);

  if (state.phase === "done") return reject(state, "finished");
  if (command === null || typeof command !== "object") {
    return reject(state, "bad-command");
  }
  if (command.actor !== state.active) {
    return reject(state, "wrong-actor");
  }
  if (!Number.isInteger(command.expectedTurn) ||
      command.expectedTurn !== state.turn) {
    return reject(state, "stale-turn");
  }
  if (!KINDS.includes(command.kind)) {
    return reject(state, "unknown-action");
  }

  const actor = command.actor;
  if (command.kind === "harvest" && state.energy[actor] < 1) {
    return reject(state, "no-energy");
  }

  const next = {
    ...state,
    energy: [...state.energy],
    score: [...state.score]
  };

  if (command.kind === "harvest") {
    next.energy[actor] -= 1;
    next.score[actor] += 2;
  } else if (command.kind === "rest") {
    next.energy[actor] = Math.min(
      MAX_ENERGY,
      next.energy[actor] + 1
    );
  }

  next.turn += 1;
  if (next.turn === TOTAL_TURNS) {
    next.phase = "done";
    next.active = null;
    next.result = next.score[0] === next.score[1]
      ? "draw"
      : next.score[0] > next.score[1] ? "P0" : "P1";
  } else {
    next.active = 1 - actor;
  }

  invariant(next);
  return { accepted: true, reason: null, state: next };
}

function commandFor(state, kind) {
  return {
    actor: state.active,
    expectedTurn: state.turn,
    kind
  };
}

function mirror(state) {
  const result = state.result === "P0" ? "P1"
    : state.result === "P1" ? "P0" : state.result;
  return {
    ...state,
    starter: 1 - state.starter,
    active: state.active === null ? null : 1 - state.active,
    energy: [...state.energy].reverse(),
    score: [...state.score].reverse(),
    result
  };
}

function mirrorCommand(command) {
  return { ...command, actor: 1 - command.actor };
}

function runPlans(plans, starter = 0) {
  let state = createGame(starter);
  const used = [0, 0];
  while (state.phase === "playing") {
    const actor = state.active;
    const kind = plans[actor][used[actor]];
    const outcome = step(state, commandFor(state, kind));
    assert.equal(outcome.accepted, true);
    used[actor] += 1;
    state = outcome.state;
  }
  assert.deepStrictEqual(used, [4, 4]);
  return state;
}

function assertRejectedUnchanged(state, command, reason) {
  const before = JSON.stringify(state);
  const outcome = step(state, command);
  assert.equal(outcome.accepted, false);
  assert.equal(outcome.reason, reason);
  assert.equal(outcome.state, state);
  assert.equal(JSON.stringify(state), before);
}

const productive = ["harvest", "harvest", "rest", "harvest"];
const idle = ["pass", "pass", "pass", "pass"];

const tied = runPlans([productive, productive]);
assert.deepStrictEqual(tied.score, [6, 6]);
assert.equal(tied.result, "draw");

const won = runPlans([productive, idle]);
assert.deepStrictEqual(won.score, [6, 0]);
assert.equal(won.result, "P0");
const relabelled = runPlans([idle, productive], 1);
assert.deepStrictEqual(relabelled, mirror(won));

const initial = createGame();
assertRejectedUnchanged(initial, null, "bad-command");
assertRejectedUnchanged(
  initial,
  { actor: 1, expectedTurn: 0, kind: "harvest" },
  "wrong-actor"
);
assertRejectedUnchanged(
  initial,
  { actor: 0, expectedTurn: 0.5, kind: "harvest" },
  "stale-turn"
);
assertRejectedUnchanged(
  initial,
  { actor: 0, expectedTurn: 0, kind: "bonus" },
  "unknown-action"
);

let retryState = step(initial, commandFor(initial, "harvest")).state;
retryState = step(
  retryState,
  commandFor(retryState, "pass")
).state;
assert.equal(retryState.active, 0);
assertRejectedUnchanged(
  retryState,
  { actor: 0, expectedTurn: 0, kind: "harvest" },
  "stale-turn"
);

let emptyState = createGame();
for (const kind of ["harvest", "pass", "harvest", "pass"]) {
  emptyState = step(emptyState, commandFor(emptyState, kind)).state;
}
assert.equal(emptyState.energy[0], 0);
assertRejectedUnchanged(
  emptyState,
  commandFor(emptyState, "harvest"),
  "no-energy"
);

assertRejectedUnchanged(
  won,
  { actor: 0, expectedTurn: 8, kind: "harvest" },
  "finished"
);

function explore(starter) {
  const queue = [createGame(starter)];
  const seen = new Set([JSON.stringify(queue[0])]);
  let checkedCommands = 0;
  let terminalStates = 0;
  let maxScore = 0;

  for (let index = 0; index < queue.length; index += 1) {
    const state = queue[index];
    invariant(state);
    maxScore = Math.max(maxScore, ...state.score);

    if (state.phase === "done") {
      terminalStates += 1;
      assertRejectedUnchanged(
        state,
        { actor: 0, expectedTurn: 8, kind: "rest" },
        "finished"
      );
      continue;
    }

    assertRejectedUnchanged(
      state,
      { actor: 1 - state.active, expectedTurn: state.turn, kind: "pass" },
      "wrong-actor"
    );
    assertRejectedUnchanged(
      state,
      { actor: state.active, expectedTurn: state.turn - 1, kind: "pass" },
      "stale-turn"
    );

    for (const kind of KINDS) {
      const command = commandFor(state, kind);
      const before = JSON.stringify(state);
      const outcome = step(state, command);
      checkedCommands += 1;
      assert.equal(JSON.stringify(state), before);

      const other = step(mirror(state), mirrorCommand(command));
      assert.equal(other.accepted, outcome.accepted);
      assert.equal(other.reason, outcome.reason);
      assert.deepStrictEqual(other.state, mirror(outcome.state));

      if (!outcome.accepted) {
        assert.equal(kind, "harvest");
        assert.equal(state.energy[state.active], 0);
        assert.equal(outcome.reason, "no-energy");
        assert.equal(outcome.state, state);
        continue;
      }

      const next = outcome.state;
      const actor = state.active;
      const peer = 1 - actor;
      assert.equal(next.turn, state.turn + 1);
      assert.equal(next.energy[peer], state.energy[peer]);
      assert.equal(next.score[peer], state.score[peer]);
      const pointChange = kind === "harvest" ? 2 : 0;
      assert.equal(next.score[actor], state.score[actor] + pointChange);

      const energyChange = kind === "harvest"
        ? state.energy[actor] - 1
        : kind === "rest"
          ? Math.min(MAX_ENERGY, state.energy[actor] + 1)
          : state.energy[actor];
      assert.equal(next.energy[actor], energyChange);

      const key = JSON.stringify(next);
      if (!seen.has(key)) {
        seen.add(key);
        queue.push(next);
      }
    }
  }

  assert.ok(terminalStates > 0);
  assert.equal(maxScore, 6);
  return {
    states: seen.size,
    checkedCommands,
    terminalStates,
    maxScore
  };
}

const a = explore(0);
const b = explore(1);
assert.deepStrictEqual(a, b);

console.log("Example score:", tied.score.join("-"));
console.log("Each starter:", a);
console.log("PASS: examples, rejected commands, invariants and role swap");
```

### 6.3. Năm điểm cần đọc trong cách triển khai

**Thứ nhất, từ chối trước khi ghi.** Các điều kiện được kiểm tra trước khi tạo thay đổi điểm và năng lượng. Vì hàm không sửa object đầu vào, có thể đối chiếu trực tiếp trạng thái trước và sau một lệnh bị từ chối. Điều này giúp tách logic khỏi hiệu ứng giao diện.

**Thứ hai, phiên kết thúc sau ngân sách hành động, không sau cảm giác “đã đủ điểm”.** Mỗi hành động được chấp nhận tăng `turn` đúng 1. Cả phục hồi ở trần và bỏ lượt đều có giá thời gian. Nếu thiết kế muốn một trong hai hành động bị từ chối thay vì tiêu lượt, phải sửa đặc tả và các phép thử liên quan cùng nhau.

**Thứ ba, kiểm tra bằng hai hướng khác nhau.** Các ca đầu-cuối có điểm được tính tay. Phần duyệt trạng thái còn kiểm tra miền giá trị, hợp đồng cập nhật và quan hệ đổi vai. Những phép thử ấy kiểm tra các khía cạnh khác nhau, dù vẫn cùng dựa trên đặc tả đã chọn.

**Thứ tư, số lượt dự kiến có ý nghĩa nghiệp vụ rõ.** Khi P0 lại đến lượt ở lượt tổng 2, lệnh cũ mang lượt 0 vẫn bị từ chối. Kiểm tra actor đơn độc không đủ bảo vệ tình huống này. Mẫu không đưa ra một hệ thống xử lý gửi lại cho mạng thực; nó chỉ chứng minh điều kiện nhận lệnh của lõi luật.

**Thứ năm, không gọi mọi chu trình tăng điểm là lỗi.** P0 đi “thu hoạch, thu hoạch, phục hồi, thu hoạch” được 6 điểm sau bốn lượt riêng. Khôi phục 1 năng lượng đã được trả bằng một lượt. Thu hoạch bốn lần cần 4 năng lượng nhưng ban đầu chỉ có 2; một hoặc nhiều lượt phục hồi sẽ chiếm chỗ của thu hoạch. Không thể đạt 8 điểm trong bốn lượt riêng theo luật này.

### 6.4. Trường hợp biên và kết quả dự kiến

| Ca | Dữ kiện | Kết quả |
| --- | --- | --- |
| Năng lượng cuối | Actor có 1 năng lượng, thu hoạch đúng lượt | Chấp nhận; năng lượng về 0, điểm tăng 2 |
| Thiếu năng lượng | Actor có 0 năng lượng, thu hoạch | Từ chối; lượt, điểm và năng lượng giữ nguyên |
| Phục hồi ở trần | Actor có 3 năng lượng, phục hồi | Năng lượng vẫn 3 nhưng lượt tăng 1 |
| Sai actor | P1 gửi lệnh khi đang là lượt P0 | Từ chối; không chuyển lượt |
| Lệnh cũ khi đúng actor | P0 đang ở lượt tổng 2 nhưng lệnh ghi lượt 0 | Từ chối vì số lượt cũ |
| Lượt cuối | Hành động hợp lệ làm tổng lượt từ 7 lên 8 | Áp dụng hành động rồi so điểm, chốt kết quả |
| Sau chốt | Bất kỳ hành động chơi nào | Từ chối, giữ nguyên kết quả |
| Đổi nhãn | Hoán đổi toàn bộ dữ kiện người chơi và starter | Kết quả chuyển tương ứng, kể cả người thắng |

Với mã trên, mỗi lựa chọn người bắt đầu cho 281 trạng thái đạt tới, 600 lần thử ba loại lệnh ở các trạng thái đang chơi và 81 trạng thái kết thúc; điểm cao nhất quan sát được là 6. Các phép thử sai actor, sai lượt và sau kết thúc được gọi thêm, không cộng vào trường `checkedCommands`. Đầu ra của chương trình cho biết phạm vi được duyệt của đúng mô hình. Nó không nói rằng đã kiểm tra mọi dữ liệu JavaScript tùy ý, mọi lỗi của engine hay mọi hành vi người chơi. Miền điểm 0–8 trong `invariant` chỉ là một giới hạn cấu trúc; phép duyệt còn kiểm chứng giới hạn chặt hơn là 6 trong các trạng thái đạt tới.

### 6.5. Vì sao việc duyệt này có thể kết thúc?

Mọi chuyển được chấp nhận đều tăng `turn`, và `turn` không vượt 8. Các trạng thái còn lại có miền hữu hạn: hai năng lượng nguyên từ 0 đến 3, điểm chẵn trong một miền nhỏ, hai người bắt đầu và trạng thái kết thúc. Hàng đợi giữ mỗi trạng thái đạt tới một lần.

Điều đó cho phép duyệt hết **mô hình đã khai báo**. Trong game thực, vị trí liên tục, thời gian, số lượng vật thể và lịch sử mạng có thể làm miền trạng thái rất lớn hoặc vô hạn. Khi ấy cần giới hạn có lý do, sinh ca có trọng tâm và nói rõ những phần chưa bao phủ.

Việc gộp hai lịch sử đi tới cùng trạng thái chỉ an toàn khi trạng thái đã chứa đủ dữ kiện quyết định tương lai. Nếu luật có “thưởng cho lần đầu” nhưng state không lưu dấu lần đầu, hai lịch sử nhìn giống nhau có thể có tương lai khác. Cách sửa là làm rõ mô hình trạng thái, không chỉ tăng số ca thử.

## 7. Đọc kết quả và sửa đúng loại vấn đề

### 7.1. Một ca FAIL cần được phân loại trước khi đổi tham số

| Quan sát | Khả năng cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Lệnh bị từ chối vẫn tăng lượt | Cập nhật diễn ra trước nhánh kiểm tra | Sửa ranh giới chấp nhận, thêm ca hồi quy |
| Đổi nhãn làm điểm khác nhau trong mô hình đối xứng | Có ưu tiên nhãn hoặc phép mirror sai | Đối chiếu cả đặc tả và công cụ thử |
| Mọi số dư đúng nhưng người chơi không hiểu chi phí | Phản hồi hoặc truyền đạt luật thiếu | Thử lại giao diện với thông tin trước/sau rõ hơn |
| Một chiến thuật luôn tốt hơn mọi phương án trong tình huống mục tiêu | Đặc tả đánh đổi chưa tạo lựa chọn | Rà lại mục tiêu thiết kế, không chỉ “nerf” một con số |
| Mẫu thử ít phiên có chênh lệch tỷ lệ thắng | Dữ liệu chưa đủ hoặc nhóm điều kiện khác nhau | Phân nhóm đúng, ghi bất định, thu thêm bằng chứng cần thiết |
| Chỉ lỗi khi animation chạy chậm | Lớp trình bày đang chi phối luật | Tách xác nhận nghiệp vụ khỏi callback hiệu ứng |

Đừng vội sửa bài kiểm tra để nó khớp với kết quả hiện tại. Cũng đừng giữ nguyên một phép thử sai chỉ vì nó có tên “fairness”. Hợp đồng đã thống nhất và mục tiêu trải nghiệm là điểm đối chiếu; khi thay đổi chúng, phải ghi quyết định và phạm vi.

### 7.2. Báo cáo nên đủ để người khác tái lập

Một bản ghi lỗi có thể dùng mẫu:

- **Phiên bản và điều kiện:** bản dựng, bộ luật, chế độ, vai, ngẫu nhiên nếu có.
- **Trạng thái đầu:** chỉ các dữ kiện liên quan, nhưng đủ để tái lập.
- **Chuỗi hành động:** actor, lượt, tham số, thứ tự.
- **Dự kiến:** quy tắc cụ thể bị vi phạm hoặc giả thuyết cần kiểm tra.
- **Quan sát:** trạng thái nguồn và phản hồi thực tế.
- **Ảnh hưởng:** điểm, quyền hành động, tiến độ, trải nghiệm hay khả năng kết thúc.
- **Ca hồi quy:** chuỗi nhỏ nhất có thể giữ lại sau khi sửa.
- **Giới hạn:** phần nào đã thử trong lõi luật, phần nào chưa thử ở giao diện hoặc môi trường thật.

Trong mẫu “Vườn Hai Ca”, một lần chạy PASS là bằng chứng hữu ích về mô hình hữu hạn và mã chạy đó. Nó không chứng minh bộ luật vui, không kiểm định một hệ thống tiền tệ thật, và không thay thế playtest.

## Lỗi thường gặp và cách sửa

| Cách làm chưa đúng | Hệ quả | Cách sửa |
| --- | --- | --- |
| Chỉ kiểm tra điểm không âm | Điểm vẫn có thể được cấp hai lần | Kiểm tra hợp đồng của mỗi lần cấp điểm và ca lệnh cũ |
| Chỉ thử một đường chơi thắng | Bỏ sót nhánh thiếu tài nguyên và sau kết thúc | Lập ma trận chấp nhận/từ chối cùng các ngưỡng 0, 1 và trần |
| Xem 50% tỷ lệ thắng là chứng minh công bằng | Trộn bản đồ, trình độ và vai có thể che vấn đề | Nêu cam kết rồi phân nhóm điều kiện phù hợp |
| Sinh số lượng lớn ca nhưng không lưu ca lỗi | Lỗi khó tái lập và xác minh sau sửa | Lưu trạng thái, lệnh, phiên bản và dữ kiện ngẫu nhiên cần thiết |
| Dùng cùng một công thức lỗi làm cả triển khai lẫn đáp án | Bài kiểm tra xác nhận lại chính sai sót | Bổ sung ca tính tay, bảng chuyển và thuộc tính độc lập |
| Sửa cân bằng trong khi lỗi nằm ở thứ tự cập nhật | Tham số mới che một nhánh thực thi sai | Phân biệt lỗi đặc tả, lỗi mã và lỗi trình bày trước khi sửa |
| Gọi chiến thuật mới là gian lận mà không chỉ ra quy tắc | Mất một cách chơi có giá trị và khó giải thích thay đổi | Đánh giá tác động tới giới hạn và trải nghiệm đã cam kết |

## Bài thực hành

### Bài 1. Theo dấu lệnh cũ

Dùng đúng luật “Vườn Hai Ca”, P0 bắt đầu. Thực hiện lần lượt:

1. P0 thu hoạch, `expectedTurn=0`.
2. P1 phục hồi, `expectedTurn=1`.
3. P0 gửi lại lệnh thu hoạch ở bước 1, vẫn `expectedTurn=0`.
4. P0 thu hoạch bằng một lệnh mới, `expectedTurn=2`.

Nộp bảng sau mỗi bước gồm chấp nhận/từ chối, lượt tổng, actor kế tiếp, năng lượng và điểm. Giải thích vì sao bước 3 không được tự nâng số lượt của lệnh.

### Bài 2. Đối chiếu ngân sách và lựa chọn

Mỗi người có bốn lượt riêng, 2 năng lượng ban đầu, phục hồi +1 tối đa 3, thu hoạch −1 năng lượng và +2 điểm; mọi hành động hợp lệ đều mất một lượt riêng.

- So sánh ba kế hoạch: H–H–R–H, R–H–H–H và H–R–R–H, trong đó H là thu hoạch, R là phục hồi.
- Tính điểm cuối và năng lượng cuối.
- Nêu lý do không thể đạt bốn lần thu hoạch trong bốn lượt.
- Nếu một bản luật mới cho phục hồi không mất lượt, cam kết nào thay đổi? Không tự kết luận đó là lỗi trước khi biết chủ đích của bản luật mới.

### Bài 3. Thiết kế một phép thử đổi vai có giới hạn

Một nguyên mẫu khác có hai người cùng tranh một hạt giống duy nhất trên bàn. Mỗi người có một lượt; người bắt đầu được lấy hạt trước và người có hạt được 1 điểm. Khi hạt đã được lấy, lượt người còn lại kết thúc không nhận điểm. Hai người cùng chọn “lấy hạt”.

- Dự kiến kết quả nếu P0 bắt đầu và nếu P1 bắt đầu.
- Phép đổi nhãn có thể vẫn PASS không?
- Điều đó có chứng minh không có lợi thế đi trước không?
- Viết một cam kết thiết kế rõ ràng hơn và đề xuất một cách thử hoặc thay đổi luật phù hợp với cam kết ấy.

### Bài 4. Lập ca hồi quy cho ngân sách kết thúc

Nguyên mẫu độc lập “Ba lượt gieo hạt” chỉ có một người chơi. Ban đầu lượt đã dùng là 0, năng lượng 1 và điểm 0. Có tối đa **3 hành động được chấp nhận**. Thu hoạch H cần ít nhất 1 năng lượng, trừ 1 năng lượng và cộng 2 điểm; phục hồi R tăng 1 năng lượng tới trần 2; bỏ lượt P không đổi năng lượng và điểm. Mọi hành động được chấp nhận tăng lượt đúng 1, kể cả R ở trần. H khi thiếu năng lượng bị từ chối và giữ nguyên toàn bộ trạng thái. Sau hành động được chấp nhận thứ ba, áp dụng hệ quả trước rồi chốt thắng nếu điểm ít nhất 4, nếu không thì chốt thua; không nhận thêm hành động sau chốt.

Bản dựng đang được kiểm tra bị nghi ngờ tăng lượt ngay khi nhận yêu cầu, trước khi kiểm tra đủ năng lượng. Người thử gửi H → H → R → H từ trạng thái ban đầu.

- Lập bảng dự kiến của **bản luật đúng** sau từng yêu cầu: chấp nhận/từ chối, lượt, năng lượng, điểm và trạng thái phiên.
- Viết một báo cáo phản ví dụ tối thiểu cho nghi ngờ trên, với trạng thái đầu, chuỗi cần thiết, dự kiến và điều kiện xác nhận lỗi; phân biệt số liệu dự kiến với quan sát chưa thu được.
- Đề xuất bốn ca hồi quy cụ thể phủ từ chối, lượt cuối, trần năng lượng và sau kết thúc. Không cần xây dựng giao diện hoặc sửa mã của sản phẩm khác.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.**

| Bước | Xử lý | Lượt tổng | Actor kế tiếp | Năng lượng P0/P1 | Điểm P0/P1 |
| --- | --- | --- | --- | --- | --- |
| Đầu | Chưa có lệnh | 0 | P0 | 2/2 | 0/0 |
| 1 | Chấp nhận | 1 | P1 | 1/2 | 2/0 |
| 2 | Chấp nhận | 2 | P0 | 1/3 | 2/0 |
| 3 | Từ chối vì lượt cũ | 2 | P0 | 1/3 | 2/0 |
| 4 | Chấp nhận | 3 | P1 | 0/3 | 4/0 |

Bước 3 là ý định gắn với cơ hội cũ, không phải lựa chọn mới ở lượt 2. Tự sửa nó có thể thực hiện lại một việc người chơi chỉ muốn thử xác nhận.

**Bài 2.** H–H–R–H lần lượt đưa năng lượng 2 → 1 → 0 → 1 → 0, được 6 điểm. R–H–H–H đưa năng lượng 2 → 3 → 2 → 1 → 0, cũng được 6 điểm. H–R–R–H đưa năng lượng 2 → 1 → 2 → 3 → 2, được 4 điểm. Nếu có bốn lần H thì toàn bộ bốn lượt đã dùng cho H, không còn lượt R; tổng năng lượng cần 4 nhưng ban đầu chỉ có 2. Nếu R miễn lượt, ngân sách thời gian không còn buộc đánh đổi như cũ; đó là thay đổi đáng kể của thiết kế. Chỉ khi triển khai miễn lượt trái đặc tả thì mới gọi đó là lỗi thực thi.

**Bài 3.** P0 bắt đầu sẽ lấy hạt và được 1 điểm; P1 bắt đầu sẽ được 1 điểm trong phiên còn lại. Đổi nhãn đầy đủ có thể PASS vì người thắng được đổi tương ứng. Tuy vậy, vai “đi trước” vẫn có lợi thế tuyệt đối trong tình huống này. Một cam kết như “một trận gồm hai ván đổi người bắt đầu, tổng cơ hội lấy hạt ban đầu ngang nhau” có thể kiểm tra bằng cặp ván, nhưng vẫn cần xem cách tính kết quả hòa và chiến thuật còn lại. Một lựa chọn khác là xử lý hai lựa chọn đồng thời rồi dùng chính sách chia hoặc hòa rõ ràng. Mỗi cách thay đổi một phần trải nghiệm, không có cách mặc nhiên tốt cho mọi mục tiêu.

**Bài 4.** Bảng dự kiến theo bộ luật đã giao:

| Yêu cầu | Xử lý | Lượt đã dùng | Năng lượng | Điểm | Phiên |
| --- | --- | --- | --- | --- | --- |
| Đầu | Chưa có yêu cầu | 0 | 1 | 0 | Đang chơi |
| H lần 1 | Chấp nhận | 1 | 0 | 2 | Đang chơi |
| H lần 2 | Từ chối vì thiếu năng lượng | 1 | 0 | 2 | Đang chơi |
| R | Chấp nhận | 2 | 1 | 2 | Đang chơi |
| H lần 3 | Chấp nhận | 3 | 0 | 4 | Thắng |

Báo cáo tối thiểu để kiểm tra **việc tăng lượt khi từ chối** chỉ cần trạng thái đầu đã nêu và chuỗi H → H. Sau yêu cầu thứ hai, dự kiến vẫn là lượt 1, năng lượng 0, điểm 2, đang chơi. Nếu bản dựng cụ thể trả lượt 2, đã có phản ví dụ của hợp đồng từ chối; lưu phiên bản, đầu vào và trạng thái đọc lại đó. Khi chưa chạy bản dựng nghi ngờ, phải ghi đây là **dự kiến kiểm tra**, không bịa rằng đã quan sát lượt 2. Chuỗi đầy đủ H → H → R → H còn cho thấy ảnh hưởng tới cơ hội thắng: nhánh sai có thể chốt thua ngay sau R vì đã tính đủ ba lượt, dù bản luật đúng cho thắng ở hành động được chấp nhận cuối.

Bốn ca hồi quy độc lập có thể ghi như sau:

| Ca | Thiết lập và lệnh | Kết quả phải kiểm tra |
| --- | --- | --- |
| Từ chối không mất lượt | Từ đầu, thực hiện H rồi gửi H lần nữa | Lần hai bị từ chối; toàn bộ trạng thái vẫn bằng trạng thái sau H đầu |
| Thắng ở lượt cuối | Từ đầu, thực hiện H → R → H | Sau bước cuối: lượt 3, năng lượng 0, điểm 4, thắng; không chốt thua trước khi cộng điểm |
| Phục hồi ở trần | Từ đầu, thực hiện R → R | Sau R đầu: lượt 1, năng lượng 2; sau R thứ hai: lượt 2, năng lượng vẫn 2, điểm 0, đang chơi |
| Không đổi sau chốt | Từ đầu, thực hiện H → R → H rồi gửi R | R cuối bị từ chối vì phiên đã kết thúc; lượt 3, năng lượng 0, điểm 4 và kết quả thắng giữ nguyên |

Các ca bảo vệ những hợp đồng khác nhau. Đặc biệt, phép kiểm tra điểm không âm vẫn có thể PASS ở bản tăng lượt sai, nên phải đọc cả ngân sách hành động và kết quả phiên.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao năng lượng luôn không âm vẫn chưa đủ chứng minh thu hoạch được tính đúng?
2. Trong một game dùng ngẫu nhiên, cần thêm dữ kiện gì để tái lập chuyển trạng thái?
3. Vì sao một phép đổi nhãn PASS vẫn có thể đi cùng lợi thế của người bắt đầu?
4. Trong mô hình hữu hạn, khi nào hai lịch sử đi tới cùng state có thể được gộp khi duyệt?
5. Nếu đổi luật để bỏ lượt không tăng bộ đếm, vì sao cần xem lại cam kết kết thúc dù một bộ duyệt có khử trùng trạng thái vẫn chạy xong?
6. Vì sao 281 trạng thái đạt tới và tất cả ca PASS không chứng minh một giao diện thật truyền đạt chi phí công bằng cho hai người?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Một lệnh có thể cộng điểm hai lần nhưng vẫn trừ tài nguyên hợp lệ hoặc không chạm ngưỡng âm. Cần đối chiếu việc chấp nhận, số lần cập nhật và lượng thay đổi của đúng hành động.
2. Cần phiên bản luật, trạng thái nguồn, lệnh và dữ kiện ngẫu nhiên đã dùng. Nếu lưu seed, còn phải bảo đảm hoặc mô tả cách tiêu thụ chuỗi để lần chạy lại thật sự tương ứng.
3. Đổi nhãn chỉ nói rằng không ưu tiên tên P0/P1 trong cam kết đang thử. Nếu ai đi trước cũng luôn lấy được tài nguyên chung, hai phiên đổi nhãn vẫn đối xứng nhưng vị trí đi trước vẫn mạnh.
4. Khi state chứa đủ mọi dữ kiện liên quan để quyết định tương lai theo luật. Nếu lịch sử “đã nhận thưởng lần đầu” không được biểu diễn, việc gộp có thể che mất khác biệt cần kiểm tra.
5. Lập luận cũ dựa trên việc mỗi hành động được chấp nhận làm bộ đếm tiến tới 8. Khi bỏ lượt không tăng bộ đếm, người chơi có thể lặp mãi ở cùng trạng thái; bộ duyệt thấy trạng thái ấy rồi bỏ qua nên kết thúc, nhưng điều đó không chứng minh mọi đường chơi sẽ kết thúc. Cần quyết định có chấp nhận trì hoãn vô hạn không, hoặc thêm chính sách tiến triển và ca thử tương ứng.
6. Con số ấy chỉ nói về mô hình lõi hữu hạn và các phép xác nhận đã viết. Nó không chứa kích thước chữ, tín hiệu màu, thời điểm hiển thị hay cách người thật hiểu thông báo; cần thử giao diện trên điều kiện sử dụng đại diện, đồng thời không gọi khác biệt kỹ năng hay nhu cầu hỗ trợ là bất công nếu chưa đối chiếu cam kết của chế độ.

</details>

## Checklist nghiệm thu kiểm tra luật

- [ ] Ghi phiên bản luật, giới hạn mô hình và cam kết công bằng cụ thể trước khi chọn phép thử.
- [ ] Xác định nguồn chuẩn của lượt, điểm, năng lượng và kết quả; hiệu ứng không tự cấp điểm.
- [ ] Viết cả bất biến miền giá trị lẫn lượng thay đổi của từng hành động được chấp nhận.
- [ ] Có ca thiếu năng lượng và lệnh cũ kiểm tra toàn bộ trạng thái không đổi khi từ chối.
- [ ] Kiểm tra mức năng lượng 0, 1 và trần 3 theo đúng chính sách tiêu lượt của “Vườn Hai Ca”.
- [ ] Kiểm tra hành động thứ tám được áp dụng trước khi chốt điểm và mọi hành động sau đó bị từ chối.
- [ ] Phép đổi nhãn đổi đồng thời dữ kiện, actor, người bắt đầu và người thắng; không suy rộng thành không có lợi thế đi trước.
- [ ] Phân tích chu trình cùng mọi chi phí thời gian, không chỉ nhìn năng lượng ròng hoặc số điểm nhận thêm.
- [ ] Bộ duyệt chỉ gộp trạng thái khi dữ kiện đã đủ quyết định tương lai, và báo rõ phần hữu hạn đã duyệt.
- [ ] Mỗi phản ví dụ lưu trạng thái đầu, chuỗi rút gọn, dự kiến, quan sát thật và ca hồi quy; không ghi giả kết quả chưa chạy.
- [ ] Tách bằng chứng của lõi luật khỏi chơi thử về cách hiểu thông tin, khả năng tiếp cận và trải nghiệm.

## Ghi nhớ

Một quy trình vững không bắt đầu bằng việc chạy càng nhiều trận càng tốt. Hãy chọn cam kết, viết điều kiện, tạo bằng chứng tái lập rồi phân loại phản ví dụ. Kiểm tra tự động giúp bảo vệ hợp đồng; chơi thử giúp xem người chơi có đọc được hợp đồng ấy và tạo ra trải nghiệm mong muốn hay không.

## Tài liệu tham khảo

- [Node.js — Assert](https://nodejs.org/api/assert.html): tra `node:assert/strict`, so sánh sâu và thông báo thất bại dùng trong bộ kiểm tra JavaScript của bài.
- [fast-check — Model based testing](https://fast-check.dev/docs/guides/model-based-testing/): tìm hiểu cách mô hình hóa lệnh, điều kiện và chuỗi thao tác khi mở rộng kiểm thử dựa trên mô hình; ví dụ của bài dùng bộ duyệt tự viết, không phụ thuộc fast-check.
- [fast-check — Properties](https://fast-check.dev/docs/reference/properties/): tra cách diễn đạt thuộc tính và kiểm tra trên nhiều đầu vào; dùng để học tiếp sau các ca ví dụ và phép duyệt hữu hạn.
- [Game Accessibility Guidelines — Offer a wide choice of difficulty levels](https://gameaccessibilityguidelines.com/offer-a-wide-choice-of-difficulty-levels/): tham khảo cách cung cấp mức thử thách phù hợp với các khả năng người chơi; không dùng hướng dẫn này làm định nghĩa duy nhất về công bằng thi đấu.

