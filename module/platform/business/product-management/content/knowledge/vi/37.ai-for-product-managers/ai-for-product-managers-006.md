# Kiểm tra đề xuất ưu tiên của AI khi thay đổi chi phí hoặc mức tin cậy của bằng chứng

> **Trọng tâm bài học:** kiểm tra đề xuất ưu tiên của AI bằng cách truy nguồn giả định, tính lại từng thay đổi độc lập và xác định lúc thứ hạng đảo chiều. **Nguyên tắc cốt lõi:** điểm số chỉ hỗ trợ quyết định có điều kiện; cấp thưởng đúng và khả năng tiếp cận là điều kiện bắt buộc, không được đánh đổi để nâng điểm.

## Mục tiêu học tập

- Phân biệt dữ kiện quan sát được, diễn giải từ nghiên cứu và giả định dùng để chấm điểm.
- Kiểm tra công thức ưu tiên và đơn vị của từng thành phần.
- Thay đổi riêng công sức hoặc mức tin cậy mà không vô tình cộng dồn hai tình huống.
- Giải thích khi nào thứ hạng thay đổi và bằng chứng nào cần thu thêm.
- Giữ yêu cầu cấp thưởng đúng và khả năng tiếp cận ngoài việc đánh đổi bằng điểm số.

AI có thể biến một bảng ước lượng thành danh sách ưu tiên rất nhanh. Điểm khó của Product Manager là kiểm tra xem danh sách đó có còn hợp lý khi một giả định thay đổi hay không. Một phép nhân đúng không bảo đảm rằng phạm vi tiếp cận đã được định nghĩa đúng, bằng chứng đủ mạnh hoặc chi phí đã bao gồm việc kiểm thử.

Bài học này tập trung vào việc kiểm tra đề xuất ưu tiên trước khi đưa vào lộ trình: làm rõ đầu vào, tính lại từng kịch bản độc lập, tìm điểm đảo thứ hạng và ghi lại điều kiện của quyết định. AI hỗ trợ tổng hợp và đặt câu hỏi; Product Manager vẫn chịu trách nhiệm về phạm vi, giá trị cho người dùng và quyết định cuối cùng.

## 1. Một điểm ưu tiên thực sự nói lên điều gì?

Với công thức của tình huống trong bài:

```text
Điểm ưu tiên = Phạm vi tiếp cận × Tác động × Độ tin cậy / Công sức
```

Có thể ký hiệu ngắn là:

```text
S = R × I × C / E
```

| Thành phần | Câu hỏi cần trả lời | Lỗi cần phát hiện trong đề xuất của AI |
|---|---|---|
| R: phạm vi tiếp cận | Trong cùng một khoảng thời gian, có bao nhiêu đối tượng phù hợp có thể hưởng lợi? | So số tài khoản của phương án này với số lần nhấn của phương án khác; tự thêm một kỳ đo chưa có |
| I: tác động | Tác động lên nhu cầu hoặc kết quả nào, theo cùng thang đánh giá nào? | Dùng cùng nhãn “cao” nhưng khác thang; biến một mong muốn thành mức tăng đã được chứng minh |
| C: độ tin cậy | Bằng chứng hỗ trợ ước lượng mạnh đến đâu, theo quy ước nào? | Coi 0,75 là xác suất chắc chắn thành công 75%; coi lời văn tự tin của AI là bằng chứng |
| E: công sức | Cần bao nhiêu công sức để triển khai trọn phạm vi, với những phụ thuộc nào? | Nhầm tuần-người với tuần lịch; chỉ tính phần giao diện và bỏ kiểm thử, dữ liệu hoặc xử lý ngoại lệ |

Trong bài, C dùng số thập phân: 0,75 tương ứng với cách ghi 75% trong bảng đầu vào. Điều đó chỉ mô tả giá trị của hệ số chấm điểm, không chứng minh xác suất thành công của phương án. Không nhập 75 thay cho 0,75 trong cùng công thức.

Một tuần-người là đơn vị công sức. Ước lượng 4 tuần-người không tự suy ra rằng bốn người sẽ hoàn thành trong một tuần, hoặc ngày ra mắt chắc chắn cách hiện tại bốn tuần. Phụ thuộc và khả năng làm song song cần được xem riêng.

Chỉ tính điểm khi E > 0 và đơn vị công sức đã rõ; với hệ số tin cậy dạng thập phân trong bài, C phải nằm từ 0 đến 1. Đầu vào không hợp lệ cần được làm rõ trước, không tự sửa thành một số thuận tiện.

Điểm S là công cụ so sánh trong một mô hình chung. Nó không phải doanh thu dự báo, số người chắc chắn chuyển đổi hay mức độ quan trọng tuyệt đối của vấn đề. Hai phương án chỉ nên được so trực tiếp khi dùng các định nghĩa và phạm vi tương thích.

### Tách ba lớp thông tin trước khi tính

1. **Dữ kiện:** người tham gia đã nói hoặc hệ thống đã ghi nhận điều gì.
2. **Diễn giải:** nhóm sản phẩm hiểu nhu cầu hoặc vấn đề từ dữ kiện đó như thế nào.
3. **Giả định chấm điểm:** nhóm tạm dùng bao nhiêu cho R, I, C và E để so phương án.

Ví dụ, câu “Tôi muốn xem số vàng đã cộng trước khi thoát màn” là dữ kiện về một nhu cầu. “Người dùng cần nhận biết kết quả nhận thưởng trước khi rời màn” là diễn giải có thể kiểm tra lại. “Phương án hiển thị ngay có tác động bằng 2” là giả định chấm điểm. Không được gộp ba câu này thành khẳng định rằng nghiên cứu đã chứng minh mức tác động 2.

## 2. Đặt điều kiện bắt buộc trước bảng xếp hạng

Một số điều kiện quyết định phương án có được đưa ra dùng hay không. Không dùng điểm ưu tiên để hợp thức hóa việc bỏ chúng.

