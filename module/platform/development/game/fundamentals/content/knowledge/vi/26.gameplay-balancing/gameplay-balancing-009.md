# Thay đổi từng giả thuyết và kiểm tra tác động liên quan

> **Trọng tâm bài học:** Kiểm tra một giả thuyết cân bằng bằng can thiệp đã khóa, mẫu số từ registry và các rào chắn được định trước, thay vì chỉ theo dõi một tỷ lệ đang tăng.
> **Nguyên tắc cốt lõi:** Giữ nguyên câu hỏi khi đọc kết quả; một lợi ích tổng hợp không tự bù được tác động bất lợi, dữ liệu chưa biết hoặc bằng chứng còn thiếu về người chơi thật.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Viết giả thuyết nêu rõ phạm vi, thay đổi, kết quả mong đợi và điều kiện bác bỏ.
2. Tách biến được can thiệp khỏi các kết quả liên quan cần quan sát.
3. Định nghĩa đơn vị phân bổ, mẫu số, cửa sổ đo và kết quả chưa biết.
4. Phân biệt kết quả chính, rào chắn trải nghiệm, chẩn đoán và lỗi chất lượng dữ liệu.
5. Đọc kết quả theo nhóm đã định trước mà không đổi mục tiêu sau khi thấy số.
6. Ghi quyết định có giới hạn và thiết kế lượt kiểm tra mới mà không âm thầm đổi bài toán.

## 1. Bối cảnh và kiến thức chuẩn bị

Tăng bán kính tương tác có thể giúp người chơi tưới cây dễ hơn, nhưng cũng khiến họ chọn nhầm chậu bên cạnh. Giảm thời gian hồi có thể tạo cảm giác linh hoạt, đồng thời làm tài nguyên cạn nhanh hơn và khiến một công cụ khác mất lý do tồn tại. Một thay đổi cân bằng tốt không chỉ làm con số được nhắm tới đi đúng hướng. Nó phải giữ được những hợp đồng khác của trải nghiệm.

Bài này xây dựng vòng làm việc: phát biểu một giả thuyết có thể bị bác bỏ, khóa thay đổi và cách đo, liệt kê tác động liên quan, kiểm toán bằng chứng, rồi chọn giữ, bỏ hoặc kiểm tra tiếp. Ví dụ xuyên suốt là **Vườn Nhỏ**, trò chơi hư cấu không bạo lực. Mọi mã người chơi và kết quả đều là dữ liệu tổng hợp. JavaScript trong bài kiểm tra giao thức phân tích, không chạy engine, không tuyển người tham gia và không chứng minh hiệu quả trên con người.

Cần biết cấu hình trò chơi có đơn vị; state gameplay khác sự kiện hiển thị; một tỷ lệ cần cả tử số lẫn mẫu số. Có thể đọc đối tượng, mảng và hàm JavaScript là đủ để chạy ví dụ.

Chương trình cố ý không tính p-value hoặc khoảng tin cậy. Các ngưỡng và quy mô fixture là hợp đồng minh họa để kiểm thử phần mềm, không phải phép tính cỡ mẫu cho nghiên cứu thật. Muốn suy luận từ một mẫu người thật ra quần thể, cần thiết kế, cỡ mẫu và phương pháp phân tích phù hợp được chọn trước.

## 2. Một giả thuyết khác với mong muốn mọi thứ tốt hơn

### 2.1. Viết sao cho có thể sai

“Cải thiện tương tác” không cho biết sửa gì hay quan sát gì. Một phiên bản thực dụng hơn:

> Với người đủ điều kiện tham gia lượt đầu của bố cục nhà kính đã khóa, tăng bán kính dùng trạm tưới từ 1.200 mm lên 1.600 mm sẽ nâng tỷ lệ hoàn thành lần tưới đầu trước 90.000 ms, trong khi mức tăng tỷ lệ lượt chọn nhầm đối tượng không vượt rào chắn đã định.

| Thành phần | Điều cần nêu |
|---|---|
| Phạm vi | Lượt đầu đối với bố cục thử; bàn phím; cùng gameplay và telemetry |
| Can thiệp | Chỉ radiusMm: 1.200 → 1.600 |
| Cơ chế dự đoán | Ít phải chỉnh vị trí trước khi trạm chấp nhận tương tác |
| Kết quả chính | Có hoàn thành tưới lần đầu trong cửa sổ hay không |
| Rủi ro | Chọn nhầm chậu, lỗi kỹ thuật, khác biệt theo mức quen thuộc |
| Bước sau | Chỉ tạo ứng viên kiểm tra mới nếu dữ liệu và rào chắn đều đạt |

Cơ chế dự đoán là một lời giải thích cần kiểm tra. Thành công tăng không tự chứng minh người chơi ít chỉnh vị trí hơn. Muốn biết điều đó, phải đo riêng, chẳng hạn số lần chỉnh vị trí trước tương tác hợp lệ.