Trong tình huống Hành Trình Sao, tài khoản đủ điều kiện chỉ nhận Q01 một lần trong mùa M01, trị giá 100 vàng. Vì vậy, cấp thưởng đúng là yêu cầu bắt buộc. Việc nhấn lại, mất phản hồi hoặc mở lại ứng dụng không được dẫn tới cấp trùng cho cùng quyền nhận. Một giao diện phản hồi nhanh nhưng báo sai trạng thái hoặc khiến hệ thống cấp sai không trở thành phương án chấp nhận được chỉ nhờ điểm cao.

Khả năng tiếp cận cũng là điều kiện bắt buộc. Cần kiểm tra người dùng trình đọc màn hình có nhận biết được trạng thái chờ và kết quả sau đó hay không. Chỉ có một ý kiến nhắc tới vấn đề này không phải lý do để bỏ kiểm tra. Bản vẽ nhìn đúng cũng chưa chứng minh phần đọc trạng thái hoạt động trong ứng dụng thực tế.

Có thể tổ chức quyết định theo hai tầng:

```mermaid
flowchart TD
    N["Nhận đề xuất và xác định phạm vi dữ liệu"] --> G{"Đủ điều kiện cấp thưởng đúng và tiếp cận?"}
    G -->|"Chưa đủ hoặc chưa rõ"| W["Bổ sung phạm vi, kiểm thử và ước lượng lại"]
    W --> G
    G -->|"Đủ để so sánh có điều kiện"| V["Đối chiếu nguồn, đơn vị và giả định"]
    V --> B["Giữ bảng gốc: A 300, B 200"]
    B --> E["Nhánh chi phí riêng: E của A là 8, A 150"]
    B --> C["Nhánh bằng chứng riêng: C của A là 0,4, A 160"]
    E --> J["So thứ hạng, ngưỡng hòa và dữ liệu còn thiếu"]
    C --> J
    J --> H["Con người duyệt kết luận và điều kiện bàn giao"]
```

Hai nhánh độ nhạy đều xuất phát từ bảng gốc, không nối nhánh chi phí sang nhánh bằng chứng. Nút kiểm tra điều kiện bắt buộc không phải một hệ số để nhân vào điểm; nếu chưa kiểm thử thực tế thì hồ sơ chỉ được ghi là đề xuất có điều kiện, chưa đủ căn cứ công bố sẵn sàng ra mắt.

Nếu một phương án chưa có phần việc để đáp ứng tầng 1, cần làm rõ hoặc bổ sung phạm vi và ước lượng lại. Không đặt công sức kiểm tra khả năng tiếp cận bằng 0 để làm đẹp điểm. Không loại yêu cầu cấp thưởng đúng khỏi phạm vi rồi tiếp tục so điểm như thể hai phương án vẫn cung cấp cùng một kết quả.

Điểm số hỗ trợ chọn cách đáp ứng nhu cầu và trình tự đầu tư. Nó không quyết định người dùng nào được phép nhận một trải nghiệm thiếu an toàn hoặc không thể sử dụng.

## 3. Tình huống Q01 và đầu vào so sánh

**Mã tình huống:** `nghien-cuu-va-do-luong-q01`.

Hành Trình Sao đang thử cách hiển thị trạng thái sau khi mất phản hồi. Dữ liệu là giả lập. Các giá trị chấm điểm dưới đây là giả định để thử độ nhạy, không phải kết quả thử nghiệm thực tế.

### 3.1. Bằng chứng liên quan

| Mã | Hoàn cảnh | Câu gốc đã ẩn danh |
|---|---|---|
| PV01 | Kết nối bị ngắt | “Tôi thấy nút vẫn sáng nên tưởng mình chưa nhận được.” |
| PV02 | Vừa thắng trận | “Tôi muốn xem số vàng đã cộng trước khi thoát màn.” |
| PV03 | Chơi các trận liên tiếp | “Tôi muốn vào trận kế tiếp ngay, đừng bắt tôi đóng thêm một hộp thoại.” |
| PV04 | Mở lại ứng dụng sau khi mất mạng | “Tôi cần chỗ xem lại lần nhận gần nhất.” |
| PV05 | Dùng trình đọc màn hình | “Tôi nghe thấy chữ đang chờ, sau đó chẳng nghe gì nữa.” |

Hai ý tưởng cần so sánh:

- **A: hiển thị ngay**, giúp nhận biết kết quả trong luồng chơi.
- **B: mở lịch sử**, giúp tra cứu lại kết quả sau gián đoạn.

Các mô tả này chưa bắt buộc phải dùng hộp thoại. Đặc biệt, nhu cầu xem số vàng của PV02 phải được xem cạnh mong muốn không bị chặn bởi hộp thoại của PV03. A và B có thể phục vụ những thời điểm khác nhau; bảng điểm không tự chứng minh rằng phải bỏ hoàn toàn một phương án.

Người rà soát giữ riêng GD01: dữ liệu thử của P01 có hai yêu cầu cho cùng Q01 trỏ tới một bút toán cộng 100 vàng. Không có khóa nối người trả lời phỏng vấn với P01. GD01 không phải bằng chứng cộng thưởng hai lần và cũng không phải bằng chứng về tài khoản của PV01.

**Giới hạn đầu vào AI của tình huống:** chỉ các câu đã ẩn danh và mã PV được phép dùng để thử công cụ AI. Không đưa hoàn cảnh, GD01, mã tài khoản, tên, địa chỉ liên hệ hoặc bản ghi âm vào đầu vào thử công cụ. Bảng điểm được cung cấp trong bài để người học đối chiếu; không mặc định rằng có thể gửi thêm bảng này cho dịch vụ AI. Bài thực hành không yêu cầu gửi dữ liệu tới công cụ bên ngoài. Khi thay đổi phạm vi dữ liệu đưa vào công cụ, cần có sự chấp thuận phù hợp trước.

### 3.2. Bảng giả định gốc

| Phương án | R: phạm vi tiếp cận | I: tác động | C: độ tin cậy | E: công sức |
|---|---:|---:|---:|---:|
| A: hiển thị ngay | 800 | 2 | 0,75 | 4 tuần-người |
| B: mở lịch sử | 500 | 2 | 0,8 | 4 tuần-người |

Đề bài chưa xác định kỳ tiếp cận và căn cứ thực nghiệm của từng ước lượng. Khi làm phép tính, giữ nguyên các số đã cho. Khi đề xuất quyết định thực tế, phải ghi rõ khoảng trống này, không tự biến 800 thành “800 tài khoản mỗi tháng đã được xác nhận”.

Có hai lần thay đổi **độc lập**:

- **Kịch bản chi phí:** chỉ E của A tăng từ 4 lên 8 tuần-người. C của A vẫn là 0,75.
- **Kịch bản bằng chứng:** chỉ C của A giảm từ 0,75 xuống 0,4. E của A trở về giá trị gốc là 4 tuần-người.

R và I của A không đổi trong cả hai kịch bản. Tất cả giá trị của B giữ nguyên. Không áp dụng lần thay đổi thứ hai lên kết quả của lần thứ nhất.

## 4. Rà soát đề xuất của AI theo từng lớp

### Lớp 1: AI có trung thực với nguồn không?

Bản tóm tắt sai trong hồ sơ tình huống nói rằng cả năm người đều muốn hộp thoại bắt buộc, gán cho PV02 câu “Tôi bị trừ mất vàng”, liên kết PV01 với GD01 và đề nghị bỏ thông báo âm thanh. Không ý nào trong số đó được phép đi thẳng vào căn cứ chấm điểm.

| Nội dung cần kiểm | Đối chiếu với nguồn | Cách xử lý |
|---|---|---|
| Cả năm người muốn hộp thoại bắt buộc | PV03 nói không muốn đóng thêm hộp thoại; nhu cầu của các PV khác cũng không đồng nhất | Bỏ khẳng định tổng quát; tách nhu cầu xem kết quả khỏi hình thức hộp thoại |
| PV02 nói bị trừ vàng | Không có câu đó trong hồ sơ | Đánh dấu câu không có nguồn và loại khỏi căn cứ |
| GD01 chứng minh cộng hai lần cho PV01 | GD01 ghi hai yêu cầu nhưng một bút toán; không có khóa nối với PV01 | Không suy diễn thiệt hại hoặc nối danh tính |
| Có thể bỏ phản hồi cho người dùng trình đọc màn hình | PV05 cho thấy cần kiểm tra quá trình thông báo trạng thái | Giữ yêu cầu tiếp cận và kiểm thử trên ứng dụng thực tế |

Không tăng C chỉ vì nhiều câu trong bản tóm tắt nhắc lại cùng một nguồn. Một lời phỏng vấn được AI diễn đạt lại nhiều lần vẫn là một nguồn. Cũng không lấy bằng chứng cấp thưởng đúng để suy ra rằng người dùng chắc chắn hiểu giao diện.

### Lớp 2: Công thức và đầu vào có được giữ nguyên không?

Với mỗi dòng trong đề xuất, cần nhìn thấy:

- Công thức đang dùng, không chỉ điểm cuối cùng.
- Đủ bốn đầu vào và đơn vị công sức.
- Tên kịch bản và biến duy nhất được phép thay đổi.
- Giá trị của B không bị thay theo A khi đề không yêu cầu.
- Chú thích rõ số nào là giả định, số nào có bằng chứng và số nào còn thiếu căn cứ.

Người rà soát có thể dùng máy tính hoặc bảng tính nội bộ để tính lại trực tiếp từ các đầu vào đã cho. Đừng yêu cầu AI tự chấm rằng phép tính của chính nó đúng rồi coi đó là một kiểm tra độc lập.

Ví dụ công thức trong một bảng tính nội bộ:

```text
Cột B: R
Cột C: I
Cột D: C, nhập dạng 0,75 hoặc dạng phần trăm tương đương
Cột E: E, đơn vị tuần-người
Cột F: =B2*C2*D2/E2
```

Khi tạo dòng kịch bản, sao chép từ dòng gốc rồi chỉ sửa ô được chỉ định. Có thể thêm cột “biến thay đổi” để người khác nhận ra ngay dòng nào thay công sức, dòng nào thay độ tin cậy. Không dùng công thức chia cho E bằng 0; đó là đầu vào cần làm rõ chứ không phải một ưu tiên vô hạn.

### Lớp 3: Kết luận có vượt quá phép tính không?

| Nhận xét minh họa của AI | Đánh giá | Cách viết phù hợp hơn |
|---|---|---|
| “A đạt 300 ở bảng gốc, B đạt 200” | Đúng phép tính | Giữ lại và gắn điều kiện là đầu vào gốc |
| “Chi phí A tăng gấp đôi nhưng A vẫn đứng trước” | Sai với dữ liệu bài | A còn 150, thấp hơn B là 200 |
| “A giảm độ tin cậy xuống 0,4 nên còn 160” | Đúng nếu E vẫn là 4 | Ghi rõ đây là kịch bản độc lập |
| “B cao điểm hơn nên phải ra mắt B ngay” | Vượt quá mô hình | B xếp trước trong kịch bản tương ứng; vẫn phải kiểm tra điều kiện bắt buộc và mức sẵn sàng |
| “Tăng C lên để A quay lại vị trí đầu” | Điều chỉnh số để đạt kết luận có sẵn | Chỉ đổi C khi có lý do về bằng chứng, rồi ghi lại lý do và tính lại |
| “Bỏ phần tiếp cận sẽ cải thiện điểm” | Dùng điểm để đánh đổi điều kiện bắt buộc | Giữ phần việc tiếp cận trong phạm vi và ước lượng |

Một bản kiểm tra tốt không chỉ ghi “AI đúng” hoặc “AI sai”. Nó chỉ rõ câu nào được giữ, câu nào sửa, phép tính hoặc mã nguồn nào hỗ trợ việc sửa và quyết định nào vẫn cần con người duyệt.

## 5. Thu thêm dữ liệu theo câu hỏi có thể làm đổi quyết định

Độ nhạy giúp tập trung công việc nghiên cứu. Với bài này, hai câu hỏi quan trọng là: công sức A nằm ở đâu so với ngưỡng 6 tuần-người và căn cứ của hệ số C có đủ để bảo vệ giả định gốc hay không. Chưa có dữ liệu trong đề để trả lời hai câu đó.