Một kết quả chính không đồng nghĩa chỉ được nhìn một chỉ số. Vẫn phải đặt rào chắn và kiểm tra dữ liệu. Hướng dẫn chuẩn bị thử nghiệm của Microsoft nhấn mạnh giả thuyết rõ, chỉ số thích hợp và đơn vị phân bổ; bài dùng hợp đồng nhỏ tự xây dựng để thực hành. [Microsoft Research: Pre-Experiment Stage](https://www.microsoft.com/en-us/research/articles/patterns-of-trustworthy-experimentation-pre-experiment-stage/)

### 2.2. Tách dự đoán, quan sát và diễn giải

- **Dự đoán:** bán kính lớn giúp tiếp cận trạm dễ hơn.
- **Quan sát trong fixture:** tỷ lệ theo trọng số kế hoạch tăng 12,5 điểm phần trăm.
- **Diễn giải được phép:** bộ phân tích coi fixture là ứng viên cho lượt kiểm tra mới.

Không thay câu cuối bằng “đã chứng minh người chơi thích bán kính lớn”. Chưa đo sở thích, chưa có người thật, chưa tính bất định lấy mẫu.

Kết quả không đạt vẫn có giá trị: loại bỏ một nhánh, phát hiện phép đo sai hoặc chuyển câu hỏi từ bán kính sang quy tắc ưu tiên mục tiêu.

### 2.3. Giả thuyết gameplay và giả thuyết đo lường

Giả thuyết gameplay hỏi B có giúp hoàn thành tác vụ không. Giả thuyết đo lường hỏi “hoàn thành” có được ghi đúng không.

Một lượt bấm nút bị từ chối vì hết nước không phải thành công. Biểu tượng bình tưới sáng lên chưa chắc là state tưới đã commit. Hai event HUD trùng không tạo hai người tham gia. Nếu B đổi luôn lúc phát telemetry, tỷ lệ có thể tăng mà trải nghiệm không đổi.

Trước A/B có thể dùng ca A/A trong đó hai nhãn trỏ cùng cấu hình để bắt lỗi phân bổ hoặc gắn nhãn. A/A không chứng minh mọi sai lệch đã biến mất, nhưng giúp kiểm tra đường đo trước khi diễn giải một khác biệt gameplay.

## 3. Khóa can thiệp, không khóa suy nghĩ về hệ thống

### 3.1. Bảng trước và sau là hợp đồng kỹ thuật

| Trường | A | B | Được đổi? |
|---|---:|---:|---|
| radiusMm | 1.200 | 1.600 | Có |
| repeatMs | 600 | 600 | Không |
| reward | 1 | 1 | Không |
| moveMmPerSec | 2.400 | 2.400 | Không |

Còn phải khóa phiên bản gameplay, bố cục, quy tắc chọn mục tiêu, hướng dẫn, thiết bị, schema telemetry, reset state, cửa sổ đo và bộ phân tích.

Diff cấu hình chỉ xác minh phần nó nhìn thấy. Hai build có thể cùng tham số nhưng khác collider, layer hoặc asset. Trong dự án thật phải so manifest và xác nhận cấu hình đang chạy. Code dưới kiểm tra metadata được cung cấp, không chứng thực một engine từ xa thực sự chạy đúng build.

### 3.2. Ma trận tác động liên quan

Đây là các đường cần cân nhắc, không phải tác động chắc chắn xảy ra:

| Bán kính có thể chạm tới | Vì sao liên quan | Cách kiểm tra |
|---|---|---|
| Hoàn thành tác vụ | Nhiều vị trí nhân vật thành hợp lệ | Tỷ lệ hoàn thành trước hạn |
| Chọn nhầm | Vùng hợp lệ của các chậu chồng nhau | Lượt có lựa chọn nhầm theo định nghĩa đã khóa |
| Prompt/focus | Gợi ý có thể hiện sớm hoặc đổi liên tục | Test engine và quan sát thực tế |
| Camera | Cùng bán kính trông khác ở mức zoom khác | Ma trận camera được hỗ trợ |
| Tài nguyên | Tưới nhanh hơn có thể tiêu nước nhanh hơn | Luồng nước theo thời gian trong mô hình phù hợp |
| Giá trị công cụ khác | Công cụ tầm xa mất lợi thế | Ma trận lựa chọn theo tình huống |
| Đầu vào khác | Cảm ứng và bàn phím chọn mục tiêu khác nhau | Thiết kế có phân nhóm hoặc lượt thử riêng |
| Chi phí runtime | Truy vấn vùng có nhiều ứng viên hơn | Profiler trên build; không lấy thời gian script phân tích |

Bảng này giúp chọn rào chắn, xác định test engine và dành giả thuyết cho lượt sau. Nó không yêu cầu nhét mọi thứ vào một phép thử.

### 3.3. Không dùng lợi ích để tự bù rào chắn

Nếu B tăng thành công 12,5 điểm phần trăm và tăng thao tác nhầm 5 điểm, không được lấy 12,5 trừ 5 rồi gọi là có lợi. Hai tỷ lệ không cùng đơn vị giá trị.

Nếu đã chốt thao tác nhầm chỉ được tăng tối đa 2 điểm, B vi phạm. Có thể sửa ưu tiên mục tiêu rồi mở giả thuyết mới, không đổi rào chắn thành 6 sau khi thấy kết quả.

Microsoft phân biệt chỉ số dữ liệu, mục tiêu, chẩn đoán cục bộ và guardrail; đồng thời lưu ý việc xem số nhiều lần cần phương pháp phù hợp. Các ngưỡng số trong bài là lựa chọn minh họa riêng, không do nguồn đó khuyến nghị. [Microsoft Research: During-Experiment Stage](https://www.microsoft.com/en-us/research/articles/patterns-of-trustworthy-experimentation-during-experiment-stage/)

## 4. Định nghĩa phép đo trước khi có kết quả

### 4.1. Đơn vị phân bổ và đơn vị quan sát

Trong mô hình, một mã giả nhận đúng một biến thể và thực hiện một lượt tác vụ. Mỗi lượt đóng góp tối đa một thành công; nhiều lần bấm không thành nhiều đơn vị độc lập. Mở lại HUD không được phân bổ lại.

Nhóm “quay lại” nghĩa là đã chơi trò chơi trước đó nhưng **chưa thấy bố cục kiểm tra này**. Nhóm được ghi trước can thiệp, không suy từ điểm số sau thử.

Đây là tác vụ chơi đơn. Không áp dụng trực tiếp đơn vị này cho trận nhiều người nơi một người đổi tham số ảnh hưởng người khác. Phải thiết kế lại khi có ảnh hưởng chéo.

Code chỉ bắt mã trùng trong registry, không nhận diện con người. Một người có nhiều mã hoặc đổi thiết bị là vấn đề ngoài phạm vi Map của JavaScript.

### 4.2. Đồng hồ và nửa khoảng thời gian

Cửa sổ tác vụ:

\[
[t_0,\ t_0 + 90\,000\text{ ms})
\]

Trước phân bổ, điều kiện tham gia và phần chuẩn bị trung lập phải xong. Sau phân bổ, lỗi tải biến thể phải được ghi, không lặng lẽ loại đơn vị. Trong case, t0 là assignedMs, tức lúc slot tác vụ bắt đầu trên một đồng hồ chung.

Thành công tại t0 + 89.999 ms nằm trong cửa sổ. Đúng t0 + 90.000 ms không phải hoàn thành trước hạn. Terminal timeout được ghi đúng mốc hết cửa sổ.

graceMs = 5.000 chỉ để chờ log, không cho chơi thêm. finishedMs là lúc kết thúc tác vụ; receivedMs là lúc log có sẵn. Ví dụ dùng cùng miền đồng hồ. Engine/mạng nhiều đồng hồ cần hợp đồng ánh xạ riêng.

### 4.3. Registry phân bổ là nguồn mẫu số

Không dựng tập tham gia từ danh sách có event thành công; làm vậy bỏ người không hoàn thành hoặc mất log.

\[
p_{\text{dưới}} =
\frac{\text{thành công đã biết}}{\text{đơn vị đã phân bổ}}
\]

\[
p_{\text{trên}} =
\frac{\text{thành công đã biết}+\text{chưa biết}+\text{rút kết quả}}
{\text{đơn vị đã phân bổ}}
\]

Cặp cận mô tả khả năng còn mở trong registry, **không phải khoảng tin cậy thống kê**. Code không tự duyệt B khi còn kết quả chưa biết hoặc rút. Không thấy log không được biến thành thất bại chắc chắn, cũng không được bỏ hàng để tỷ lệ đẹp hơn.

### 4.4. Terminal outcome không được trộn nghĩa

| Nhãn | Điều đã biết | Cách dùng trong mô hình |
|---|---|---|
| success | State tưới xác nhận trong cửa sổ | Một thành công |
| timeout | Hết cửa sổ mà chưa xong | Không hoàn thành tác vụ này |
| technical | Lỗi kỹ thuật kết thúc lượt | Giữ trong mẫu số; báo riêng |
| stopped | Đơn vị dừng và lượt chấm dứt | Không hoàn thành lượt này; không suy thiếu kỹ năng |
| withdrawn | Không dùng kết quả tác vụ | Tombstone tổng hợp; chặn quyết định tự động |
| Không có hàng | Chưa xác minh terminal | missing, không giả thành timeout |

Chỉ dùng stopped nếu phạm vi đồng ý cho phép giữ trạng thái dừng tối thiểu. Rút kết quả phải theo nhánh riêng, không đổi nhãn để giữ thành tích. Người tham gia không phải chịu tiếp cho đủ mẫu.

Toàn bộ mã ở đây hư cấu. Mô hình không triển khai quản lý đồng ý hay xóa dữ liệu thật. Tombstone không phải quyền giữ định danh sau yêu cầu xóa; khi làm thật phải có quy trình dữ liệu tối thiểu được người phụ trách phê duyệt.

### 4.5. Rào chắn cũng có dữ liệu chưa biết

accidental là Boolean: lượt có ít nhất một thao tác nhầm theo định nghĩa khóa trước. Không mặc định mọi click bị engine từ chối là nhầm; đó có thể là hành vi khám phá hợp lý.

false cần có bằng chứng phù hợp; null nghĩa là không biết. Nếu outcome chính đầy đủ nhưng log rào chắn thiếu, quyết định vẫn phải giữ lại. Trong fixture, tác giả gán giá trị để test chương trình; chưa có người nào xác nhận nhầm thật.

## 5. Phân nhóm, phân bổ và thứ tự thử

### 5.1. Chọn nhóm trước can thiệp

Hai nhóm là new và returning. Không chia “giỏi” bằng điểm sau khi nhận A/B rồi phân tích như thuộc tính ban đầu; chính biến thể có thể đổi ai lọt vào nhóm.

Mỗi nhóm có 20 A, 20 B. Code trộn túi nhãn bằng PRNG có seed, rồi đóng băng registry trước khi gắn kết quả. Đây là bộ phân bổ tổng hợp, không có bảo mật, không chống đoán và không chứng minh chất lượng ngẫu nhiên thống kê.

Fixture gán số thành công theo từng ô, không mô phỏng phản ứng tiềm năng của từng người. Việc đổi seed phân bổ mà kết quả vẫn giống nhau là test giao thức, không là bằng chứng con người không nhạy với seed.

NIST mô tả block như cách so sánh mức can thiệp trong các nhóm kiểm soát một nguồn biến thiên quan trọng. Bài chặn theo độ quen để không thay hỗn hợp người mới/quay lại cùng lúc với tham số. [NIST: Randomized block designs](https://www.itl.nist.gov/div898/handbook/pri/section3/pri332.htm)

### 5.2. A rồi B trên cùng người chưa chắc công bằng hơn

Lần sau người chơi đã biết trạm ở đâu. Reset save không xóa kiến thức đó. Thiết kế trong cùng người cần tác vụ tương đương, cân đối thứ tự, ghi điều kiện và phân tích cặp hợp lệ; không mặc định hai lần cùng bố cục là độc lập.

Case chính dùng mỗi đơn vị một biến thể, một lượt bố cục. Đổi camera hoặc cảm ứng là phạm vi mới, không âm thầm gộp vào sau.

### 5.3. Đủ quota không chứng nhận không sai lệch

Code kiểm tra đúng 20 đơn vị mỗi ô. Đây là ràng buộc registry hữu hạn, **không phải kiểm định Sample Ratio Mismatch cho traffic tự nhiên**.

Vẫn cần hỏi: ai đủ điều kiện mà không vào registry; B có lỗi trước khi được ghi không; outcome có nối đúng assignment không; reconnect có đổi arm không; nhãn có sai không; log có mất khác nhau giữa nhánh không.

Microsoft lưu ý thay đổi telemetry và mất cân đối ngay ở đơn vị đo có thể làm tỷ lệ khó diễn giải, dù tổng người trông ổn. [Microsoft Research: Post-Experiment Stage](https://www.microsoft.com/en-us/research/articles/patterns-of-trustworthy-experimentation-post-experiment-stage/)

## 6. Sản phẩm mẫu: một lần đổi bán kính, nhiều điều kiện phải giữ

**Đầu vào:** một kế hoạch radius-h1-r1 đã khóa, registry 80 đơn vị hư cấu và terminal/rào chắn nối đúng từng assignment theo các bảng dưới đây. **Đầu ra bàn giao:** khối JavaScript hoàn chỉnh ở mục 7, bản JSON tái lập và biên bản quyết định nêu cả chênh lệch chính, rào chắn lẫn giới hạn bằng chứng; không chỉ một dòng “B thắng”. Kịch bản đi hết từ diff bị từ chối đến báo cáo đủ dữ liệu, rồi kiểm tra lại các nhánh mất log, nhầm tăng và lỗi kỹ thuật.

### 6.1. Thẻ kế hoạch

| Thuộc tính | Giá trị minh họa |
|---|---|
| Mã | radius-h1-r1 |
| A/B | Chỉ radiusMm: 1.200 / 1.600 |
| Context | garden-code-1, fork-3, keyboard-1, telemetry-2 |
| Quy mô | 20 đơn vị mỗi nhánh mỗi nhóm; tổng 80 |
| Kết quả chính | Thành công trong nửa khoảng 90.000 ms |
| Trọng số mục tiêu | 50% mới, 50% quay lại; không phải traffic thực |
| Tăng tối thiểu | 5 điểm phần trăm |
| Rào chắn nhầm | B không cao hơn A quá 2 điểm phần trăm |
| Rào chắn kỹ thuật | Mỗi nhánh không quá 5% theo trọng số kế hoạch |
| Rào chắn nhóm | Không nhóm nào giảm quá 5 điểm phần trăm |
| Chưa biết | Không tự duyệt nếu outcome hoặc rào chắn thiếu |
| Kết luận | Sau deadline cuối + grace đã định |
| Nếu đạt | CANDIDATE_FOR_NEW_TEST, không tự phát hành |

20/ô làm test ngắn. Với 40 đơn vị/nhánh, thêm một lượt nhầm đã là 2,5 điểm phần trăm, thô hơn rào chắn 2 điểm. Không thấy chênh không chứng minh chênh thật chắc chắn nhỏ hơn 2 điểm. Độ bất định và cỡ mẫu thật chưa được giải quyết.

### 6.2. Dữ liệu tổng hợp có chủ đích

| Nhóm | Thành công A | Thành công B | B − A |
|---|---:|---:|---:|
| Mới | 8/20 = 40% | 11/20 = 55% | +15 điểm phần trăm |
| Quay lại | 16/20 = 80% | 18/20 = 90% | +10 điểm phần trăm |

\[
p_A = 0{,}5(0{,}40)+0{,}5(0{,}80)=0{,}60
\]

\[
p_B = 0{,}5(0{,}55)+0{,}5(0{,}90)=0{,}725,\quad
\Delta = 12{,}5\text{ điểm phần trăm}
\]

Mỗi ô có một lượt accidental = true, nên hai nhánh cùng 5%, chênh 0. Ban đầu không có lỗi kỹ thuật hay dữ liệu thiếu.

Mất một outcome phải cho INCONCLUSIVE_DATA, dù phần còn lại đẹp. Thêm hai lượt nhầm B phải cho REJECT_GUARDRAIL. Chuyển ba terminal B sang technical phải cho HOLD_TECHNICAL.

### 6.3. Lý do chọn thiết kế

1. Một trường đổi để bắt thay đổi lén repeatMs trước khi xem số.
2. Registry riêng để mất log không làm mẫu số tự co.
3. Trọng số khóa trước để không chọn hỗn hợp có lợi sau thử.
4. Rào chắn riêng để thành công không tự bù thao tác nhầm.
5. Ứng viên thay vì ship để phép tính không thay engine/người chơi.
6. Hàm phân tích thuần để chạy lại báo cáo không đổi state hay phát thưởng.

### 6.4. Luồng kiểm toán

```mermaid
flowchart TD
  H["Giả thuyết và tác động liên quan"] --> P["Khóa cấu hình, dân số, phép đo và ngưỡng"]
  P --> V{"Đúng một thay đổi đã công bố?"}
  V -- "Không" --> X["Dừng: sửa kế hoạch hoặc build"]
  V -- "Có" --> A["Phân bổ và giữ registry độc lập outcome"]
  A --> E["Thu terminal, cấu hình thực và rào chắn"]
  E --> Q{"Đủ hạn và dữ liệu dùng được?"}
  Q -- "Chưa đủ hạn" --> W["WAIT"]
  Q -- "Thiếu hoặc rút kết quả" --> U["Chưa kết luận, không đổi mẫu số"]
  Q -- "Đủ" --> G{"Lỗi kỹ thuật hoặc rào chắn vi phạm?"}
  G -- "Có" --> R["Giữ B lại và điều tra"]
  G -- "Không" --> D{"Đủ mức cải thiện đã định?"}
  D -- "Không" --> K["Giữ A; ghi điều học được"]
  D -- "Có" --> N["Ứng viên cho một lượt kiểm tra mới"]
  N --> H
  R --> H
  K --> H
```

## 7. Ví dụ chạy được: kiểm toán kế hoạch và kết quả tổng hợp

### 7.1. Cách chạy và phạm vi

Lưu toàn bộ khối JavaScript sau thành một tệp riêng do bạn tạo, chẳng hạn experiment-audit.js, rồi chạy bằng Node.js hiện đại. Bài đã chạy khối mã trên Node.js 24.24.0. Mã dùng các chức năng JavaScript thông thường, không cài gói, không kết nối mạng và không đọc dữ liệu từ tài khoản nào.

Chương trình:

- Từ chối cấu hình đổi nhiều trường hoặc sai đơn vị số nguyên.
- Tạo registry cân bằng theo nhóm bằng PRNG có seed.
- Giữ cấu hình và registry bất biến trong mô hình.
- Kiểm tra nhãn, context, cấu hình, thời gian và terminal outcome.
- Khử bản sao giống hệt; từ chối hai kết quả khác nhau cho cùng đơn vị.
- Giữ mẫu số từ registry và báo trường hợp chưa biết.
- Dùng trọng số đã khóa để tính kết quả và quyết định minh họa.
- Tự kiểm thử cả đường thành công và đường từ chối.

Không có kiểm định suy luận. Không có hệ thống thu thập dữ liệu thật. Các chuỗi context là nhãn để đối chiếu trong mô hình, không phải chứng thực build. Chương trình coi plan do makePlan tạo ra là đầu vào tin cậy; nó không phải API công khai chịu mọi dữ liệu tùy ý.

### 7.2. Mã nguồn hoàn chỉnh

```js
"use strict";

let checks = 0;
function check(ok, message = "assertion") {
  checks++;
  if (!ok) throw new Error(message);
}
function throws(fn, part) {
  let error;
  try { fn(); } catch (e) { error = e; }
  check(error instanceof Error && error.message.includes(part),
        "expected rejection: " + part);
}
const clone = x => JSON.parse(JSON.stringify(x));
function freeze(x) {
  if (x && typeof x === "object") {
    Object.values(x).forEach(freeze);
    Object.freeze(x);
  }
  return x;
}
function exactKeys(x, keys, label) {
  check(x && typeof x === "object" && !Array.isArray(x), label);
  check(JSON.stringify(Object.keys(x).sort()) ===
        JSON.stringify([...keys].sort()), label + " keys");
}
function integer(x, min, max, label) {
  check(Number.isSafeInteger(x) && x >= min && x <= max, label);
}
function stable(x) {
  if (x === null || typeof x !== "object") return JSON.stringify(x);
  if (Array.isArray(x)) return "[" + x.map(stable).join(",") + "]";
  return "{" + Object.keys(x).sort()
    .map(k => JSON.stringify(k) + ":" + stable(x[k])).join(",") + "}";
}
function rng(seed) {
  let state = seed >>> 0;
  check(state !== 0, "nonzero seed");
  return () => {
    state ^= state << 13;
    state ^= state >>> 17;
    state ^= state << 5;
    return (state >>> 0) / 4294967296;
  };
}
function shuffle(items, seed) {
  const out = [...items], next = rng(seed);
  for (let i = out.length - 1; i > 0; i--) {
    const j = Math.floor(next() * (i + 1));
    [out[i], out[j]] = [out[j], out[i]];
  }
  return out;
}

const STRATA = ["new", "returning"], ARMS = ["A", "B"];
const configA = { radiusMm: 1200, repeatMs: 600,
                  reward: 1, moveMmPerSec: 2400 };
const configB = { ...configA, radiusMm: 1600 };
function validateConfig(c) {
  exactKeys(c, ["radiusMm", "repeatMs", "reward", "moveMmPerSec"], "config");
  integer(c.radiusMm, 1, 10000, "radiusMm");
  integer(c.repeatMs, 1, 10000, "repeatMs");
  integer(c.reward, 0, 100, "reward");
  integer(c.moveMmPerSec, 1, 20000, "moveMmPerSec");
}
function makePlan(a, b) {
  validateConfig(a); validateConfig(b);
  const changed = Object.keys(a).filter(k => a[k] !== b[k]);
  check(changed.length === 1 && changed[0] === "radiusMm",
        "one intended parameter");
  check(a.radiusMm === 1200 && b.radiusMm === 1600, "declared levels");
  return freeze({
    id: "radius-h1-r1",
    context: "garden-code-1|fork-3|keyboard-1|telemetry-2",
    a: clone(a), b: clone(b),
    windowMs: 90000, graceMs: 5000, perCell: 20,
    weights: { new: 0.5, returning: 0.5 },
    minGain: 0.05, maxAccidentalDelta: 0.02,
    maxTechnicalRate: 0.05, minStratumDelta: -0.05
  });
}
const plan = makePlan(configA, configB);

function makeRoster(p, seed = 731) {
  integer(seed, 1, 0xffffffff, "seed");
  const records = [];
  for (const [si, stratum] of STRATA.entries()) {
    const arms = shuffle([
      ...Array(p.perCell).fill("A"),
      ...Array(p.perCell).fill("B")
    ], (seed ^ ((si + 1) * 0x9e3779b9)) >>> 0);
    arms.forEach((arm, i) => records.push({
      id: stratum + ":" + String(i).padStart(2, "0"),
      stratum, arm, assignedMs: 100000 + i * 1000
    }));
  }
  return freeze(records);
}
const roster = makeRoster(plan);
const radius = (p, arm) => arm === "A" ? p.a.radiusMm : p.b.radiusMm;
function makeRow(p, person, outcome, accidental = false) {
  const duration = outcome === "timeout" ? p.windowMs
                   : outcome === "success" ? 30000 : 10000;
  return {
    id: person.id, arm: person.arm, stratum: person.stratum,
    planId: p.id, context: p.context,
    radiusMm: radius(p, person.arm), outcome, accidental,
    finishedMs: person.assignedMs + duration,
    receivedMs: person.assignedMs + duration + 100
  };
}
const finishAt = (p, people) =>
  Math.max(...people.map(x => x.assignedMs)) + p.windowMs + p.graceMs;

function analyze(p, people, rawRows, nowMs) {
  integer(nowMs, 0, Number.MAX_SAFE_INTEGER, "nowMs");
  const registered = new Map();
  const cells = Object.fromEntries(STRATA.map(s => [
    s, Object.fromEntries(ARMS.map(a => [a, {
      assigned: 0, success: 0, timeout: 0, technical: 0,
      stopped: 0, withdrawn: 0, missing: 0,
      accidental: 0, guardUnknown: 0
    }]))
  ]));
  for (const person of people) {
    exactKeys(person, ["id", "stratum", "arm", "assignedMs"], "roster");
    check(typeof person.id === "string" && person.id.length > 0, "person id");
    check(!registered.has(person.id), "duplicate roster");
    check(STRATA.includes(person.stratum) && ARMS.includes(person.arm),
          "assignment");
    integer(person.assignedMs, 0, Number.MAX_SAFE_INTEGER - 1000000,
            "assignedMs");
    registered.set(person.id, person);
    cells[person.stratum][person.arm].assigned++;
  }
  for (const s of STRATA) for (const a of ARMS) {
    check(cells[s][a].assigned === p.perCell, "planned cell size");
  }
  const received = new Map();
  let duplicateRows = 0;
  for (const r of rawRows) {
    check(r && typeof r === "object" && !Array.isArray(r), "row");
    check(registered.has(r.id), "unregistered id");
    const person = registered.get(r.id);
    if (r.outcome === "withdrawn") {
      // A synthetic tombstone only: no task result or reasons retained here.
      exactKeys(r, ["id", "outcome"], "withdrawal");
    } else {
      exactKeys(r, ["id", "arm", "stratum", "planId", "context", "radiusMm",
                   "outcome", "accidental", "finishedMs", "receivedMs"], "row");
      check(r.arm === person.arm && r.stratum === person.stratum,
            "assignment mismatch");
      check(r.planId === p.id && r.context === p.context, "context mismatch");
      check(r.radiusMm === radius(p, r.arm), "actual config mismatch");
      check(["success", "timeout", "technical", "stopped"].includes(r.outcome),
            "terminal outcome");
      check(r.accidental === null || typeof r.accidental === "boolean",
            "accidental type");
      const deadline = person.assignedMs + p.windowMs;
      integer(r.finishedMs, person.assignedMs, deadline, "finishedMs");
      integer(r.receivedMs, r.finishedMs, deadline + p.graceMs, "receivedMs");
      check(r.receivedMs <= nowMs, "future receipt");
      if (r.outcome === "success") check(r.finishedMs < deadline,
                                        "success at deadline");
      if (r.outcome === "timeout") check(r.finishedMs === deadline,
                                        "timeout before deadline");
    }
    const prior = received.get(r.id);
    if (prior) {
      check(stable(prior) === stable(r), "conflicting duplicate");
      duplicateRows++;
    } else received.set(r.id, clone(r));
  }
  for (const person of people) {
    const cell = cells[person.stratum][person.arm];
    const row = received.get(person.id);
    if (!row) { cell.missing++; cell.guardUnknown++; continue; }
    cell[row.outcome]++;
    if (row.outcome === "withdrawn" || row.accidental === null) {
      cell.guardUnknown++;
    } else if (row.accidental) cell.accidental++;
  }
  const weighted = {};
  for (const arm of ARMS) {
    weighted[arm] = { successLow: 0, successHigh: 0,
                      accidentalLow: 0, accidentalHigh: 0, technical: 0 };
    for (const s of STRATA) {
      const c = cells[s][arm], w = p.weights[s], n = c.assigned;
      weighted[arm].successLow += w * c.success / n;
      weighted[arm].successHigh +=
        w * (c.success + c.missing + c.withdrawn) / n;
      weighted[arm].accidentalLow += w * c.accidental / n;
      weighted[arm].accidentalHigh +=
        w * (c.accidental + c.guardUnknown) / n;
      weighted[arm].technical += w * c.technical / n;
    }
  }
  const unknown = STRATA.some(s => ARMS.some(a => {
    const c = cells[s][a];
    return c.missing > 0 || c.withdrawn > 0 || c.guardUnknown > 0;
  }));
  const gain = weighted.B.successLow - weighted.A.successLow;
  const accidentalDelta = weighted.B.accidentalLow - weighted.A.accidentalLow;
  const eps = 1e-12;
  let decision;
  if (nowMs < finishAt(p, people)) decision = "WAIT";
  else if (unknown) decision = "INCONCLUSIVE_DATA";
  else if (ARMS.some(a => weighted[a].technical > p.maxTechnicalRate + eps)) {
    decision = "HOLD_TECHNICAL";
  } else if (accidentalDelta > p.maxAccidentalDelta + eps) {
    decision = "REJECT_GUARDRAIL";
  } else if (STRATA.some(s =>
    (cells[s].B.success - cells[s].A.success) / p.perCell <
      p.minStratumDelta - eps)) {
    decision = "REJECT_STRATUM";
  } else if (gain < p.minGain - eps) decision = "KEEP_A";
  else decision = "CANDIDATE_FOR_NEW_TEST";
  return { cells, weighted, gain, accidentalDelta, unknown,
           duplicateRows, decision };
}

// Synthetic results: not produced by a game engine or real participants.
function fixture(p, people) {
  const successes = { new: { A: 8, B: 11 }, returning: { A: 16, B: 18 } };
  const used = { new: { A: 0, B: 0 }, returning: { A: 0, B: 0 } };
  return people.map(person => {
    const index = used[person.stratum][person.arm]++;
    return makeRow(p, person,
      index < successes[person.stratum][person.arm] ? "success" : "timeout",
      index === 0);
  });
}
const rows = fixture(plan, roster), end = finishAt(plan, roster);
const before = stable({ plan, roster, rows });
const report = analyze(plan, roster, rows, end);
check(report.decision === "CANDIDATE_FOR_NEW_TEST");
check(Math.abs(report.gain - 0.125) < 1e-12);
check(Math.abs(report.weighted.A.successLow - 0.6) < 1e-12);
check(Math.abs(report.weighted.B.successLow - 0.725) < 1e-12);
check(report.accidentalDelta === 0 && !report.unknown);
check(stable({ plan, roster, rows }) === before, "pure analysis");

const duplicated = analyze(plan, roster, [...rows, clone(rows[0])], end);
check(duplicated.duplicateRows === 1);
check(duplicated.weighted.B.successLow === report.weighted.B.successLow);
const missing = rows.slice(1);
check(analyze(plan, roster, missing, end).decision === "INCONCLUSIVE_DATA");
check(analyze(plan, roster, [], end - 1).decision === "WAIT");

const withdrawn = clone(rows);
withdrawn[0] = { id: withdrawn[0].id, outcome: "withdrawn" };
check(analyze(plan, roster, withdrawn, end).decision === "INCONCLUSIVE_DATA");
const unknownGuard = clone(rows);
unknownGuard[0].accidental = null;
check(analyze(plan, roster, unknownGuard, end).decision === "INCONCLUSIVE_DATA");

const risky = clone(rows);
let added = 0;
for (const r of risky) {
  if (r.arm === "B" && !r.accidental && added < 2) {
    r.accidental = true; added++;
  }
}
check(analyze(plan, roster, risky, end).decision === "REJECT_GUARDRAIL");
const broken = clone(rows);
let faults = 0;
for (let i = 0; i < broken.length && faults < 3; i++) {
  if (broken[i].arm === "B") {
    broken[i] = makeRow(plan, roster[i], "technical");
    faults++;
  }
}
check(analyze(plan, roster, broken, end).decision === "HOLD_TECHNICAL");

throws(() => makePlan(configA, { ...configB, repeatMs: 500 }),
       "one intended parameter");
throws(() => makePlan(configA, { ...configB, radiusMm: NaN }), "radiusMm");
throws(() => makePlan(configA, { ...configB, hidden: 1 }), "config keys");
throws(() => { plan.minGain = 0; }, "read only");
throws(() => analyze(plan, [...roster, roster[0]], rows, end), "duplicate roster");
throws(() => analyze(plan, roster.slice(1), rows, end), "planned cell size");
const wrong = (key, value) => {
  const x = clone(rows); x[0][key] = value; return x;
};
throws(() => analyze(plan, roster, wrong("arm", rows[0].arm === "A" ? "B" : "A"),
                     end), "assignment mismatch");
throws(() => analyze(plan, roster, wrong("context", "other"), end), "context");
throws(() => analyze(plan, roster, wrong("radiusMm", 1500), end), "actual config");
throws(() => analyze(plan, roster, wrong("id", "unknown"), end), "unregistered");
throws(() => analyze(plan, roster, wrong("accidental", 1), end), "accidental type");
const conflict = clone(rows[0]); conflict.accidental = !conflict.accidental;
throws(() => analyze(plan, roster, [...rows, conflict], end), "conflicting");
const successPerson = roster.find(x =>
  rows.find(r => r.id === x.id).outcome === "success");
const exactDeadline = makeRow(plan, successPerson, "success");
exactDeadline.finishedMs = successPerson.assignedMs + plan.windowMs;
exactDeadline.receivedMs = exactDeadline.finishedMs;
throws(() => analyze(plan, roster, rows.map(r =>
  r.id === exactDeadline.id ? exactDeadline : r), end), "success at deadline");
const late = clone(rows);
late[0].receivedMs = roster[0].assignedMs + plan.windowMs + plan.graceMs + 1;
throws(() => analyze(plan, roster, late, end + 1), "receivedMs");

for (let seed = 1; seed <= 40; seed++) {
  const r = makeRoster(plan, seed), data = fixture(plan, r);
  const rep = analyze(plan, r, data, finishAt(plan, r));
  check(rep.decision === report.decision, "assignment fixture");
  check(Math.abs(rep.gain - 0.125) < 1e-12);
  const shuffled = analyze(plan, [...r].reverse(),
    shuffle(data, seed + 100), finishAt(plan, r));
  check(stable(shuffled.cells) === stable(rep.cells), "order independence");
}
const simpson = {
  A: { newcomer: 8 / 20, returning: 90 / 100,
       pooled: 98 / 120, commonMix: (8 / 20 + 90 / 100) / 2 },
  B: { newcomer: 45 / 100, returning: 19 / 20,
       pooled: 64 / 120, commonMix: (45 / 100 + 19 / 20) / 2 }
};
check(simpson.B.newcomer > simpson.A.newcomer);
check(simpson.B.returning > simpson.A.returning);
check(simpson.B.pooled < simpson.A.pooled);
check(Math.abs(simpson.A.commonMix - 0.65) < 1e-12);
check(Math.abs(simpson.B.commonMix - 0.70) < 1e-12);

console.log(JSON.stringify({
  assigned: roster.length,
  successA: report.weighted.A.successLow,
  successB: report.weighted.B.successLow,
  gainPercentagePoints: Number((report.gain * 100).toFixed(3)),
  accidentalDeltaPercentagePoints: report.accidentalDelta * 100,
  decision: report.decision,
  missingDecision: analyze(plan, roster, missing, end).decision,
  guardDecision: analyze(plan, roster, risky, end).decision,
  technicalDecision: analyze(plan, roster, broken, end).decision,
  simpsonCommonMix: { A: simpson.A.commonMix, B: simpson.B.commonMix },
  checks
}, null, 2));
```

### 7.3. Kết quả mong đợi và cách đọc

Bản chạy đã kiểm tra cho kết quả:

```json
{
  "assigned": 80,
  "successA": 0.6000000000000001,
  "successB": 0.7250000000000001,
  "gainPercentagePoints": 12.5,
  "accidentalDeltaPercentagePoints": 0,
  "decision": "CANDIDATE_FOR_NEW_TEST",
  "missingDecision": "INCONCLUSIVE_DATA",
  "guardDecision": "REJECT_GUARDRAIL",
  "technicalDecision": "HOLD_TECHNICAL",
  "simpsonCommonMix": {
    "A": 0.65,
    "B": 0.7
  },
  "checks": 144017
}
```

Các chữ số dư như 0.6000000000000001 là biểu diễn số thực nhị phân. Khi hiển thị, định dạng thành 60,0%; không sửa tử số hoặc ngưỡng để che sai số. Code dùng epsilon rất nhỏ cho so sánh ngưỡng số thực; epsilon không phải dung sai gameplay hay ý nghĩa thống kê.

144.017 checks gồm rất nhiều kiểm tra cấu trúc lặp lại qua các lượt phân tích. Không có 144.017 người chơi, không có 144.017 thử nghiệm độc lập. Các vòng lặp đổi seed chỉ thử tính bất biến của giao thức với fixture đếm đã chủ đích dựng.

Hai mươi kiểm tra bài tập độc lập đã được chạy thêm trong quá trình soạn để đối chiếu các đáp án số dưới đây. Chúng không nằm trong khối mã chính và không phải bằng chứng gameplay.

### 7.4. Vì sao bản sao giống hệt khác một kết quả mâu thuẫn?

Nếu cùng hàng được phát lại nguyên vẹn, bộ phân tích tính đúng một lần. Nếu cùng mã nhận hai giá trị khác nhau, nó dừng thay vì chọn hàng đến sau hoặc hàng có lợi hơn.

Trong hệ thống thật, một gói phát lại có thể mang thời gian vận chuyển mới. Collector phải giữ định danh outcome và quy tắc chuẩn hóa trước khi gửi vào bộ phân tích. Mô hình ở đây yêu cầu hàng phát lại giống nhau về nội dung, kể cả mốc receivedMs đã lưu lần đầu; không tự giải quyết một luồng cập nhật outcome tùy ý.

Đừng dùng “last write wins” để chữa mâu thuẫn giữa success và timeout. Cần tìm nguyên nhân: clock sai, hai attempt dùng cùng mã, finish sau hạn hay cùng một client phát hai terminal. Sửa dữ liệu thật phải có dấu vết và phiên bản báo cáo, không ghi đè im lặng.

### 7.5. Các đường lỗi được cố ý kiểm tra

| Ca | Điều bị bảo vệ |
|---|---|
| Đổi cả radiusMm và repeatMs | Kết quả không còn quy được cho can thiệp đã công bố |
| B gửi nhãn A hoặc radius khác | Không trộn cấu hình thực với nhãn mong đợi |
| Mã không có trong registry | Không bổ sung thành công ngoài mẫu số |
| Success đúng deadline | Không âm thầm nới cửa sổ |
| Log đến sau grace | Không chấp nhận lén một lần chốt dữ liệu khác |
| Mất một terminal | Không coi vắng log là thất bại hoặc bỏ khỏi mẫu |
| Guardrail null | Không biến không biết thành không có lỗi |
| Replay nguyên hàng | Không nhân đôi số đếm |
| Replay mâu thuẫn | Không chọn kết quả thuận tiện |
| Đảo thứ tự registry/log | Kết quả không phụ thuộc thứ tự duyệt |

Lỗi schema hoặc metadata làm hàm ném lỗi, tức báo cáo không hợp lệ. INCONCLUSIVE_DATA dành cho đầu vào hợp lệ nhưng bằng chứng chưa đủ. Hai tình huống này đều không cho phép kết luận B tốt hơn, nhưng cách sửa khác nhau.

Nếu log đến muộn, giữ bằng chứng trong kênh chẩn đoán phù hợp rồi lập lại báo cáo có phiên bản theo kế hoạch xử lý đã công bố. Đoạn mã không triển khai kho log muộn. Nó từ chối việc nhét log ngoài hạn vào cùng một báo cáo mà không nói gì.

### 7.6. Những gì mô hình chưa làm

- Không xác minh manifest, collider, camera hoặc input thực sự được nạp.
- Không đo độ trễ, FPS, chọn nhầm thật, học cơ chế hoặc mức hài lòng.
- Không tính cỡ mẫu, xác suất sai kết luận hay khoảng bất định lấy mẫu.
- Không kiểm tra chất lượng PRNG hoặc chống đoán phân bổ.
- Không giải quyết định danh người thật, quản lý đồng ý hoặc lưu dữ liệu bền.
- Không suy nhân quả từ các kết quả do tác giả gán.
- Không cho phép plan thay đổi tùy ý ở giữa lần chạy.
- Không thay thế kiểm thử trên thiết bị, phiên bản engine và nhóm người dùng thực tế.

Một bộ phân tích đúng không cứu được một tác vụ sai, một build sai hoặc một định nghĩa thành công không liên quan trải nghiệm.

## 8. Đọc kết quả mà không đổi câu hỏi

### 8.1. Chênh lệch và mức cải thiện tương đối

Từ 60% lên 72,5% là:

- **+12,5 điểm phần trăm:** 72,5 − 60.
- **Khoảng +20,83% tương đối:** 12,5 / 60.

Nếu kế hoạch yêu cầu +5 điểm phần trăm, so với 12,5, không so với 20,83. Ghi đủ tử số và mẫu số trước khi dùng phần trăm trong hội thoại.

Với nhóm returning, 16/20 lên 18/20 là +10 điểm phần trăm nhưng chỉ có hai thành công khác biệt trong fixture. Tỷ lệ đẹp không tự nói độ chắc chắn của suy luận.

### 8.2. Không chỉ báo thời gian của người đã hoàn thành

Giả sử A có 24/40 thành công, B có 29/40. Nếu chỉ lấy trung bình thời gian 24 người và 29 người đó, đang so hai tập được chọn bởi outcome. B có thể giúp thêm người chậm hoàn thành, khiến trung bình có điều kiện dài hơn mà không phải trải nghiệm kém hơn.

Hãy báo tỷ lệ hoàn thành và cách xử lý thời gian chưa hoàn thành theo kế hoạch. Có thể dùng phân tích thời gian tới sự kiện thích hợp nếu mục tiêu cần; đừng tự gán tất cả người thiếu log thành 90 giây rồi tính trung bình như thời gian thật.

Trong bài này, kết quả chính là Boolean trước hạn. Không có báo cáo tốc độ hoàn thành có điều kiện để tránh thêm một câu hỏi chưa thiết kế.

### 8.3. Khác hỗn hợp có thể đảo dấu kết quả gộp

Xét **một ví dụ tổng hợp khác**, không phải dữ liệu 80 đơn vị ở case chính:

| Mức quen thuộc | A | B |
|---|---:|---:|
| Mới | 8/20 = 40% | 45/100 = 45% |
| Quay lại | 90/100 = 90% | 19/20 = 95% |
| Gộp theo mẫu quan sát | 98/120 ≈ 81,67% | 64/120 ≈ 53,33% |

B cao hơn 5 điểm phần trăm trong mỗi nhóm, nhưng số gộp thấp hơn vì B có nhiều người mới, A có nhiều người quay lại. Tổng mỗi nhánh đều bằng 120 vẫn không loại được vấn đề.

Một hỗn hợp minh họa cố định 50/50 cho:

\[
p_A^*=0{,}5(0{,}40)+0{,}5(0{,}90)=0{,}65
\]

\[
p_B^*=0{,}5(0{,}45)+0{,}5(0{,}95)=0{,}70
\]

Không gọi 50/50 là traffic production nếu chưa có cơ sở. Không kết luận nhân quả từ bảng. Bảng chỉ chứng minh hai cách tổng hợp có thể trả lời hai câu hỏi khác nhau.

Code chính chỉ kiểm tra phép tính này ở một biến riêng. Không được đưa bảng vào analyze với registry 20/ô rồi giả là cùng kế hoạch. Nếu chuyển sang cỡ ô khác, cần phiên bản kế hoạch và bộ phân tích phù hợp, không sửa quota sau khi thấy outcome.

### 8.4. Tách kết luận theo nhóm khỏi việc săn nhóm thắng

Các nhóm cần quyết định nên định nghĩa trước dựa trên lý do gameplay: kinh nghiệm trước, thiết bị, chế độ hoặc điều kiện tiếp cận. Tìm hàng chục lát cắt sau thử rồi chỉ chọn nhóm có lợi là một câu hỏi thăm dò mới.

Nếu phát hiện nhóm cảm ứng có vấn đề, hãy ghi đó là phát hiện thăm dò, sửa phạm vi kiểm tra và xác nhận trên dữ liệu mới. Không dùng một phát hiện sau thử để thay rào chắn ban đầu.

“Không thấy khác biệt” trong một ô nhỏ không chứng minh hai nhóm tương đương. Cũng không coi một quan sát xấu riêng lẻ là bằng chứng mọi người trong nhóm đó sẽ gặp lỗi.

## 9. Một thay đổi tại một thời điểm không loại bỏ tương tác

### 9.1. Một giả thuyết có thể kiểm tra nhiều hậu quả

Lượt hiện tại chỉ can thiệp radiusMm nhưng nhìn thành công, thao tác nhầm và lỗi kỹ thuật. Đây không phải ba tham số bị đổi. Chúng là ba kết quả có thể chịu ảnh hưởng của một can thiệp.

Nếu đổi cả radiusMm và repeatMs, có hai lựa chọn trung thực:

1. Xem đó là gói thay đổi và chỉ kết luận về cả gói.
2. Thiết kế các điều kiện riêng để tách đóng góp hoặc tương tác.

Không gọi gói hai thay đổi là thử riêng bán kính.

### 9.2. Khi hiệu ứng phụ thuộc tham số khác

Một bảng tổng hợp độc lập:

| Mật độ đối tượng | Radius 1.200 mm | Radius 1.600 mm | Hiệu ứng tăng radius |
|---|---:|---:|---:|
| Thưa | 40% | 55% | +15 điểm phần trăm |
| Dày | 80% | 75% | −5 điểm phần trăm |

Sự khác biệt giữa hai hiệu ứng là −20 điểm phần trăm. Một giá trị radius có thể tốt ở bố cục thưa và kém ở bố cục dày. Bảng không suy rằng mật độ dày tự gây tỷ lệ cơ sở cao; các số chỉ là fixture để minh họa sự phụ thuộc.

NIST chỉ ra rằng cách lần lượt đổi một yếu tố không quan sát được tương tác một cách đầy đủ. Vì thế chuỗi thử đơn biến không bảo đảm tìm tối ưu toàn cục. [NIST: One variable at a time](https://www.itl.nist.gov/div898/handbook/pri/section2/pri212.htm)

### 9.3. Cách mở lượt sau

Nếu mật độ là nghi vấn có lý do:

- Định nghĩa rõ mật độ hoặc bố cục, thay vì gán nhãn “dễ/khó” mơ hồ.
- Chọn thiết kế có các tổ hợp cần so, chẳng hạn 2×2 radius × density.
- Định nghĩa dân số, đơn vị và quy tắc phân bổ thích hợp.
- Tính tài nguyên/cỡ mẫu cho mục tiêu mới.
- Phân biệt ảnh hưởng radius ở mỗi density với ảnh hưởng gộp.
- Không cộng kết quả từ lượt thăm dò cũ vào mẫu xác nhận mới mà không có phương pháp định trước.

Một giả thuyết “radius có hiệu ứng khác theo density” là một câu hỏi mới rõ ràng. Không cần đổi hàng loạt tham số không liên quan để khám phá nó.

## 10. Vòng quyết định và kiểm tra lại

### 10.1. Bảng quyết định mẫu

| Bằng chứng | Quyết định trong mô hình | Việc tiếp theo |
|---|---|---|
| Chưa đến thời điểm chốt | WAIT | Chờ theo kế hoạch; vẫn theo dõi lỗi nghiêm trọng |
| Schema/context/assignment sai | Không có báo cáo hợp lệ | Sửa hệ thống và phiên bản bằng chứng |
| Outcome/rào chắn chưa biết | INCONCLUSIVE_DATA | Điều tra thiếu; không tự thu hẹp mẫu số |
| Tỷ lệ technical quá ngưỡng | HOLD_TECHNICAL | Sửa pipeline hoặc build trước diễn giải gameplay |
| Nhầm tăng quá giới hạn | REJECT_GUARDRAIL | Giữ B lại, tìm cơ chế hoặc thiết kế khác |
| Một nhóm giảm quá ngưỡng | REJECT_STRATUM | Kiểm tra tương tác/phạm vi, không giấu sau trung bình |
| Tăng chính chưa đủ | KEEP_A | Ghi điều học được; không kéo dài tới khi đạt |
| Các điều kiện fixture đều đạt | CANDIDATE_FOR_NEW_TEST | Kiểm tra độc lập tiếp, không tự ship |

Thứ tự này là chính sách của ví dụ, không là tiêu chuẩn phổ quát. Khi nhiều vấn đề cùng tồn tại, cần xem toàn bộ báo cáo, không chỉ nhãn đầu tiên.

### 10.2. Dừng do lỗi khác dừng vì vừa thấy thắng

Một lỗi kỹ thuật rõ ràng hoặc người tham gia muốn dừng phải được xử lý ngay, không chờ đủ cỡ mẫu để giữ “sạch thiết kế”. Nhưng dừng vì số đang đẹp rồi dùng phép suy luận dành cho thời điểm cố định có thể làm quyết định sai.

Cần phân biệt:

- Theo dõi bảo vệ trải nghiệm và chất lượng dữ liệu.
- Tiêu chí kết luận hiệu quả, với lịch và phương pháp đã định.
- Một sự kiện dừng bất thường cần ghi và thay đổi phạm vi diễn giải.

Mô hình không triển khai kiểm định tuần tự. Nó chỉ có một thời điểm báo cáo đã khóa. Không lặp analyze mỗi phút đến khi nhãn có lợi rồi coi đó là bằng chứng xác nhận.

### 10.3. Biên bản trước và sau

Một biên bản đủ để đồng đội kiểm tra nên có:

**Trước thử:** mã giả thuyết, lý do gameplay, cấu hình gốc/mới, manifest, phạm vi, tác vụ, tiêu chí tham gia, đơn vị, phân bổ, biến phân nhóm, định nghĩa metric và mẫu số, ngưỡng/rào chắn, thời điểm kết luận, cách xử lý thiếu/rút, người chịu trách nhiệm.

**Sau thử:** phiên bản dữ liệu và bộ phân tích, kiểm tra tính toàn vẹn, số phân bổ từng ô, outcome đủ/thiếu, mọi thay đổi ngoài kế hoạch, kết quả chính và rào chắn, nhóm theo kế hoạch, phát hiện thăm dò, giới hạn, quyết định và điều kiện kiểm tra lại.

Không cần ghi thông tin nhận dạng không giúp trả lời câu hỏi. Không công bố log cá nhân chỉ để người khác “tự kiểm tra”.

NIST trình bày thử nghiệm như một vòng xác định mục tiêu, chọn thiết kế, kiểm tra giả định và dùng kết quả cho lượt sau; bài áp dụng điều đó bằng biên bản tự xây dựng, không trông chờ một lần thử giải mọi câu hỏi. [NIST: Steps of DOE](https://www.itl.nist.gov/div898/handbook/pri/section1/pri14.htm)

### 10.4. Lượt kiểm tra mới không phải chạy lại tới khi thắng

Một lần mới cần trả lời rõ khác gì:

- Kiểm tra tái lập trên build đã sửa lỗi?
- Xác nhận phát hiện thăm dò trên dữ liệu mới?
- Kiểm tra tác dụng ở camera hoặc đầu vào ngoài phạm vi cũ?
- Đo tác động liên quan chưa được triển khai trong mô hình?
- Đánh giá trải nghiệm thực tế sau khi đã kiểm tra số học?

Nếu chỉ đổi seed tổng hợp, đã test thêm đường tính, chưa có thêm bằng chứng con người. Nếu dùng lại cùng người/bố cục, ghi rõ họ không còn là lần đầu. Nếu giữ cả hai phiên bản cho nhóm khác nhau, đó là chính sách sản phẩm mới cần đánh giá, không phải kết quả tự nhiên của một bảng phân nhóm.

## 11. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân có thể | Cách sửa hoặc kiểm tra |
|---|---|---|
| Không biết vì sao B tốt | Đổi nhiều tham số hoặc asset | Diff build và khóa một can thiệp hoặc công bố cả gói |
| Tỷ lệ cao nhưng log ít | Mẫu số dựng từ người có event | Lấy registry phân bổ, báo cả hàng thiếu |
| B nhiều thành công sau hạn | Đổi nghĩa cửa sổ hoặc clock | Tách finished/received, chốt nửa khoảng và test biên |
| Nhầm bằng 0 ở B | Event rào chắn ngừng gửi | Dùng null khi chưa biết; audit instrumentation |
| Replay làm số tăng | Đếm event thay đơn vị | Khóa một terminal/đơn vị và dedup đúng định danh |
| Kết quả tùy thứ tự file | Last-write-wins hoặc state bị sửa | Từ chối mâu thuẫn, phân tích thuần và test hoán vị |
| B gộp kém dù nhóm đều tốt | Hỗn hợp quen thuộc khác nhau | Báo từng nhóm và trọng số đã định, không đổi câu hỏi |
| Giữ người thắng, bỏ người dừng | Lọc outcome sau can thiệp | Giữ mẫu số theo kế hoạch; báo riêng stopped/withdrawn |
| Đổi ngưỡng để B đạt | Quyết định dựa trên số đã thấy | Đóng báo cáo cũ; tạo giả thuyết và dữ liệu xác nhận mới |
| Một nhóm chịu hại bị giấu | Chỉ nhìn trung bình | Kiểm tra rào chắn nhóm có lý do từ trước |
| Script nhanh nên kết luận engine nhanh | Đo sai đối tượng | Profiler build thực; nêu thời gian phân tích không là runtime |
| Reset rồi gọi là người mới | Quên hiệu ứng học | Dùng đơn vị mới hoặc thiết kế thứ tự/cặp phù hợp |
| 80 fixture được gọi cỡ mẫu chuẩn | Nhầm test phần mềm với suy luận | Tách validation và power/precision của nghiên cứu thật |
| Có log “ready” nên nói người đã hiểu | Nhầm tín hiệu kỹ thuật với tri giác | Cần task/quan sát người phù hợp; chỉ kết luận mức đã đo |

Mỗi lần sửa phép đo có thể đổi ý nghĩa của lịch sử. Nếu phải sửa định nghĩa outcome, ghi phiên bản, phạm vi ảnh hưởng và cách đối chiếu; đừng chỉ sửa biểu đồ cuối.

## 12. Bài thực hành

Mỗi bài độc lập, dùng trạng thái ban đầu nêu trong đề; không cộng dồn sửa đổi giữa các bài.

### Bài 1 — Khóa đúng giả thuyết

A có radiusMm = 1.200, repeatMs = 600, reward = 1, moveMmPerSec = 2.400. B có radiusMm = 1.600, repeatMs = 500, reward = 1, moveMmPerSec = 2.400.

Nhóm muốn kết luận “chỉ tăng bán kính làm lần tưới đầu dễ hơn”.

1. Hãy nêu lý do kế hoạch hiện tại không kiểm tra riêng câu đó.
2. Viết B phù hợp với giả thuyết một tham số.
3. Chọn một rào chắn liên quan và nêu mẫu số.
4. Nếu buộc phải giữ B cũ, viết lại phạm vi kết luận trung thực.

Đầu ra: bảng diff hai trường và tối đa bốn câu giải thích.

### Bài 2 — Tính ngưỡng theo điểm phần trăm

Dùng cấu hình, quota và rào chắn của case chính, đủ dữ liệu, không technical; mỗi ô có đúng một accidental.

A vẫn có thành công 8/20 ở new và 16/20 ở returning.

- Trường hợp X: B có 9/20 và 17/20.
- Trường hợp Y: B có 8/20 và 17/20.

Tính tỷ lệ trọng số A/B, mức tăng, nhãn quyết định theo code. Ngưỡng tăng tối thiểu là 5 điểm phần trăm và được chấp nhận khi bằng đúng ngưỡng. Không kết luận về ý nghĩa thống kê.

### Bài 3 — Một kết quả biến mất

Từ case chính, bỏ outcome của đúng một đơn vị B vốn success. Registry vẫn có 40 B; các rào chắn khác đầy đủ.

1. Còn bao nhiêu thành công B đã biết?
2. Tính cận dưới/trên của B theo trọng số 50/50.
3. So với việc gộp người có log thành 28/39.
4. Nêu nhãn và một bước điều tra không làm đẹp giả dữ liệu.

Coi một đơn vị thiếu thuộc bất kỳ nhóm nào; quota mỗi ô bằng nhau nên kết quả cận tổng hợp giống nhau.

### Bài 4 — Thành công tăng nhưng rào chắn không qua

Dùng case chính, giữ success A/B và không có outcome thiếu.

- X: A có 2/40 lượt nhầm, B có 3/40; phân bố một lượt mới thêm vào một trong hai ô B.
- Y: hai timeout B chuyển thành technical, vẫn không success; không thêm lượt nhầm.
- Z: ba timeout B chuyển thành technical; không thêm lượt nhầm.

Tính chênh nhầm hoặc tỷ lệ technical và nhãn code. Phân biệt “không vượt 5%” với “nhỏ hơn 5%”. Không cộng dồn X/Y/Z.

### Bài 5 — Tổng mẫu bằng nhau vẫn đảo dấu

Dùng bảng độc lập:

- A: người mới 8/20, quay lại 90/100.
- B: người mới 45/100, quay lại 19/20.

Báo tỷ lệ mỗi nhóm, tỷ lệ gộp mỗi nhánh, tỷ lệ chuẩn hóa theo 50/50. Viết hai câu: vì sao tổng 120/nhánh chưa đủ; tại sao bảng không tự chứng minh nhân quả. Không đưa dữ liệu này vào registry 20/ô của code mà không đổi kế hoạch.

### Bài 6 — Mức tăng tổng thể che một nhóm giảm

Giữ A = 8/20 và 16/20. B = 6/20 và 20/20. Dữ liệu đủ; technical = 0; accidental mỗi ô = 1.

1. Tính chênh từng nhóm và chênh theo 50/50.
2. Nêu nhãn code.
3. Đề xuất một giả thuyết kiểm tra tiếp về mật độ đối tượng hoặc quy tắc chọn mục tiêu, không nới rào chắn cũ.
4. Nêu loại bằng chứng còn thiếu nếu muốn tuyên bố người mới dùng B khó hơn trong trò chơi thật.

<details>
<summary>Đáp án và giải thích cho sáu bài tập</summary>

**Bài 1.** B đổi radiusMm và repeatMs, nên thành công có thể do bán kính, tốc độ lặp hoặc sự kết hợp. Để kiểm tra riêng radius, trả repeatMs về 600 và giữ các trường khác nguyên A. Rào chắn có thể là tỷ lệ lượt có thao tác nhầm, mẫu số toàn bộ đơn vị được phân bổ còn trong phạm vi phân tích đã khóa, đồng thời báo outcome/rào chắn chưa biết. Nếu giữ B cũ, chỉ được nói về gói “bán kính 1.600 mm + lặp 500 ms” trong phạm vi thử, không tách đóng góp từng trường.

| Trường | A | B ban đầu | B một tham số |
|---|---:|---:|---:|
| radiusMm | 1.200 | 1.600 | 1.600 |
| repeatMs | 600 | 500 | 600 |

**Bài 2.** A = 0,5×0,4 + 0,5×0,8 = 0,60.

- X: B = 0,5×0,45 + 0,5×0,85 = 0,65; tăng 0,05 = 5 điểm. Các nhóm đều +5 điểm, rào chắn bằng nhau nên CANDIDATE_FOR_NEW_TEST.
- Y: B = 0,5×0,40 + 0,5×0,85 = 0,625; tăng 2,5 điểm, dưới 5 nên KEEP_A.

Đây là nhãn của hợp đồng số học. Không có kết luận mẫu thật đủ độ chính xác.

**Bài 3.** Ban đầu B có 29 thành công, còn 28 đã biết. Với mỗi ô N = 20 và trọng số 0,5, một kết quả chiếm 0,025 trong tỷ lệ tổng hợp. Cận dưới B = 0,700; cận trên = 0,725. Đây không phải khoảng tin cậy.

28/39 ≈ 71,79% là tỷ lệ có điều kiện trên người có log, không phải mẫu số 40 đã định. Nhãn INCONCLUSIVE_DATA. Kiểm tra collector, định danh attempt, mốc nhận và phạm vi rút dữ liệu; không tái tạo success chỉ từ animation hoặc xóa đơn vị khỏi registry.

**Bài 4.**

- X: A = 5%, B = 7,5%, chênh +2,5 điểm > +2; REJECT_GUARDRAIL dù thành công vẫn tăng 12,5 điểm.
- Y: B technical = 2/40 = 5%; bằng ngưỡng “không quá”. Các success và guardrail khác như cũ nên CANDIDATE_FOR_NEW_TEST trong mô hình.
- Z: B technical = 3/40 = 7,5%; HOLD_TECHNICAL.

Ngoài đời, 5% kỹ thuật có chấp nhận được không là quyết định sản phẩm khác; bài không khuyến nghị ngưỡng này.

**Bài 5.** B cao hơn 5 điểm ở cả nhóm mới (45−40) và quay lại (95−90). Gộp A = 98/120 ≈ 81,67%, B = 64/120 ≈ 53,33%; B thấp hơn khoảng 28,33 điểm. Chuẩn hóa 50/50: A = 65%, B = 70%.

Nhánh A chứa chủ yếu người quay lại, B chủ yếu người mới; hai mẫu cùng tổng không có cùng hỗn hợp. Bảng tổng hợp không nêu một phân bổ ngẫu nhiên thật, điều kiện thu thập hoặc độ bất định nên không là phép chứng minh nhân quả. Trọng số 50/50 chỉ là mục tiêu minh họa.

**Bài 6.** New: 30−40 = −10 điểm; returning: 100−80 = +20 điểm. Tổng hợp A = 60%, B = 65%, tăng +5 điểm, nhưng new giảm quá rào chắn −5 điểm nên REJECT_STRATUM.

Giả thuyết tiếp có thể là: “Trong bố cục dày, chọn mục tiêu theo khoảng cách và ưu tiên đang nhìn giúp giảm lựa chọn nhầm của người mới khi giữ radius ở 1.600 mm.” Phải định nghĩa thuật toán, phạm vi, metric và lượt mới; chưa được đổi ngưỡng cũ để qua. Muốn nói người thật khó hơn cần đúng build, tác vụ, phân bổ, đo lường, mẫu và phân tích phù hợp; fixture gán số không thay thế được.

</details>

## 13. Câu hỏi tự kiểm tra

1. Nếu một biến can thiệp có bốn hậu quả được đo, có phải đã đổi bốn biến không?
2. Vì sao xóa người không có success event làm tỷ lệ không còn trả lời câu hỏi ban đầu?
3. finishedMs và receivedMs được phép dùng thay nhau không?
4. Vì sao accidental = null không thể ép thành false?
5. Đủ quota 20 A/20 B trong mỗi nhóm có chứng minh không có sai lệch thu thập không?
6. Khi B tăng đúng 5 điểm nhưng một nhóm giảm 10 điểm, code ưu tiên điều kiện nào?
7. Vì sao thử một tham số tại một baseline không tìm được mọi tương tác?
8. Tại sao CANDIDATE_FOR_NEW_TEST không đồng nghĩa đủ điều kiện phát hành?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Không. Một biến can thiệp có thể có nhiều biến kết quả; chỉ tránh thay nhiều đầu vào mà không công bố.
2. Registry phải xác định mẫu số trước outcome. Chỉ giữ người có log đã chọn tập sau can thiệp và có thể bỏ lỗi/mất dữ liệu.
3. Không. Một mốc là thời gian sự kiện, một mốc là thời gian quan sát được log; grace không nới cửa sổ chơi.
4. null biểu diễn thiếu bằng chứng; ép false biến điều chưa biết thành bằng chứng không có rủi ro.
5. Không. Quota chỉ kiểm tra registry hữu hạn; eligibility, nối log, lỗi trước đăng ký và nhãn thực vẫn có thể sai.
6. Rào chắn nhóm được kiểm tra trước mức tăng chính; ví dụ REJECT_STRATUM.
7. Hiệu ứng bán kính có thể đổi dấu theo density. Cần thiết kế nhìn được các tổ hợp, không chỉ một đường thay đổi.
8. Code kiểm toán fixture và quy tắc quyết định; chưa đo engine, người thật, bất định hoặc mọi tác động liên quan.

</details>

Trước khi đưa quy trình vào dự án, hãy thử hoàn thành ba việc thực tế: đưa ra diff build mà người khác kiểm tra được; tạo một log cố ý thiếu để xem hệ thống có từ chối kết luận không; và viết một biên bản kết quả không dùng từ “chứng minh” cho điều chưa đo. Nếu chưa làm được, chỉnh công cụ và định nghĩa trước khi chỉnh thêm tham số.

## 14. Checklist trước khi xuất bản

- [ ] Diff chỉ thay radiusMm 1.200 → 1.600; thay repeatMs cùng lúc phải bị từ chối hoặc công bố thành gói mới.
- [ ] Biên bản khóa tác vụ, eligibility, đơn vị phân bổ, nhóm quen thuộc, context và thời điểm chốt trước khi gắn outcome.
- [ ] Registry chứa đúng 20 A và 20 B trong từng nhóm; lượt thiếu log không bị loại khỏi mẫu số.
- [ ] Kiểm thử success tại deadline bị từ chối; grace chỉ chờ log và không kéo dài cửa sổ chơi.
- [ ] Phân biệt missing, withdrawn, stopped, technical và timeout; chỉ giữ dữ liệu dừng/rút trong phạm vi cho phép.
- [ ] Rào chắn null tạo kết quả chưa biết; không tự ép về false hoặc tạo thành công từ tín hiệu HUD.
- [ ] Bản sao nguyên nội dung không tăng số đếm; bản sao mâu thuẫn, context hoặc cấu hình sai khiến báo cáo bị từ chối.
- [ ] Bản chạy chính tái lập A 60%, B 72,5%, tăng 12,5 điểm và CANDIDATE_FOR_NEW_TEST, không tự phát hành.
- [ ] Kiểm tra thêm nhầm B, technical đúng/vượt 5% và nhóm new giảm 10 điểm để xác nhận thứ tự rào chắn.
- [ ] Báo tử số/mẫu số theo nhóm, trọng số 50/50 đã định và ví dụ đảo dấu độc lập; không chọn trọng số sau khi thấy số.
- [ ] Kết luận giữ riêng phép tính fixture, giới hạn tương tác và bằng chứng build/người thật chưa có; không gọi số checks là cỡ mẫu.
- [ ] Lượt kiểm tra tiếp có câu hỏi, dữ liệu và phương pháp phù hợp; không sửa ngưỡng cũ hay chạy lại đến khi thắng.

## 15. Tài liệu tham khảo

Các liên kết dưới đây được mở đối chiếu khi soạn bài. Chúng hỗ trợ nguyên tắc thiết kế và kiểm toán; cấu hình Vườn Nhỏ, ngưỡng, fixture, thuật toán và số kiểm tra là nội dung minh họa riêng, không phải dữ liệu thực nghiệm từ các nguồn.

1. [NIST — One variable at a time](https://www.itl.nist.gov/div898/handbook/pri/section2/pri212.htm): giới hạn của chuỗi thay từng yếu tố khi có tương tác.
2. [NIST — Randomized block designs](https://www.itl.nist.gov/div898/handbook/pri/section3/pri332.htm): so sánh trong block và vai trò nguồn biến thiên cần kiểm soát.
3. [NIST — What are the steps of DOE](https://www.itl.nist.gov/div898/handbook/pri/section1/pri14.htm): lập kế hoạch, kiểm tra giả định và vòng học qua các lần thử.
4. [Microsoft Research — Patterns of Trustworthy Experimentation: Pre-Experiment Stage](https://www.microsoft.com/en-us/research/articles/patterns-of-trustworthy-experimentation-pre-experiment-stage/): giả thuyết, chỉ số và đơn vị phân bổ.
5. [Microsoft Research — Patterns of Trustworthy Experimentation: During-Experiment Stage](https://www.microsoft.com/en-us/research/articles/patterns-of-trustworthy-experimentation-during-experiment-stage/): phân loại metric, rào chắn, giám sát và lưu ý khi xem kết quả nhiều lần.
6. [Microsoft Research — Patterns of Trustworthy Experimentation: Post-Experiment Stage](https://www.microsoft.com/en-us/research/articles/patterns-of-trustworthy-experimentation-post-experiment-stage/): đối chiếu thiết kế, telemetry và mẫu số trước quyết định.