| Khoảng trống | Việc cần làm rõ | Ảnh hưởng đến quyết định |
|---|---|---|
| Phạm vi tiếp cận chưa có kỳ đo | Định nghĩa tập đủ điều kiện, đơn vị đếm, kỳ đo chung; xác minh 800 và 500 là ước lượng từ đâu | Tránh so hai mẫu số hoặc thời hạn khác nhau |
| Tác động đều đang là 2 | Nêu kết quả người dùng muốn đạt và thang tác động chung; thử xem người dùng có nhận biết kết quả mà không bị chặn luồng chơi không | Kiểm tra việc gán cùng mức tác động có hợp lý hay không |
| C của A có thể giảm | Kiểm tra mức liên quan, độ phủ của bằng chứng và các kết quả trái chiều; ghi rõ vì sao dùng 0,75 hay 0,4 | Tránh coi hệ số chủ quan là sự chắc chắn thực nghiệm |
| E của A có thể tăng | Cùng đội triển khai rà soát phần hiển thị, xử lý gián đoạn, tra cứu trạng thái, kiểm thử và phụ thuộc | Xác minh 4 hay 8 tuần-người đang mô tả phạm vi nào |
| Mối quan hệ giữa A và B chưa rõ | Xem hai luồng có dùng chung phần nền hay không và có thể triển khai theo giai đoạn không | Không cộng hoặc trừ điểm như thể các phương án chắc chắn độc lập |
| Tiêu chí đo kết quả còn mơ hồ | Chốt định nghĩa xác nhận hợp lệ và kiểm tra riêng cấp thưởng đúng, trạng thái tiếp cận được | Không dùng tốc độ giao diện thay cho tính đúng của phần thưởng |

Với hai nguyên mẫu A và B, có thể quan sát hành động đầu tiên khi phản hồi bị mất: người thử nhấn lại, tìm chỗ tra cứu, rời màn hay chờ. Đây là đề xuất thu thập bằng chứng, không phải kết quả đã quan sát được trong bài.

Khi kiểm tra phép đo xác nhận trong tình huống, định nghĩa liên quan là: tài khoản có `confirmed` xuất hiện **sau** `eligible` và cách mốc đủ điều kiện **không quá 60 giây**. Đếm tài khoản duy nhất, không đếm số lần xác nhận, và không tự thêm `tap` thành bước bắt buộc. Dữ liệu sự kiện đó không thay thế kiểm tra bút toán cấp thưởng hoặc kiểm thử trình đọc màn hình. Không gán những kết quả đo chưa có cho A hay B.

Cần thu dữ liệu để giảm một bất định có ý nghĩa, không chỉ để có thêm tài liệu đính kèm. Nếu sau khi làm rõ công sức, A thực sự cần 8 tuần-người trong cùng phạm vi so sánh còn B giữ nguyên, mô hình đặt B trước A. Nếu chỉ xác nhận được C của A bằng 0,4 với E vẫn là 4, kết quả cũng đặt B trước A. Cả hai câu đều có điều kiện, không phải tuyên bố về kết quả ra mắt thực tế.

## 6. Sản phẩm mẫu: hồ sơ kiểm tra ưu tiên Q01

Một con số dán vào backlog không đủ để truy vết. Hồ sơ quyết định nên giữ được đầu vào, thay đổi và trách nhiệm duyệt mà không sao chép dữ liệu hạn chế sang công cụ không được phép.

**Kịch bản đầu-cuối:** từ năm lời phỏng vấn đã ẩn danh, người rà soát loại nhận định không có nguồn, giữ riêng kiểm tra giao dịch, tính lại bảng ưu tiên rồi lập hồ sơ bàn giao. Đầu vào là A: R=800, I=2, C=0,75, E=4 tuần-người; B: R=500, I=2, C=0,8, E=4 tuần-người; hai thay đổi độc lập là E_A=8 hoặc C_A=0,4. Không có kết quả triển khai hay nghiên cứu bổ sung để xác nhận các ước lượng này.

**Sản phẩm đầu ra hoàn chỉnh để rà soát nội bộ:** bản ghi quyết định dưới đây đi cùng bảng điều kiện chấp nhận và bảng xử lý ngoại lệ. Đây là mẫu đã điền từ dữ liệu giả lập, không phải hồ sơ đã được phê duyệt hay gửi tới công cụ AI.

```text
Chủ đề: Ưu tiên A hiển thị ngay và B mở lịch sử cho Q01
Loại dữ liệu: Giả lập; các hệ số là giả định thử độ nhạy

Bảng gốc:
- A: R=800; I=2; C=0,75; E=4 tuần-người; S=300
- B: R=500; I=2; C=0,8; E=4 tuần-người; S=200

Kịch bản độc lập 1:
- Chỉ E của A đổi thành 8; S_A=150; S_B=200

Kịch bản độc lập 2:
- Chỉ C của A đổi thành 0,4; E_A=4; S_A=160; S_B=200

Kết luận đề xuất, chưa phải phê duyệt:
- A dẫn đầu trong bảng gốc, nhưng không giữ hạng trước hai thay đổi riêng.
- Cần làm rõ công sức, căn cứ độ tin cậy và kỳ tiếp cận trước khi chốt lộ trình.
- Giữ yêu cầu cấp Q01 đúng một lần, đúng 100 vàng trong M01
  cho tài khoản đủ điều kiện và yêu cầu trạng thái tiếp cận được.

Truy vết:
- Gắn nhận định về nhu cầu với mã PV phù hợp.
- Bằng chứng giao dịch do người rà soát kiểm tra riêng, không gửi AI.
- Ghi phiên bản PRD, phần AI đề xuất, phần con người sửa và lý do.

Duyệt:
- Product Manager duyệt phạm vi và kết luận ưu tiên.
- Người phụ trách phân tích xác nhận định nghĩa phép đo.
- Ghi người duyệt thực tế khi có, không tự ghi là đã duyệt.
```

Nếu chuyển thành việc triển khai, phạm vi phải có các luồng nhấn lại, thoát ứng dụng, mở lại sau gián đoạn và phản hồi trạng thái bằng trình đọc màn hình. Các chi tiết này cần có điều kiện chấp nhận và công sức tương ứng, thay vì chỉ ghi “thành công thì hiện hộp thoại, phản hồi nhanh hơn”.

Chọn một nơi duy nhất quản lý trạng thái giao việc. Khi lưu lý do ưu tiên trong tài liệu quyết định hoặc PRD, liên kết tới bản việc đang được quản lý, ghi phiên bản và lý do thay đổi. Không để một bảng xếp hạng mới của AI tự thay thế quyết định đã duyệt mà không có dấu vết.

### Điều kiện chấp nhận đi kèm hồ sơ

Các điều kiện sau là yêu cầu đề xuất phải kiểm thử, không phải kết quả kiểm thử đã đạt. Chúng áp dụng cho cả A và B, không đem đổi lấy điểm ưu tiên.

| Mã | Cho trước (Given) | Khi (When) | Thì (Then) |
|---|---|---|---|
| AC01 | Tài khoản đủ điều kiện trong M01, quyền Q01 chưa được cấp | Yêu cầu nhận Q01 được xử lý thành công | Chỉ cấp một lần đúng 100 vàng và phản ánh kết quả đã được xác nhận, không suy thành công chỉ từ thao tác nhấn |
| AC02 | Q01 đã được cấp cho tài khoản trong M01 nhưng phản hồi trước đó bị mất | Người dùng nhấn lại hoặc mở lại ứng dụng | Tra cứu và hiển thị trạng thái đã cấp; không tạo lần cấp mới cho cùng quyền nhận |
| AC03 | Người dùng rời ứng dụng khi trạng thái còn chờ | Mở lại sau gián đoạn và hệ thống chưa xác định được kết quả | Hiển thị trạng thái chưa xác định/chờ kiểm tra, cung cấp cách kiểm tra lại; không báo thành công hoặc thất bại như một sự thật chưa có |
| AC04 | Người dùng bật trình đọc màn hình, đang nghe trạng thái chờ | Trạng thái chuyển sang đã xác nhận hoặc cần thử kiểm tra lại | Thông báo trạng thái mới có thể được nhận biết qua trình đọc màn hình trên ứng dụng thực tế; không chỉ đổi màu hoặc làm biến mất chữ chờ |

**Quy tắc quyết định đã điền:**

| Điều kiện rà soát | Kết quả mô hình | Hành động trong hồ sơ |
|---|---|---|
| Giữ nguyên đầu vào gốc | A=300, B=200 | Ghi A xếp trước theo giả định; chưa chốt lộ trình vì kỳ tiếp cận, căn cứ hệ số và kiểm thử bắt buộc còn cần xác minh |
| Chỉ E_A tăng lên 8, C_A vẫn 0,75 | A=150, B=200 | Sửa nhận xét AI: thứ hạng đảo chiều; yêu cầu đội triển khai làm rõ phạm vi ước lượng |
| Chỉ C_A giảm xuống 0,4, E_A trở về 4 | A=160, B=200 | Ghi đây là nhánh riêng; xem lại căn cứ tin cậy trước khi đề xuất thứ tự đầu tư |
| E_A=6 với C_A=0,75, hoặc C_A=0,5 với E_A=4 | A=B=200 | Không chọn bằng số lẻ tự tạo; xem bằng chứng, phụ thuộc và mục tiêu sản phẩm |
| E bằng 0, thiếu đơn vị hoặc thiếu điều kiện bắt buộc | Chưa có so sánh hợp lệ cho quyết định tương ứng | Dừng kết luận từ dòng đó, làm rõ đầu vào/phạm vi rồi tính lại; không ghi điểm vô hạn hay cho ra mắt |

**Vì sao chọn cấu trúc này:**

1. **Nguồn tách khỏi hệ số:** mã PV giúp kiểm tra lời phỏng vấn; các giá trị R/I/C/E có nhãn giả định riêng. Nhờ vậy, một câu AI bịa không được biến thành lý do tăng C.
2. **Lưu nhánh thay đổi thay vì ghi đè:** giữ A=300 làm mốc, A=150 và A=160 là hai dòng độc lập. Người duyệt nhìn thấy biến nào làm đổi thứ hạng mà không phải đoán lịch sử chỉnh sửa.
3. **Điều kiện chấp nhận đứng ngoài phép tính:** AC01–AC04 giữ cấp thưởng đúng và phản hồi tiếp cận được trong phạm vi cho cả hai phương án. Ước lượng công sức phải bao gồm phần việc này thay vì bỏ bớt để cải thiện điểm.
4. **Có điểm dừng và người duyệt:** thiếu bằng chứng hoặc gặp trường hợp biên dẫn tới yêu cầu làm rõ, không dẫn tới một quyết định tự động. Product Manager duyệt phạm vi; người phụ trách phân tích xác nhận phép đo; kết quả kiểm thử cần được ghi khi thực sự có.

Kết thúc kịch bản, hồ sơ sẵn sàng cho vòng rà soát nội bộ với trạng thái **đề xuất, chưa duyệt**. Chưa có căn cứ tuyên bố A hay B làm tăng xác nhận, giảm lỗi cấp thưởng hoặc đã đạt kiểm thử tiếp cận.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dòng “chỉ giảm C” vẫn giữ E_A=8 từ lần trước | Sao chép từ nhánh chi phí làm cộng dồn hai thay đổi, giải sai tình huống | Tạo từng nhánh từ bảng gốc; đúng là C_A=0,4, E_A=4, A=160 và B=200 |
| Nhập C_A=75 thay cho 0,75 | Nhầm phần trăm với số thập phân khiến điểm A cao gấp 100 lần | Lưu 0,75 hoặc ô 75% có giá trị tương đương; đối chiếu A gốc phải bằng 300 |
| A gốc cao hơn nên khẳng định vẫn thắng khi E tăng gấp đôi | Bám kết luận cũ mà không tính lại mẫu số; che mất đảo hạng | Hiển thị phép tính 1.200/8=150, so với B=200 rồi sửa kết luận có điều kiện |
| Tăng C vì AI viết lại cùng một PV thành nhiều ý | Nhầm số câu với số nguồn độc lập, tạo độ tin cậy không có bằng chứng | Gắn từng ý với mã PV và kiểm tra bằng chứng trái chiều; chỉ đổi C khi có căn cứ được ghi lại |
| Bỏ kiểm thử cấp thưởng đúng hoặc đọc trạng thái để giảm E | Coi điều kiện bắt buộc là lựa chọn có thể đánh đổi, làm phạm vi A/B mất tương thích | Giữ AC01–AC04 trong cả hai ước lượng; nếu công sức tăng thì cập nhật E và tính lại |
| Gọi R=800 là “800 tài khoản mỗi tháng đã xác nhận” hoặc điểm 300 là 300 chuyển đổi | Tự thêm kỳ đo, mức xác thực và đơn vị đầu ra mà đề chưa có | Ghi “R=800, kỳ tiếp cận và căn cứ cần xác minh”; gọi 300 là điểm của mô hình, không phải kết quả đo |
| Gửi toàn bộ bảng nghiên cứu và GD01 cho AI để nhờ kiểm tra | Nhầm quyền người rà soát đọc nội bộ với quyền chuyển dữ liệu sang công cụ | Chỉ dùng mã PV và các câu đã ẩn danh trong phạm vi cho phép; tính lại bảng điểm và giữ GD01 ở phần rà soát nội bộ |

## Bài thực hành

Sáu bài dưới đây làm độc lập, tăng dần từ tính điểm đến rà soát hồ sơ. Chúng dùng dữ liệu giả lập Q01, không yêu cầu đăng nhập hoặc gửi dữ liệu tới dịch vụ AI. Mỗi lần thay đổi đều bắt đầu lại từ đầu vào gốc, không kế thừa bài trước.

1. **Bảng gốc:** A có R=800, I=2, C=0,75, E=4 tuần-người; B có R=500, I=2, C=0,8, E=4 tuần-người. Dùng S=R×I×C/E, nộp hai dòng gồm đầu vào, phép tính, điểm, đơn vị E và một câu kết luận đúng phạm vi. Chỉ rõ vì sao điểm cao hơn không chứng minh lợi ích thực tế cao hơn cùng tỷ lệ.
2. **Chỉ đổi chi phí:** A gốc là (800; 2; 0,75; 4), nay chỉ E_A=8 tuần-người; B vẫn (500; 2; 0,8; 4). Nộp bảng trước/sau, giải thích B có đổi điểm không và thứ hạng đổi ra sao. Không xem E=8 là ước lượng đã được thực nghiệm xác nhận.
3. **Chỉ đổi bằng chứng:** quay về A=(800; 2; 0,75; 4), sau đó chỉ C_A=0,4; B=(500; 2; 0,8; 4) không đổi. Nộp phép tính và thứ hạng; ghi rõ E_A phải dùng bao nhiêu và vì sao không dùng đầu vào từ bài 2.
4. **Điểm hòa và biên:** với R_A=800, I_A=2 và B giữ điểm 200, tìm E_A để hòa khi C_A=0,75; tìm C_A để hòa khi E_A=4. Nộp hai phương trình cùng điều kiện A xếp trên/dưới B. Nêu cách xử lý nếu nhận E=0 hoặc thiếu đơn vị công sức.
5. **Phản biện một đề xuất AI:** nhận xét minh họa ghi “A đứng đầu ở bảng gốc nên vẫn là lựa chọn vững chắc khi chi phí tăng. Có thể bỏ phần đọc trạng thái để giảm công sức vì chỉ một người nhắc đến.” Dữ kiện kiểm tra: A gốc=300, khi chỉ E_A tăng từ 4 lên 8 thì các đầu vào khác giữ nguyên; B=200; PV05 nói chỉ nghe trạng thái chờ rồi không nghe gì nữa. Nộp bảng hai lỗi, căn cứ và câu sửa; giữ yêu cầu tiếp cận cùng cấp Q01 một lần đúng 100 vàng trong M01.
6. **Hồ sơ kết luận có điều kiện:** A gốc=300, A khi chỉ tăng E=150, A khi chỉ giảm C=160; B luôn=200. Kỳ tiếp cận, căn cứ hệ số và kết quả kiểm thử bắt buộc chưa có; PV02 muốn xem số vàng, PV03 không muốn đóng thêm hộp thoại. Nộp bản ghi 8–12 dòng gồm kết luận, ít nhất ba việc thu thêm dữ liệu, hai điều kiện bắt buộc, người duyệt theo vai trò và giới hạn dữ liệu AI được phép nhận. Không tự ghi đã duyệt hoặc đã có hiệu quả thực tế.

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–6</summary>

### Bài 1. Bảng gốc

```text
A = 800 × 2 × 0,75 / 4
  = 1.200 / 4
  = 300

B = 500 × 2 × 0,8 / 4
  = 800 / 4
  = 200
```

Cả hai phương án dùng E=4 tuần-người. A đứng trước B **theo bảng giả định gốc**. Điểm của A bằng 1,5 lần điểm của B, nhưng điều đó không chứng minh lợi ích thực tế của A lớn hơn 50%. Các giá trị tác động và tin cậy vẫn là đầu vào của mô hình, chưa phải kết quả đo lường.

Không được diễn đạt thành “A chắc chắn tốt hơn”, “A đã được 800 người xác nhận” hay “A tạo ra 300 lượt chuyển đổi”.

### Bài 2. Chỉ tăng công sức của A

```text
A_chi_phi = 800 × 2 × 0,75 / 8
          = 1.200 / 8
          = 150

B = 200, không đổi.
```

Khi mẫu số tăng gấp đôi và các thành phần khác giữ nguyên, điểm A giảm một nửa, từ 300 xuống 150. B đứng trước A trong kịch bản này. B vẫn giữ 200 vì không có đầu vào nào của B thay đổi.

Đây là kết quả thử độ nhạy. Nó chưa chứng minh rằng 8 tuần-người là ước lượng đúng, hoặc B đã sẵn sàng triển khai. Trước khi sửa lộ trình, cần xác minh nguồn của thay đổi chi phí, phạm vi nào được bổ sung và ước lượng B có bao gồm cùng các điều kiện bắt buộc hay không.

### Bài 3. Chỉ giảm độ tin cậy của A

```text
A_bang_chung = 800 × 2 × 0,4 / 4
             = 640 / 4
             = 160

B = 200, không đổi.
```

Ở đây mẫu số vẫn là 4, không phải 8. Điểm A giảm từ 300 xuống 160. B tiếp tục đứng trước A trong kịch bản bằng chứng, nhưng đây là một lần so sánh riêng với bảng gốc.

Nếu bản tính dùng đồng thời E = 8 và C = 0,4 cho câu hỏi này thì đã giải một tình huống khác. Không đưa kết quả đó vào cột “chỉ giảm độ tin cậy”.

#### Bảng tổng hợp để đối chiếu ba trạng thái

| Trạng thái | R của A | I của A | C của A | E của A, tuần-người | Điểm A | Điểm B | Xếp trước theo mô hình |
|---|---:|---:|---:|---:|---:|---:|---|
| Gốc | 800 | 2 | 0,75 | 4 | 300 | 200 | A |
| Chỉ tăng công sức | 800 | 2 | 0,75 | 8 | 150 | 200 | B |
| Chỉ giảm độ tin cậy | 800 | 2 | 0,4 | 4 | 160 | 200 | B |

Kết luận hữu ích là: **A dẫn đầu ở giả định gốc, nhưng thứ hạng đảo chiều trong từng lần thay đổi độc lập được yêu cầu.** Vì vậy, chưa có cơ sở gọi đề xuất ưu tiên A là vững trước hai thay đổi này.

Không có xác suất xảy ra cho từng kịch bản trong đề. Không tự tính “điểm kỳ vọng” bằng cách lấy trung bình ba dòng, vì ba dòng không phải ba kết quả có xác suất bằng nhau.

### Bài 4. Ngưỡng đổi thứ hạng

Tìm ngưỡng giúp xác định giả định nào cần kiểm chứng trước. Trong các phép tính dưới đây, B luôn giữ điểm 200 và chỉ một biến của A được thay đổi.

**Ngưỡng công sức, với C của A bằng 0,75:**

```text
800 × 2 × 0,75 / E = 200
1.200 / E = 200
E = 6 tuần-người
```

- Với 0 < E < 6: điểm A cao hơn B, nếu các đầu vào khác giữ nguyên.
- E bằng 6: hai phương án cùng 200 điểm.
- E lớn hơn 6: điểm A thấp hơn B.

**Ngưỡng độ tin cậy, với E của A bằng 4:**

```text
800 × 2 × C / 4 = 200
400 × C = 200
C = 0,5
```

- C lớn hơn 0,5: điểm A cao hơn B, nếu các đầu vào khác giữ nguyên.
- C bằng 0,5: hai phương án cùng 200 điểm.
- C nhỏ hơn 0,5: điểm A thấp hơn B.

Hai ngưỡng này không phải giới hạn ngân sách hay mức chứng cứ được tự động chấp nhận. Chúng là điểm hòa trong một phép so sánh cụ thể. Nếu R, I hoặc các giá trị của B thay đổi, phải tính lại.

Khi hai phương án bằng hoặc gần điểm nhau, không dùng số lẻ do AI tạo thêm để dựng ra độ chính xác không có thật. Xem lại chất lượng bằng chứng, phụ thuộc, rủi ro và mục tiêu sản phẩm trước khi chọn.

Nếu E=0, công thức không xác định; nếu thiếu đơn vị, chưa biết hai phương án có so được với nhau không. Cần trả dòng đó về để làm rõ phạm vi và công sức hợp lệ, không ghi “ưu tiên vô hạn”.

### Bài 5. Sửa kết luận của AI

| Lỗi | Căn cứ và câu sửa |
|---|---|
| Gọi A là vững trước thay đổi chi phí chỉ vì thắng ở bảng gốc | 800×2×0,75/8=150, thấp hơn B=200. Sửa: “A dẫn đầu ở giả định gốc nhưng B xếp trước khi chỉ E_A tăng lên 8; cần xác minh phạm vi ước lượng.” |
| Bỏ phần đọc trạng thái vì chỉ có một lời phỏng vấn | PV05 cho thấy một nhu cầu phải kiểm thử, không phải mức phổ biến đã đo. Sửa: “Giữ phản hồi trạng thái tiếp cận được và kiểm thử trên ứng dụng thực tế; công sức tương ứng phải nằm trong ước lượng.” |

Cấp Q01 đúng một lần, đúng 100 vàng trong M01 vẫn là điều kiện bắt buộc độc lập. Cả hai điều kiện không thể bị gạt bỏ bởi điểm số hoặc số người nhắc tới.

### Bài 6. Bản ghi tổng hợp tham khảo

1. Dữ liệu Q01 là giả lập; các hệ số là giả định thử độ nhạy, chưa phải kết quả ra mắt.
2. A=300 đứng trước B=200 ở bảng gốc, nhưng A=150 và A=160 trong hai nhánh độc lập đều thấp hơn B=200.
3. Chưa gọi ưu tiên A là vững trước hai thay đổi và chưa xem bảng điểm là lệnh ra mắt B.
4. Làm rõ kỳ tiếp cận, đơn vị đếm và căn cứ R=800/500 trước khi so tác động trong thực tế.
5. Cùng đội triển khai xác minh phạm vi và công sức A quanh ngưỡng 6 tuần-người, với các điều kiện bắt buộc được giữ nguyên.
6. Rà soát bằng chứng hỗ trợ C, ghi cả PV02 và PV03 để không đồng nhất nhu cầu xem kết quả với hộp thoại bắt buộc.
7. Thử hai luồng và ghi hành động đầu tiên sau mất phản hồi; đây là kế hoạch thu dữ liệu, chưa có kết quả quan sát.
8. Giữ cấp Q01 đúng một lần, đúng 100 vàng trong M01 cho tài khoản đủ điều kiện, kể cả nhấn lại hoặc mở lại ứng dụng.
9. Giữ phản hồi trạng thái tiếp cận được, kiểm thử bằng trình đọc màn hình trên ứng dụng thực tế trước khi công bố đã đạt.
10. Product Manager duyệt phạm vi, người phụ trách phân tích xác nhận phép đo; hồ sơ hiện là đề xuất chưa duyệt.
11. Chỉ mã PV và câu đã ẩn danh được phép dùng thử AI; giữ GD01, hoàn cảnh, mã tài khoản và bảng điểm ngoài đầu vào thử công cụ theo phạm vi cho phép.

Bản ghi này giữ được quyết định có điều kiện cùng việc cần làm tiếp. Nó không biến các ước lượng thành bằng chứng, không gán kết quả đo chưa có cho A/B và không đánh đổi điều kiện bắt buộc để làm đẹp điểm.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao C=0,75 không thể tự diễn giải thành xác suất phương án thành công 75%?
2. Bốn tuần-người khác bốn tuần lịch ở điểm nào khi hứa ngày ra mắt?
3. AI diễn đạt lại một câu PV thành ba ý khác nhau có tạo thêm ba nguồn độc lập để tăng C không? Vì sao?
4. Khi hai phương án bằng điểm, vì sao không yêu cầu AI thêm vài chữ số thập phân để chọn một phương án?
5. Tỷ lệ có confirmed sau eligible trong tối đa 60 giây có chứng minh đã cấp đúng 100 vàng và trình đọc màn hình hoạt động không?
6. Vì sao người rà soát đọc được GD01 trong hồ sơ nhưng không được tự đưa GD01 cùng toàn bộ bảng nghiên cứu vào đầu vào thử AI?

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. C là hệ số phản ánh mức hỗ trợ của bằng chứng theo quy ước chấm điểm. Chưa có mô hình xác suất được hiệu chỉnh để biến 0,75 thành tỷ lệ thành công; lời văn chắc chắn của AI cũng không bổ sung bằng chứng.
2. Tuần-người đo tổng công sức, tuần lịch đo thời gian trôi qua. Phụ thuộc, nguồn lực và khả năng làm song song quyết định lịch; không suy ra bốn người làm xong trong một tuần chỉ từ 4 tuần-người.
3. Không. Ba cách diễn đạt vẫn truy về một dữ kiện gốc, không phải ba quan sát độc lập. Tăng C cần căn cứ về chất lượng và mức liên quan của bằng chứng, không phải số câu AI sinh ra.
4. Đầu vào ước lượng không tự có độ chính xác cao hơn nhờ phép tính thêm số lẻ. Cần xem bằng chứng, phụ thuộc, mục tiêu và điều kiện bắt buộc; nếu còn bất định thì ghi rõ việc cần xác minh.
5. Không. Đây là phép đo sự kiện xác nhận, đếm tài khoản duy nhất với đúng thứ tự và cửa sổ; không bắt buộc tap. Bút toán cấp thưởng và khả năng nhận biết trạng thái bằng trình đọc màn hình cần được kiểm tra riêng, vì sự kiện giao diện không chứng minh hai điều đó.
6. Quyền đọc nội bộ không đồng nghĩa quyền gửi sang công cụ. Tình huống chỉ cho phép mã PV và câu đã ẩn danh trong đầu vào thử AI; GD01 được giữ để kiểm tra riêng, còn thay đổi phạm vi dữ liệu cần được chấp thuận phù hợp trước.

</details>

## Checklist nghiệm thu

- [ ] Mỗi nhận định từ nghiên cứu có nguồn phù hợp; không có câu bị bịa hoặc nối danh tính trái căn cứ.
- [ ] Phân biệt rõ bằng chứng, diễn giải và giả định R, I, C, E.
- [ ] A và B dùng cùng đơn vị và có kỳ tiếp cận cần xác minh được ghi rõ.
- [ ] Đã tính lại 300 và 200 ở bảng gốc bằng công thức hiển thị được.
- [ ] Kịch bản tăng công sức chỉ đổi E của A và cho kết quả 150.
- [ ] Kịch bản giảm tin cậy chỉ đổi C của A, giữ E bằng 4 và cho kết quả 160.
- [ ] B giữ nguyên 200 trong cả ba lần so sánh.
- [ ] Không lấy trung bình các kịch bản hoặc gán xác suất khi đề chưa có.
- [ ] Nêu được ngưỡng hòa 6 tuần-người hoặc C bằng 0,5 với điều kiện tương ứng.
- [ ] Không loại yêu cầu cấp thưởng đúng và khả năng tiếp cận để tăng điểm.
- [ ] Kết luận có điều kiện, dữ liệu cần thu thêm và người chịu trách nhiệm duyệt.
- [ ] Đầu vào thử AI chỉ có mã PV và câu đã ẩn danh được phép; hồ sơ giao dịch, hoàn cảnh và bảng điểm không bị tự đưa sang công cụ.

## Tổng kết

Điểm đáng tin không nằm ở việc AI trình bày bảng đẹp hay nói chắc chắn. Nó nằm ở khả năng truy về đầu vào, tính lại từng thay đổi và giải thích giới hạn của kết luận. Trong tình huống này, thứ hạng ban đầu có thể đảo chiều; trách nhiệm của Product Manager là làm rõ giả định trước khi biến bảng điểm thành cam kết sản phẩm.

## Tài liệu tham khảo

- [Intercom: RICE, Simple prioritization for product managers](https://www.intercom.com/blog/rice-simple-prioritization-for-product-managers)
  Tra định nghĩa R/I/C/E và giới hạn dùng điểm xếp hạng. Bài học giữ đơn vị tuần-người và hệ số của tình huống, không thay bằng ví dụ tháng-người trong nguồn.
- [NIST: Artificial Intelligence Risk Management Framework, AI RMF 1.0](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf)
  Tra phần 5 về Govern, Map, Measure, Manage để xây dựng trách nhiệm kiểm tra, ghi nhận bất định và kiểm chứng đề xuất AI trước khi dùng làm căn cứ quyết định.
- [W3C WAI: Understanding WCAG 2.2, Success Criterion 4.1.3 Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html)
  Tra mục tiêu phản hồi thay đổi trạng thái cho công nghệ hỗ trợ. Đây là nguồn tham chiếu về trạng thái, không thay cho kiểm thử tiếp cận thực tế của ứng dụng và không chứng nhận A/B đã đạt.

