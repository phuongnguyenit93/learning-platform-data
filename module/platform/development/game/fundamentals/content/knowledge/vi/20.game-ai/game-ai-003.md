# Khái quát cây hành vi và quyết định theo mức tiện ích

> **Trọng tâm bài học:** Tách lựa chọn công việc bằng điểm tiện ích khỏi thứ tự thực thi bằng cây hành vi, rồi kiểm chứng sự truyền kết quả và vòng đời bằng trace xác định. **Nguyên tắc cốt lõi:** Điểm cao không cấp quyền thực hiện; điều kiện hợp lệ, quyền sở hữu và kiểm tra tại commit phải chặn được công việc đã mất hiệu lực dù cây đang giữ bộ nhớ.

## Mục tiêu học tập

1. Lần theo sự truyền kết quả thành công, thất bại và đang chạy trong một cây nhỏ.
2. Phân biệt một sequence nhớ nút đang chạy với một sequence đánh giá lại từ đầu.
3. Tách điều kiện được phép thực hiện khỏi điểm ưu tiên của một lựa chọn.
4. Chuẩn hóa nhu cầu và khoảng cách để giải thích được một phép chấm điểm.
5. Chọn chính sách duy trì công việc, ngưỡng đổi việc và hủy công việc khi không còn hợp lệ.
6. Xây một ví dụ có trace và kiểm thử xác định, đồng thời nêu được những gì ví dụ chưa chứng minh.

## 1. Từ câu hỏi “làm gì tiếp?” đến một hợp đồng quyết định

Một nhân vật phụ trong trò chơi chăm sóc nhà kính có thể tưới cây, mở cửa thông gió, châm lại bình nước hoặc đứng chờ. Mỗi việc riêng lẻ khá dễ viết. Phần khó xuất hiện khi nhiều việc cùng có vẻ hợp lý: cây khô nhưng bình sắp hết, nhà kính nóng lên trong lúc nhân vật đang đi châm nước, hoặc người chơi tạm dừng trò chơi giữa một công việc.

Bài này so sánh hai cách tổ chức quyết định:

- **Cây hành vi, behavior tree hoặc BT:** mô tả thứ tự thử điều kiện và thực hiện công việc bằng những nút có kết quả rõ ràng.
- **Lựa chọn theo mức tiện ích, utility selection:** gán điểm cho những lựa chọn hiện có rồi dùng một chính sách chọn để quyết định.
- **Cách kết hợp:** utility quyết định công việc nào đáng bắt đầu hoặc tiếp tục; một cây nhỏ điều khiển các bước của công việc đó.

Đây là các cấu trúc do lập trình viên và người thiết kế xây dựng. Không cần mô hình học máy để dùng chúng; một con số utility cũng không phải xác suất nhân vật “muốn” làm việc gì.

Cần biết hàm, mảng, đối tượng, vòng lặp và cập nhật trạng thái theo tick. Không cần biết A*, navmesh, học tăng cường hoặc một engine cụ thể. Nhân vật robot, cây, bình nước và nhiệt độ trong bài đều thuộc một mô phỏng trò chơi hư cấu.

### Ba câu hỏi không nên gộp

| Câu hỏi | Nơi trả lời trong ví dụ | Cách kiểm tra |
|---|---|---|
| Công việc có được phép bắt đầu/tiếp tục không? | Hàm eligibility | Bình rỗng phải loại tưới cây, bất kể điểm cao đến đâu |
| Trong các việc được phép, việc nào đáng ưu tiên? | Hàm điểm và chính sách chọn | In từng thành phần điểm, không chỉ tên việc thắng |
| Làm công việc đã chọn bằng những bước nào? | Cây con thực thi | Trace nút đang chạy, thời điểm hủy và lần cập nhật world |

Một hệ thống có điểm rất “thông minh” nhưng không giải phóng công việc cũ vẫn có thể chạy hai hành động cùng lúc. Một cây vẽ đẹp nhưng điều kiện đọc dữ liệu cũ vẫn có thể chọn sai. Hãy thiết kế cả hợp đồng dữ liệu lẫn vòng đời trước khi tinh chỉnh các trọng số.

## 2. Cây hành vi là luồng điều khiển, không phải sơ đồ trạng thái đổi tên

Một cây được tick từ gốc. Nút điều khiển chọn những nút con cần tick; nút lá đọc điều kiện hoặc thực hiện một phần công việc. Kết quả quay ngược lên cha trong cùng lần gọi. Cây không có nghĩa là tất cả các lá đều chạy trong mọi frame.

Trong mô hình tối giản của bài, chỉ có ba kết quả hợp lệ:

| Kết quả | Ý nghĩa tại ranh giới nút | Ví dụ nhà kính |
|---|---|---|
| SUCCESS | Lần thực hiện này đã đạt điều kiện hoàn tất của nút | Đã châm đầy bình trong world mô phỏng |
| FAILURE | Lần thực hiện này không thể/không cần hoàn tất theo hợp đồng hiện tại | Không còn nước để tưới |
| RUNNING | Chưa hoàn tất nhưng vẫn đang sở hữu công việc | Đang đếm các bước tiến tới trạm |

“Điều kiện sai” trả FAILURE là một phần điều khiển bình thường, không đồng nghĩa chương trình bị lỗi. Ngược lại, NaN trong nhiệt độ là dữ liệu không hợp lệ; ví dụ từ chối đầu vào đó thay vì giả vờ đây chỉ là một công việc thất bại.

### Điều kiện và hành động có trách nhiệm khác nhau

**Condition** trả lời một câu hỏi, chẳng hạn bình có nước không. Trong ví dụ, nó phải trả boolean, không thay world và không bắt đầu hoạt ảnh. Nếu một điều kiện đồng thời trừ một đơn vị nước, việc đánh giá lại điều kiện có thể vô tình tiêu nước nhiều lần.

**Action** có thể kéo dài qua nhiều tick. Nó cần nhớ đã bắt đầu chưa, đang ở đâu, hoàn tất khi nào và làm gì khi bị hủy. Một action trả RUNNING không nên khởi tạo lại cùng một request mỗi tick.

Cần phân biệt:

- Node definition là mô tả có thể dùng chung.
- Runtime của node giữ tiến độ cho một lần thực thi của một nhân vật.
- Blackboard chứa dữ liệu mà quyết định đọc, không phải một kho toàn cục để mọi node tùy ý ghi đè.
- World là nơi sở hữu trạng thái trò chơi có thẩm quyền.

Đối với ví dụ một nhân vật, blackboard và world được biểu diễn chung trong một đối tượng để dễ chạy. Khi tích hợp engine, nên chụp dữ liệu quan sát, phát yêu cầu thực thi, rồi để hệ thống gameplay kiểm tra và áp dụng. Đừng suy ra rằng một blackboard trong game nhiều người có quyền thay trạng thái máy chủ.

### So với máy trạng thái hữu hạn

Máy trạng thái hữu hạn thường làm nổi bật trạng thái hiện tại và các cạnh chuyển. BT làm nổi bật cách thử một tập bước hoặc phương án theo cấu trúc phân cấp. Cả hai đều có runtime, điều kiện và chính sách ngắt. BT không xóa bỏ nhu cầu quản lý trạng thái; nó chỉ đặt một phần trạng thái vào các node đang chạy và các cây con.

Với một NPC chỉ có hai chế độ đơn giản, một FSM rõ ràng có thể dễ đọc hơn. Khi nhiều nhiệm vụ chia sẻ mẫu “kiểm tra, tiếp cận, thực hiện, xử lý lỗi”, cây con có thể giúp giảm mã lặp. Chọn dựa trên việc nhóm phát triển đọc và sửa được hành vi, không dựa trên số lượng node.

## 3. Sequence và selector: phép truyền kết quả phải cụ thể

Tài liệu BehaviorTree.CPP phân biệt nhiều biến thể sequence và fallback. Vì các thư viện đặt tên và giữ bộ nhớ khác nhau, hãy kiểm tra ngữ nghĩa của phiên bản thực tế thay vì suy từ tên node. Ví dụ trong bài là mã học tập tự viết, không phải bản cài đặt thay thế cho thư viện đó. [Sequences](https://behaviortree.dev/docs/nodes-library/SequenceNode/), [Fallbacks](https://behaviortree.dev/docs/nodes-library/FallbackNode/).

### Sequence: hoàn tất các bước theo thứ tự

Xét chuỗi “bình có nước → tiếp cận chậu → tưới”:

- Nếu một con trả FAILURE, chuỗi trả FAILURE và không tick các bước sau.
- Nếu một con trả RUNNING, chuỗi trả RUNNING và dừng lần duyệt đó.
- Chỉ khi mọi con đã thành công theo chính sách của chuỗi, cha mới trả SUCCESS.

Trong mã của bài, khi một bước thành công tức thời, sequence có thể tick bước kế tiếp ngay trong cùng tick. Đây là chi tiết quan trọng khi tính thời gian. “Hai action, mỗi action hai bước” không nhất thiết mất bốn tick gốc; tick làm action đầu hoàn tất còn có thể bắt đầu action sau.

Sequence rỗng được quy ước thành công trong mã. Đây là quy ước toán học hữu ích cho kiểm thử, không phải lý do để để trống một cây con cần thực thi.

### Selector: thử phương án theo thứ tự

Xét “nếu ưu tiên đặc biệt thì xử lý → nếu không thì làm việc thường”:

- Con FAILURE cho phép thử con tiếp theo.
- Con SUCCESS kết thúc selector với SUCCESS.
- Con RUNNING giữ công việc đó và trả RUNNING, không chạy song song mọi nhánh còn lại.

Mã dùng **reactive selector**: lần tick sau thử lại từ nhánh đầu. Nếu một nhánh ưu tiên cao hơn bắt đầu được chọn, nhánh đang chạy cũ phải được halt. Selector rỗng trả FAILURE.

Trong một selector ưu tiên cố định, thứ tự các con là một quyết định thiết kế. Đặt “đứng chờ luôn thành công” lên đầu sẽ che mọi việc ở sau. Một số hệ thống gọi họ node này là fallback hoặc priority; hãy ghi rõ tên đang dùng.

### Không xem selector như phép OR thuần túy

Cách ví sequence với AND và selector với OR chỉ giúp nhớ hai trường hợp thành công/thất bại tức thời. Khi có RUNNING, bộ nhớ và tác dụng phụ, thứ tự duyệt và halt trở thành một phần hành vi quan sát được.

Hai nhánh cùng có thể đúng nhưng selector chỉ chọn nhánh đầu phù hợp. Đổi thứ tự là đổi ưu tiên. Vì vậy, không nên tự sắp lại node chỉ để hình vẽ cân đối mà không chạy lại các trace liên quan.

## 4. Bộ nhớ, đánh giá lại và hủy: điểm dễ sai nhất

Có hai chính sách riêng trong chương trình:

- **Sequence không nhớ:** mỗi lần được tick lại bắt đầu từ con đầu; nếu một guard phía trước sai thì ngừng action ở sau.
- **Sequence nhớ khi RUNNING:** tiếp tục ở chính con đang chạy, bỏ qua các con trước đó cho đến khi kết thúc hoặc bị halt.

Cả hai chính sách đều hợp lý trong những trường hợp khác nhau. Vấn đề là dùng một kiểu nhưng kỳ vọng kiểu còn lại.

### Một trace ngắn

Guard “được phép” ban đầu đúng. Action cần hai lần được tick để hoàn tất.

| Tick | Guard trước tick | Sequence nhớ | Sequence đánh giá lại |
|---|---|---|---|
| 0 | Đúng | Tick guard, action lần 1, RUNNING | Tick guard, action lần 1, RUNNING |
| 1 | Sai | Tiếp tục action, có thể SUCCESS | Guard FAILURE, hủy action, FAILURE |

Sequence nhớ không tự biến một guard đầu chuỗi thành điều kiện liên tục. Trong case chính, director kiểm tra eligibility ở mỗi tick trước khi tiếp tục cây nhớ; action commit còn kiểm tra lại điều kiện ở cuối. Nhờ đó, bộ nhớ tránh lặp bước nhưng không được quyền giữ một công việc đã bị cấm.

### Halt không có nghĩa là đảo ngược thời gian

Halt trong mã đặt lại tiến độ và ghi nhận một lần hủy nếu action đang hoạt động. Một lần halt lặp không làm tăng số lần hủy. Nó không tự hoàn tác một thay đổi đã commit.

Đối với ví dụ này, action chưa hoàn tất không thay world. Vì vậy, hủy trước bước cuối bỏ được công việc chưa commit. Nếu game thực tế phát âm thanh, đặt reservation hoặc mở một tương tác kéo dài ngay khi start, hợp đồng cleanup phải nói rõ cái nào dừng, cái nào được giữ, cái nào cần trả lại. Không gọi một callback “cancel” rồi mặc định mọi hệ thống đã quay về trạng thái cũ.

### Không chặn vòng lặp game

Một action kéo dài nên trả điều khiển nhanh. Với hệ thống bất đồng bộ thật, start tạo request, các lần tick sau kiểm tra tiến độ, halt yêu cầu dừng và vô hiệu hóa kết quả cũ. Đây cũng là trọng tâm của hướng dẫn action phản ứng/bất đồng bộ của BehaviorTree.CPP. [Reactive and Asynchronous behaviors](https://behaviortree.dev/docs/tutorial-basics/tutorial_04_sequence/).

Mã bên dưới chỉ đếm bước đồng bộ, không tạo thread hay promise. Khi thay bằng request tìm đường hoặc animation callback, cần thêm token định danh scene, actor generation và lần thực thi. Chỉ nhận kết quả khi token còn khớp. Hủy request giúp giảm việc thừa; token giúp một phản hồi trễ không ghi nhầm vào công việc mới. Cả hai không được giả định đã có sẵn trong ví dụ đồng bộ.

### Vì sao không dùng một cây phản ứng cho mọi bước?

Nếu trước action dài có một bước “phát thông báo bắt đầu” luôn SUCCESS, sequence phản ứng có thể phát lại thông báo mỗi tick. Hãy đưa hiệu ứng chỉ-một-lần vào lifecycle start của action, hoặc dùng chuỗi nhớ bên trong một guard ngoài được đánh giá lại. Đừng giải quyết bằng cách khiến điều kiện có tác dụng phụ bí mật.

## 5. Utility: điểm ưu tiên được thiết kế, không phải sự thật khách quan

Ý tưởng cơ bản của utility là chuyển các yếu tố liên quan thành một thang điểm để so sánh lựa chọn. Bài tổng quan của David “Rez” Graham trình bày cách nhìn này và vấn đề quán tính khi chọn hành động; công thức nhà kính dưới đây là mô hình tự xây dựng cho bài học, không phải thuật toán hay thông số lấy từ chương sách. [An Introduction to Utility Theory](https://www.gameaipro.com/GameAIPro/GameAIPro_Chapter09_An_Introduction_to_Utility_Theory.pdf).

### Tách lọc hợp lệ khỏi chấm điểm

Một bình rỗng không thể tưới cây. Không nên biểu diễn điều đó chỉ bằng “phạt điểm tưới 0,2”, vì khi cây rất khô, lựa chọn bất khả thi vẫn có thể thắng.

Quy trình của bài:

1. Kiểm tra cấu trúc và miền số của dữ liệu.
2. Tạo một hàng cho mỗi lựa chọn để debug được cả việc bị loại.
3. Ghi cờ eligible riêng.
4. Tính điểm theo công thức có đơn vị rõ ràng.
5. Chọn trong những hàng eligible.
6. Giữ hoặc thay công việc theo chính sách đang áp dụng.

Một công việc bị loại có thể vẫn có điểm cao trong bảng debug. Điều đó không có nghĩa nó được phép thực hiện. Giao diện debug nên hiển thị đồng thời lý do loại, điểm thô và quyết định cuối.

### Chuẩn hóa đầu vào

Với dữ kiện riêng của nhà kính:

- Độ khô nằm trong 0–100, nên nhu cầu tưới là độ khô chia 100.
- Nhiệt độ mô phỏng nằm trong 0–50, nhưng mức quan tâm đến thông gió tăng trong đoạn 20–35. Nhu cầu thông gió là clamp của (nhiệt độ − 20)/15 về 0–1.
- Bình có sức chứa 3 đơn vị nguyên. Nhu cầu châm là 1 − lượng nước/3.
- Khoảng cách mô phỏng của mỗi công việc nằm trong 0–20 đơn vị world. Độ gần là 1 − khoảng cách/20.

Nhiệt độ không được cộng trực tiếp với khoảng cách. Một đại lượng có trị số lớn hơn có thể lấn át các yếu tố còn lại chỉ vì chọn đơn vị khác. Đổi world từ mét sang centimét mà quên sửa chuẩn hóa không được làm NPC đổi tính cách.

**Clamping đầu ra chuẩn hóa không thay thế xác thực đầu vào.** Ví dụ chấp nhận nhiệt độ 50 rồi clamp nhu cầu thông gió về 1, vì 50 vẫn trong miền dữ liệu của bài. NaN, nhiệt độ 500 hoặc khoảng cách âm bị từ chối, không âm thầm sửa thành một giá trị “có vẻ hợp lý”.

### Công thức điểm của case

Với ba việc chủ động:

**Điểm = 0,75 × nhu cầu + 0,25 × độ gần.**

Hai trọng số không âm và có tổng bằng 1. Khi hai yếu tố đều nằm trong 0–1, điểm cũng nằm trong 0–1. Việc đứng chờ có điểm cố định 0,05, nhưng chỉ hợp lệ khi trò chơi không pause.

Đây không phải mô hình tiện ích kỳ vọng đầy đủ có xác suất kết quả, cũng không phải lời khẳng định rằng nhân vật luôn tối ưu được kế hoạch dài hạn. Nó là một heuristic minh bạch. Điểm cao có nghĩa “ưu tiên hơn theo chính sách đang định nghĩa”, không có nghĩa “xác suất thành công bằng điểm”.

### Các đường cong thay đổi tính cách

Giả sử nhu cầu chuẩn hóa là x:

| Hàm đáp ứng | Giá trị ở x = 0,5 | Diễn giải thiết kế có thể thử |
|---|---:|---|
| x | 0,5 | Tăng đều theo nhu cầu |
| x² | 0,25 | Ít chú ý khi mức nhu cầu còn vừa |
| Căn bậc hai của x | Khoảng 0,707107 | Chú ý sớm hơn tới nhu cầu nhỏ |
| Bậc thang theo ngưỡng | 0 hoặc 1 tùy ngưỡng | Phân loại rõ nhưng dễ đổi đột ngột |

Các đường cong là lựa chọn thiết kế, không bảo đảm trải nghiệm hay. Sau khi đổi đường cong, hãy chạy lại bảng tình huống và xem sự so sánh giữa công việc. Chuẩn hóa tất cả về 0–1 chưa tự làm chúng “công bằng”: một việc dùng đường cong luôn cao hơn có thể thắng thường xuyên hơn dự định.

Tích các yếu tố tạo hành vi khác tổng có trọng số. Nếu nhân nhu cầu với độ gần, một yếu tố bằng 0 triệt tiêu toàn bộ điểm. Điều này có thể hợp lý với một yêu cầu bắt buộc, nhưng nếu đó thực sự là điều kiện bắt buộc thì eligibility thường dễ giải thích hơn.

## 6. Duy trì quyết định mà không bỏ qua điều kiện bắt buộc

Chọn điểm cao nhất mỗi frame có thể khiến NPC đổi việc liên tục khi hai điểm xấp xỉ nhau. Cách sửa không nhất thiết là tăng một độ trễ rất lớn.

Ví dụ dùng hai cơ chế:

- **Thời gian duy trì tối thiểu:** khi công việc hiện tại còn hợp lệ và tuổi nhỏ hơn 2 decision tick, giữ công việc đó.
- **Biên chuyển việc:** sau khoảng trên, chỉ đổi nếu việc khác có điểm lớn hơn điểm hiện tại cộng 0,08, có thêm sai số so sánh rất nhỏ để tránh nhiễu số thực tại biên.

Trường hợp công việc hiện tại không còn hợp lệ bỏ qua cả hai cơ chế. Pause, bình rỗng trước khi tưới hoặc điều kiện khác không được “thua” quán tính.

### Chính sách chính xác

| Tình huống | Quyết định |
|---|---|
| Không có việc eligible | Không chọn việc nào; hủy việc cũ nếu có |
| Chưa có việc hiện tại | Chọn việc eligible có điểm cao nhất |
| Việc hiện tại mất eligibility | Hủy ngay; chọn lại từ các việc còn hợp lệ |
| Việc hiện tại còn hợp lệ, tuổi < 2 | Giữ vì dwell |
| Tuổi ≥ 2, đối thủ điểm cao hơn quá biên 0,08 | Đổi việc |
| Chỉ bằng biên hoặc chênh ít hơn | Giữ việc hiện tại |
| Hai việc bằng điểm khi chưa có việc hiện tại | Phá hòa bằng ID theo thứ tự ký tự trong mã |

“dwell” là tên của lý do giữ tối thiểu, “hold” là giữ vì chưa có lợi thế đủ lớn, “higher” là đổi vì điểm, “invalid” là thay vì mất điều kiện. Những lý do này hữu ích hơn một dòng log chung chung “AI chọn tưới”.

### Duy trì không đồng nghĩa không thể ngắt

Ở ví dụ, mọi bước đang chạy đều có thể hủy trước commit. Minimum dwell không đảm bảo thực hiện đến cùng; sau tuổi 2, một việc khác đủ điểm có thể ngắt.

Một game khác có thể dùng cửa sổ không thể ngắt dài vài tick quanh bước commit. Khi đó cần phân biệt:

- Sự kiện nào được đợi tới cửa sổ kế tiếp.
- Điều kiện nào khiến yêu cầu bị hủy ngay.
- Tài nguyên nào đã được chốt.
- Cách hiển thị cho người chơi hiểu hành động đang ở pha nào.

Không nên khóa mọi ngắt để giấu lỗi thrashing, rồi khiến NPC tiếp tục tương tác với đối tượng đã bị xóa. Trong hệ thống có input hoặc gameplay cấp cao hơn, thẩm quyền cuối cùng vẫn phải được xác định rõ.

### Không nên thêm ngẫu nhiên trước khi đọc được lý do chọn

Lựa chọn có trọng số ngẫu nhiên có thể tạo đa dạng, nhưng cũng làm chẩn đoán khó hơn. Nếu thêm vào, dùng RNG có seed, định nghĩa miền ứng viên, tránh cho việc bị loại quay lại qua nhánh random, và ghi seed hoặc trạng thái cần thiết để tái hiện. Ví dụ này cố ý không dùng ngẫu nhiên: cùng snapshot và cùng runtime phải cho cùng kết quả.

## 7. Sản phẩm mẫu: từ bảng điểm tới một cây con trong nhà kính

### Dữ liệu và đầu ra mong muốn

Một robot trò chơi làm việc trong nhà kính:

| Dữ kiện | Giá trị ban đầu | Miền/ý nghĩa |
|---|---:|---|
| Độ khô | 80 | 0–100, cao là cần tưới |
| Nhiệt độ mô phỏng | 29 | 0–50 |
| Bình nước | 1 | Số nguyên 0–3 |
| Cửa thông gió | Đóng | Boolean |
| Khoảng cách tới chậu | 4 | Đơn vị world trừu tượng, 0–20 |
| Khoảng cách tới công tắc thông gió | 2 | Cùng đơn vị |
| Khoảng cách tới trạm nước | 6 | Cùng đơn vị |
| Pause | Không | Boolean |

Eligibility:

- Tưới: độ khô ít nhất 30 và bình còn nước.
- Thông gió: nhiệt độ ít nhất 26 và cửa chưa mở.
- Châm nước: bình chưa đầy.
- Chờ: được phép khi không pause.
- Khi pause, tất cả các việc bị loại; mô hình không thực thi cả idle.

Các hành động thành công:

- Tưới giảm độ khô 30, không dưới 0, và giảm bình 1.
- Thông gió đặt cờ cửa đã mở; không tự giả lập quá trình hạ nhiệt.
- Châm nước đặt bình bằng 3.
- Chờ không thay world.

Mỗi công việc chủ động có cây nhớ: guard → bước tiếp cận hai lượt tick → bước áp dụng hai lượt tick. “Tiếp cận” ở đây **chỉ là thời gian mô phỏng**, không di chuyển tọa độ, không tìm đường, không kiểm tra vật cản. Khoảng cách dùng để chấm điểm là dữ kiện đầu vào riêng, không phải kết quả navmesh.

### Tính điểm lần đầu

- Tưới: nhu cầu 0,8, độ gần 0,8, điểm 0,8.
- Thông gió: nhu cầu 0,6, độ gần 0,9, điểm 0,675.
- Châm: nhu cầu 2/3, độ gần 0,7, điểm 0,675.
- Chờ: điểm 0,05.

Robot bắt đầu tưới. Khi tưới hoàn tất, độ khô còn 50 và bình bằng 0. Tưới bị loại; nhu cầu châm là 1, nên điểm châm trở thành 0,925, cao hơn thông gió. Sau khi châm đầy, nhu cầu châm bằng 0 nhưng eligibility cũng sai; thông gió thắng tưới vì 0,675 lớn hơn 0,575.

Sản phẩm đầu-cuối là toàn bộ chương trình ở mục 8: chạy từ world mới qua tick 0–8, in bảng điểm ban đầu, sáu sự kiện start/done và world cuối. Kết quả nghiệm thu cụ thể là water hoàn tất ở tick 2, refill ở tick 5, vent ở tick 8; cuối tick 8 độ khô bằng 50, bình bằng 3 và cửa mở. Các bảng đầu ra ở mục 8 là oracle để đối chiếu, không phải một trace được sinh lại bằng cách chấm điểm sau commit.

### Vì sao phối hợp hai lớp?

1. **Utility cho công việc cạnh tranh:** ba nhu cầu thay đổi theo dữ liệu; bảng điểm giải thích lựa chọn dễ hơn một chuỗi if lồng sâu.
2. **BT cho quy trình cục bộ:** tiếp cận rồi áp dụng là thứ tự cần giữ; không nên chọn “áp dụng” chỉ vì bước này có điểm cao hơn.
3. **Guard ngoài và guard tại commit:** giữ cursor không có nghĩa là được dùng dữ liệu quá hạn.
4. **Chỉ một chủ sở hữu công việc:** trước khi tạo cây mới, director halt cây cũ.
5. **Commit đồng bộ:** thay đổi trong ví dụ diễn ra trong một lần gọi JavaScript, không có giao dịch đa máy hoặc rollback engine được ngầm bảo đảm.
6. **Trace có giới hạn:** lưu tối đa 64 bản ghi giúp kiểm tra lâu mà không làm log tăng vô hạn. Đây là giới hạn của ví dụ, không phải ngân sách tối ưu cho mọi game.

### Ngoại lệ phải đi hết vòng đời

- **Pause trước commit:** bắt đầu water ở tick 0 rồi đặt paused trước tick 1; director phải halt cây, trả ID null và không trừ nước. Resume tạo lần thực thi mới chứ không nối lại tiến độ đã hủy; bài thực hành 5 chỉ rõ trace kiểm chứng.
- **Mất điều kiện khi còn dwell:** nếu bình bị làm rỗng trước tick kế tiếp, water mất eligibility và bị thay ngay, dù tuổi nhỏ hơn 2. Không dùng ngưỡng utility để trì hoãn một điều kiện bắt buộc.
- **Dữ liệu sai hoặc scene mới:** NaN bị từ chối trước khi tiến clock; scene mới phải gọi reset. Mô hình đồng bộ không có callback trễ để kiểm chứng, nên adapter thật còn phải thêm kiểm tra scene/actor/execution token thay vì suy rằng halt đã đủ.

### Sơ đồ dữ liệu và vòng đời

Các mũi tên thể hiện luồng của một lần quyết định, không có nghĩa mọi việc được thực thi song song.

```mermaid
flowchart TD
  A["Snapshot hợp lệ cho tick hiện tại"] --> B["Lập bảng eligibility và điểm"]
  B --> C{"Việc hiện tại còn hợp lệ?"}
  C -->|Không| D["Halt cây cũ trước khi thay"]
  C -->|Có| E{"Còn dwell hoặc chưa vượt biên?"}
  E -->|Có| F["Giữ cây con hiện tại"]
  E -->|Không| D
  D --> G{"Có ứng viên hợp lệ?"}
  G -->|Không| H["Không thực thi; chờ tick sau"]
  G -->|Có| I["Tạo runtime cây con cho việc đã chọn"]
  I --> J["Guard rồi tiếp cận rồi áp dụng"]
  F --> J
  J --> K{"Kết quả của cây con"}
  K -->|RUNNING| L["Giữ runtime; không bắt đầu lại"]
  K -->|SUCCESS hoặc FAILURE| M["Giải phóng runtime; ghi trace"]
  L --> N["Tick kế tiếp: quan sát và kiểm tra lại"]
  M --> N
  H --> N
```

## 8. Ví dụ chạy được: một bộ quyết định nhỏ có kiểm thử

Chương trình dưới đây chạy bằng Node.js, không cần package bên ngoài. Lưu toàn bộ khối JavaScript thành tệp do bạn chọn, chẳng hạn greenhouse-decision.cjs, rồi chạy bằng lệnh node với tên tệp đó. Ví dụ dùng các khả năng JavaScript phổ biến và module assert tích hợp; kiểm tra phiên bản Node của môi trường học nếu cú pháp không được hỗ trợ.

Không cần dựng scene hoặc tải asset để chạy các bài kiểm tra số học. Bộ kiểm thử này kiểm tra **mô hình thuần JavaScript**, không thay thế việc chạy NPC trong engine, đo frame time hoặc quan sát người chơi.

### Cách đọc mã

- Condition, StepAction, Sequence và ReactiveSelector là phần điều khiển cây tự viết.
- rank không thay world; nó giữ cả hàng bị loại để có thể giải thích.
- choose là chính sách thuần, nhận cả trạng thái việc hiện tại và tuổi của nó.
- task tạo runtime mới cho từng lần nhận công việc.
- Director sở hữu tối đa một runtime và một lịch sử giới hạn.
- reset là hợp đồng đặt lại cho scene mới. Mô hình không tự nhận ra scene đã đổi.
- Tất cả đầu vào world hợp lệ và decision tick liên tiếp được kiểm tra trước khi director cập nhật clock hoặc action.

**Quy ước clock:** lần đầu nhận một số nguyên không âm; những lần sau phải tăng đúng 1. Một tick bị trùng hoặc bỏ quãng bị từ chối, không cố bù. Khi game thực tế dùng fixed timestep hoặc đánh giá ít thường xuyên hơn render, lớp gọi phải giữ đúng hợp đồng hoặc thay mô hình clock một cách tường minh. Nếu đang pause mà lớp gọi vẫn gọi decision tick, ví dụ hủy công việc; nếu dừng hẳn clock, cần quyết định riêng cách resume.

**Quy ước lỗi:** các đầu vào sai gây exception. Caller chịu trách nhiệm biến lỗi dữ liệu thành biện pháp debug hoặc fallback thích hợp; mã không nuốt lỗi rồi tiếp tục với số cũ. Các constructor của cây chỉ dùng những con hợp lệ do bài tạo ra; đây không phải trình nạp cây không đáng tin từ tệp.

```javascript
"use strict";
const assert = require("node:assert/strict");
const S = "SUCCESS", F = "FAILURE", R = "RUNNING";
const valid = x => [S, F, R].includes(x);
let checks = 0;
function check(value, message = "") {
  assert.ok(value, message); checks++;
}
function eq(actual, expected) {
  assert.deepEqual(actual, expected); checks++;
}
function near(actual, expected) {
  check(Math.abs(actual - expected) <= 1e-10);
}
function throws(fn) { assert.throws(fn); checks++; }
function leafStatus(node, context) {
  const result = node.tick(context);
  if (!valid(result)) throw new TypeError("invalid node status");
  return result;
}
class Condition {
  constructor(test) { this.test = test; }
  tick(ctx) {
    const value = this.test(ctx);
    if (typeof value !== "boolean") throw new TypeError("boolean required");
    return value ? S : F;
  }
  halt() {}
}
class StepAction {
  constructor(steps, commit = () => true) {
    if (!Number.isSafeInteger(steps) || steps < 1)
      throw new RangeError("positive integer steps required");
    this.steps = steps; this.commit = commit;
    this.active = false; this.progress = 0;
    this.starts = 0; this.aborts = 0; this.finishes = 0;
  }
  tick(ctx) {
    if (!this.active) {
      this.active = true; this.progress = 0; this.starts++;
    }
    this.progress++;
    if (this.progress < this.steps) return R;
    this.active = false; this.progress = 0;
    const committed = this.commit(ctx);
    if (typeof committed !== "boolean") throw new TypeError("boolean required");
    if (committed) this.finishes++;
    return committed ? S : F;
  }
  halt() {
    if (this.active) this.aborts++;
    this.active = false; this.progress = 0;
  }
}
class Sequence {
  constructor(children, memory = false) {
    this.children = children; this.memory = memory; this.cursor = 0;
  }
  tick(ctx) {
    for (let i = this.memory ? this.cursor : 0; i < this.children.length; i++) {
      const status = leafStatus(this.children[i], ctx);
      if (status === S) continue;
      for (let j = i + 1; j < this.children.length; j++)
        this.children[j].halt();
      if (status === F) this.halt();
      else this.cursor = this.memory ? i : 0;
      return status;
    }
    this.halt();
    return S;
  }
  halt() {
    this.cursor = 0;
    for (const child of this.children) child.halt();
  }
}
class ReactiveSelector {
  constructor(children) { this.children = children; }
  tick(ctx) {
    for (let i = 0; i < this.children.length; i++) {
      const status = leafStatus(this.children[i], ctx);
      if (status === F) continue;
      for (let j = 0; j < this.children.length; j++)
        if (j !== i) this.children[j].halt();
      if (status === S) this.halt();
      return status;
    }
    this.halt(); return F;
  }
  halt() { for (const child of this.children) child.halt(); }
}
const clamp01 = x => Math.max(0, Math.min(1, x));
function bounded(name, x, lo, hi) {
  if (!Number.isFinite(x) || x < lo || x > hi)
    throw new RangeError(name);
}
function validate(w) {
  bounded("dryness", w.dryness, 0, 100);
  bounded("temperature", w.temperature, 0, 50);
  if (!Number.isSafeInteger(w.jug) || w.jug < 0 || w.jug > 3)
    throw new RangeError("jug");
  if (typeof w.ventOpen !== "boolean" || typeof w.paused !== "boolean")
    throw new TypeError("flags");
  for (const id of ["water", "vent", "refill"])
    bounded("distance:" + id, w.dist[id], 0, 20);
}
function makeWorld(overrides = {}) {
  const {dist = {}, ...rest} = overrides;
  return {
    dryness: 80, temperature: 29, jug: 1,
    ventOpen: false, paused: false, ...rest,
    dist: {water: 4, vent: 2, refill: 6, ...dist}
  };
}
function eligible(id, w) {
  if (w.paused) return false;
  if (id === "water") return w.dryness >= 30 && w.jug > 0;
  if (id === "vent") return w.temperature >= 26 && !w.ventOpen;
  if (id === "refill") return w.jug < 3;
  if (id === "idle") return true;
  return false;
}
function rank(w) {
  validate(w);
  const needs = {
    water: w.dryness / 100,
    vent: clamp01((w.temperature - 20) / 15),
    refill: 1 - w.jug / 3
  };
  const rows = ["water", "vent", "refill"].map(id => {
    const need = needs[id], proximity = 1 - w.dist[id] / 20;
    return {
      id, eligible: eligible(id, w), need, proximity,
      score: 0.75 * need + 0.25 * proximity
    };
  });
  rows.push({id: "idle", eligible: eligible("idle", w),
    need: 0, proximity: 0, score: 0.05});
  return rows;
}
function ordered(rows) {
  return rows.filter(x => x.eligible).slice().sort((a, b) =>
    b.score - a.score || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));
}
function choose(rows, current, age, minTicks = 2, margin = 0.08) {
  const best = ordered(rows)[0];
  if (!best) return {id: null, reason: "none"};
  const old = rows.find(x => x.id === current && x.eligible);
  if (!old) return {id: best.id, reason: current ? "invalid" : "best"};
  if (age < minTicks) return {id: old.id, reason: "dwell"};
  if (best.id !== old.id && best.score > old.score + margin + 1e-12)
    return {id: best.id, reason: "higher"};
  return {id: old.id, reason: "hold"};
}
function commit(id, w) {
  if (!eligible(id, w)) return false;
  if (id === "water") { w.dryness = Math.max(0, w.dryness - 30); w.jug--; }
  else if (id === "vent") w.ventOpen = true;
  else if (id === "refill") w.jug = 3;
  return true;
}
function task(id) {
  if (id === "idle") return new StepAction(1);
  return new Sequence([
    new Condition(ctx => eligible(id, ctx.world)),
    new StepAction(2),
    new StepAction(2, ctx => commit(id, ctx.world))
  ], true);
}
class Director {
  constructor() {
    this.current = null; this.lastTick = null; this.log = [];
  }
  record(event) {
    this.log.push(event);
    if (this.log.length > 64) this.log.shift();
  }
  step(world, tick) {
    validate(world);
    if (!Number.isSafeInteger(tick) || tick < 0 ||
        (this.lastTick !== null && tick !== this.lastTick + 1))
      throw new RangeError("consecutive decision tick required");
    const rows = rank(world);
    const old = this.current;
    const selection = choose(rows, old?.id ?? null,
      old ? tick - old.since : 0);
    this.lastTick = tick;
    if (old && old.id !== selection.id) {
      old.tree.halt();
      this.record({tick, event: "abort", id: old.id, reason: selection.reason});
      this.current = null;
    }
    if (selection.id === null) {
      return {id: null, status: F, reason: selection.reason, rows};
    }
    if (!this.current) {
      this.current = {id: selection.id, since: tick, tree: task(selection.id)};
      this.record({tick, event: "start", id: selection.id});
    }
    const id = this.current.id;
    const status = leafStatus(this.current.tree, {world, tick});
    if (status !== R) {
      this.current.tree.halt();
      this.record({tick, event: status === S ? "done" : "failed", id});
      this.current = null;
    }
    return {id, status, reason: selection.reason, rows};
  }
  reset() {
    this.current?.tree.halt();
    this.current = null; this.lastTick = null; this.log = [];
  }
}
// A. Contracts of the small tree.
{
  eq(new Condition(() => true).tick({}), S);
  eq(new Condition(() => false).tick({}), F);
  throws(() => new Condition(() => 1).tick({}));
  throws(() => new StepAction(0));
  let commits = 0;
  const a = new StepAction(2, () => { commits++; return true; });
  eq(a.tick({}), R); eq(a.starts, 1);
  a.halt(); a.halt();
  eq(a.aborts, 1); eq(commits, 0);
  eq(a.tick({}), R); eq(a.tick({}), S);
  eq(a.starts, 2); eq(commits, 1);
  eq(new Sequence([]).tick({}), S);
  eq(new ReactiveSelector([]).tick({}), F);
  throws(() => leafStatus({tick: () => "WAIT"}, {}));
}
// B. A memory guard is not a continuous monitor.
{
  let allowed = true;
  const a = new StepAction(2);
  const seq = new Sequence([new Condition(() => allowed), a], true);
  eq(seq.tick({}), R); allowed = false;
  eq(seq.tick({}), S); // guard was not revisited.
  allowed = true;
  const b = new StepAction(2);
  const reactive = new Sequence([new Condition(() => allowed), b], false);
  eq(reactive.tick({}), R); allowed = false;
  eq(reactive.tick({}), F); eq(b.aborts, 1);
}
// C. Higher-priority branch halts the previous running branch.
{
  let urgent = false;
  const work = new StepAction(3);
  const selector = new ReactiveSelector([
    new Sequence([new Condition(() => urgent), new StepAction(1)]),
    work
  ]);
  eq(selector.tick({}), R); urgent = true;
  eq(selector.tick({}), S); eq(work.aborts, 1);
}
// D. Normalization, eligibility, determinism and no mutation.
{
  const w = makeWorld(), before = JSON.stringify(w);
  const rows = rank(w);
  near(rows.find(x => x.id === "water").score, 0.8);
  near(rows.find(x => x.id === "vent").score, 0.675);
  near(rows.find(x => x.id === "refill").score, 0.675);
  eq(choose(rows, null, 0).id, "water");
  eq(JSON.stringify(w), before);
  throws(() => rank(makeWorld({dryness: NaN})));
  throws(() => rank(makeWorld({jug: 0.5})));
  throws(() => rank(makeWorld({dist: {water: 21}})));
  const emptyJug = rank(makeWorld({jug: 0}));
  check(!emptyJug.find(x => x.id === "water").eligible);
  eq(choose(emptyJug, "water", 0).reason, "invalid");
  eq(choose(rank(makeWorld({paused: true})), "water", 0).id, null);
  eq(ordered([{id:"z",score:0.5,eligible:true},
    {id:"a",score:0.5,eligible:true}])[0].id, "a");
  for (let dry = 0; dry <= 100; dry += 5) {
    for (let temp = 0; temp <= 50; temp += 5) {
      for (let jug = 0; jug <= 3; jug++) {
        const rows = rank(makeWorld({dryness:dry, temperature:temp, jug}));
        for (const row of rows) check(row.score >= 0 && row.score <= 1);
        const selected = choose(rows, null, 0).id;
        check(rows.some(x => x.id === selected && x.eligible));
      }
    }
  }
}
// E. Dwell, strict margin, invalidation, not probability.
{
  const rows = (b, canA = true) => [
    {id: "a", score: 0.6, eligible: canA},
    {id: "b", score: b, eligible: true}
  ];
  eq(choose(rows(0.95), "a", 1).id, "a");
  eq(choose(rows(0.68), "a", 2).id, "a");
  eq(choose(rows(0.6801), "a", 2).id, "b");
  eq(choose(rows(0.95, false), "a", 0).id, "b");
}
// F. Actual director lifecycle and bounded traces.
{
  const d = new Director(), w = makeWorld();
  eq(d.step(w, 0).status, R);
  const prior = JSON.stringify({w, log: d.log, last: d.lastTick});
  throws(() => d.step(w, 0));
  eq(JSON.stringify({w, log: d.log, last: d.lastTick}), prior);
  d.step(w, 1); eq(d.step(w, 2).status, S);
  eq([w.dryness, w.jug], [50, 0]);
  eq(d.step(w, 3).id, "refill");
  w.paused = true;
  eq(d.step(w, 4).id, null); eq(w.jug, 0);
  check(d.log.some(x => x.event === "abort" && x.id === "refill"));
  w.paused = false;
  eq(d.step(w, 5).id, "refill");
  d.step(w, 6); d.step(w, 7); eq(w.jug, 3);
  d.reset(); eq(d.log.length, 0); eq(d.lastTick, null);
  const d2 = new Director(), w2 = makeWorld();
  d2.step(w2, 0); w2.jug = 0;
  eq(d2.step(w2, 1).reason, "invalid");
  eq(w2.dryness, 80);
  const idle = new Director();
  const quiet = makeWorld({dryness: 0, temperature: 20, jug: 3});
  for (let t = 0; t < 100; t++) {
    eq(idle.step(quiet, t).id, "idle");
    check(idle.log.length <= 64);
  }
}
const demoWorld = makeWorld(), demo = new Director();
const initialScores = rank(demoWorld).map(x =>
  ({id: x.id, eligible: x.eligible, score: Number(x.score.toFixed(6))}));
for (let tick = 0; tick < 9; tick++) demo.step(demoWorld, tick);
console.log(JSON.stringify({
  checks, initialScores,
  events: demo.log.map(x => x.tick + ":" + x.event + ":" + x.id),
  final: {dryness: demoWorld.dryness, jug: demoWorld.jug, ventOpen: demoWorld.ventOpen}
}, null, 2));
```

### Đầu ra tham chiếu

Số checks là số lần kiểm tra đã đi qua các wrapper của ví dụ, không phải benchmark, độ bao phủ dòng hoặc số lượng tình huống độc lập. Thay đổi bộ kiểm thử sẽ làm số này đổi.

Chương trình in checks bằng **4874**, cùng các điểm ban đầu:

| ID | Eligible | Điểm |
|---|---|---:|
| water | Có | 0,8 |
| vent | Có | 0,675 |
| refill | Có | 0,675 |
| idle | Có | 0,05 |

Trace của chín tick, từ 0 đến 8:

| Tick | Sự kiện | Công việc |
|---:|---|---|
| 0 | start | water |
| 2 | done | water |
| 3 | start | refill |
| 5 | done | refill |
| 6 | start | vent |
| 8 | done | vent |

World cuối có độ khô 50, bình nước 3, cửa thông gió đã mở.

### Tại sao một công việc hai bước + hai bước lại xong ở tick thứ ba?

Cây nhớ không giới hạn một nút con cho mỗi tick:

1. Tick 0: guard thành công, action tiếp cận được tick lần đầu và trả RUNNING.
2. Tick 1: tiếp cận được tick lần hai và trả SUCCESS. Cùng lần duyệt đó, action áp dụng được tick lần đầu và trả RUNNING.
3. Tick 2: action áp dụng được tick lần hai, kiểm tra eligibility, commit một lần và trả SUCCESS.

Nếu engine của bạn chỉ cho phép chuyển sang node tiếp theo vào tick sau, trace sẽ khác. Không đổi expected output để che khác biệt; hãy chọn ngữ nghĩa và viết kiểm thử tương ứng.

### Vì sao hiện tượng “giữ việc sai” trong kiểm thử B lại PASS?

Kiểm thử B có chủ đích chứng minh rằng một sequence nhớ **không tự kiểm tra lại guard**. Khi guard chuyển sai, sequence nhớ vẫn tiếp tục action đã chạy; assertion mong kết quả đó để mô tả đúng ngữ nghĩa.

Đây không phải chính sách dùng cho mọi công việc. Director kiểm tra điều kiện bên ngoài mỗi tick, và commit kiểm tra lại. Bộ kiểm thử đồng thời chứng minh sequence phản ứng hủy action khi guard sai. Hiểu một cơ chế và chọn đúng cơ chế là hai việc khác nhau; bài kiểm tra không được làm chúng lẫn vào nhau.

### Phạm vi của bộ kiểm thử

Đã kiểm tra được trong mã:

- Lan truyền kết quả cơ bản, giá trị trả về không hợp lệ, cây rỗng.
- Khởi động một lần, hủy lặp không nhân số abort, bắt đầu lại sau hủy.
- Guard phản ứng và guard bị bỏ qua do bộ nhớ.
- Nhánh selector ưu tiên mới hủy nhánh cũ.
- Miền điểm và eligibility qua một lưới tổ hợp đầu vào.
- Đầu vào không hữu hạn, lượng bình không nguyên, khoảng cách ngoài miền.
- Không sửa world khi chỉ xếp hạng.
- Phá hòa xác định, dwell, biên chuyển nghiêm ngặt và mất eligibility.
- Clock trùng không làm world hay lịch sử director thay đổi.
- Pause hủy việc đang chạy trước commit.
- Reset runtime và giới hạn log.

Chưa kiểm tra được bằng chương trình này: animation thật, navigation, physics, request bất đồng bộ, thời gian CPU/GPU trong engine, nhiều NPC cạnh tranh tài nguyên, lỗi lưu dữ liệu, multiplayer hoặc tính dễ hiểu đối với người chơi. Sơ đồ Mermaid cũng không được chương trình Node render.

## 9. Những đánh đổi của mô hình và đường tích hợp engine

### Từ một world nhỏ sang blackboard thật

Blackboard nên ghi rõ kiểu, đơn vị, chủ sở hữu và độ mới của từng trường:

| Trường minh họa | Kiểu/đơn vị | Nguồn sở hữu | Câu hỏi khi tích hợp |
|---|---|---|---|
| dryNeed | Số 0–1 | Hệ thống trạng thái chậu | Giá trị hiện tại hay quan sát ở tick cũ? |
| targetId | ID + generation | Registry đối tượng | Đối tượng đã được tạo lại cùng ID chưa? |
| routeState | Enum | Navigation adapter | Tìm được đường, đang chờ hay không tới được? |
| actionToken | Định danh lần thực thi | Task runtime | Callback này thuộc lần đã bị halt không? |
| gameplayPaused | Boolean hoặc pause scope | Game/session controller | AI, animation, audio và UI cùng dừng hay khác clock? |
| activeTask | ID + thời điểm bắt đầu | Decision director | Ai được quyền hủy hoặc thay công việc? |

Không chỉ lưu “có đường” mà bỏ tuổi và nguồn của kết quả. Một kết quả hợp lệ lúc bắt đầu có thể hết giá trị khi cửa ảo đổi trạng thái. Mặt khác, không cần sao chép toàn bộ world mỗi decision tick nếu chỉ một tập trường nhỏ thay đổi; chọn snapshot, version hoặc event phù hợp với kiến trúc.

Tài liệu Unreal mô tả blackboard riêng với cây hành vi và một cách thực thi phản ứng theo sự kiện. Đây là ví dụ về sự khác nhau giữa hệ thống engine và vòng tick minh họa, không có nghĩa mã ở bài đã tương đương plugin BT của Unreal. [Behavior Tree Overview](https://dev.epicgames.com/documentation/en-us/unreal-engine/behavior-tree-overview?application_version=4.27).

### Nhịp quan sát, nhịp quyết định và nhịp thực thi

Ba nhịp không bắt buộc trùng render:

- Quan sát có thể cập nhật khi dữ liệu gameplay thay đổi hoặc theo lịch.
- Utility có thể chỉ cần tính lại khi một nhu cầu, ứng viên hoặc trạng thái ảnh hưởng thay đổi.
- Action đang chạy có thể vẫn cần cập nhật ở fixed tick hoặc nhận callback dù utility chưa chấm lại.
- Tín hiệu vô hiệu hóa nghiêm trọng phải có đường hủy rõ ràng, không đợi một chu kỳ chấm điểm xa tùy ý.

Nếu chỉ giảm tần suất tick toàn bộ cây để tiết kiệm, bạn cũng có thể làm chậm halt hoặc bước commit. Hãy tách chi phí đánh giá khỏi yêu cầu vòng đời trước khi tối ưu.

Thay vì tính lại tất cả điểm cho 1.000 nhân vật cùng frame, có thể phân bố lịch hoặc cập nhật theo thay đổi. Nhưng chỉ làm khi có số đo chi phí thực. Số assertions trong ví dụ không chứng minh hệ thống nhanh hay chậm trên nền tảng đích.

### Nhiều NPC và tài nguyên dùng chung

Hai NPC có thể cùng đánh giá một trạm nước là lựa chọn tốt nhất. Utility riêng từng người không giải quyết xung đột đó. Cần một cơ chế đặt chỗ hoặc hàng đợi do gameplay sở hữu, với ID, thời hạn và cleanup khi halt.

Đừng để mỗi cây tự ghi một boolean “đã đặt chỗ” không có owner. Không nên để điểm của NPC đầu tiên âm thầm trở thành khóa cho những NPC khác. Phân công dài hạn, fairness và tối ưu tổng thể là phạm vi mở rộng, không có trong mô hình một nhân vật này.

### Hiển thị đủ để người chơi hiểu, không hiển thị mọi nội bộ

Robot có thể quay về biểu tượng bình rỗng, hiển thị trạng thái “đang châm” hoặc một chuyển động chậm trước khi tưới. Những tín hiệu đó giúp hành động có vẻ có nguyên nhân.

Bảng điểm chi tiết, guard và token nên ở debug view dành cho người phát triển. Người chơi thường cần thông tin liên quan tới quyết định của họ, không phải hàng chục biến nội bộ nhấp nháy. Khi kiểm thử khả năng đọc hành vi, ghi xem người chơi dự đoán được việc kế tiếp không; đừng chỉ ghi rằng developer nhìn được node màu xanh.

### Kiểu kết hợp không phải lúc nào cũng tốt hơn kiểu đơn

Chọn BT đơn khi thứ tự ưu tiên ổn định và ít ứng viên. Chọn utility đơn với action lifecycle rõ khi các việc độc lập, quy trình mỗi việc đơn giản. Kết hợp khi các việc cần so điểm nhưng mỗi việc có nhiều bước ổn định.

Một cây khổng lồ chứa hàng chục utility selector lồng nhau có thể khó giải thích hơn một FSM nhỏ. Ngược lại, một hàm điểm cố làm cả thứ tự thao tác, khóa tài nguyên và xử lý callback sẽ rất khó kiểm thử. Giới hạn trách nhiệm của mỗi lớp là lợi ích chính, không phải số kỹ thuật được ghép vào.

## 10. Tinh chỉnh bằng tình huống thay vì “vặn điểm cho đến khi thấy ổn”

Trước khi chỉnh trọng số, tạo một tập tình huống có chủ đích:

| Nhóm | Dữ kiện cần thử | Kết quả kỳ vọng cần ghi |
|---|---|---|
| Chỉ một nhu cầu | Cây khô, bình đầy, thông gió đã mở | Công việc tưới thắng hoặc nêu được lý do khác |
| Không có công việc chủ động | Cây đủ ẩm, bình đầy, nhiệt độ thấp | Idle, không báo lỗi |
| Không thể thực hiện | Cây rất khô nhưng bình rỗng | Tưới bị loại, không chỉ bị giảm điểm |
| Đúng ngưỡng | Độ khô 29 rồi 30 | Eligibility thay đổi theo quy tắc |
| Đồng điểm | Hai hàng có điểm bằng nhau | Tie-break xác định, không phụ thuộc thứ tự container ngoài ý muốn |
| Nhiễu quanh biên | Chênh 0,0799, 0,08 và 0,0801 | Giữ, giữ, rồi đổi khi đủ tuổi |
| Đang chạy mất điều kiện | Pause hoặc bình bị hệ thống khác làm rỗng | Halt trước tác dụng tiếp theo |
| Đối tượng mất | Scene reset hoặc ID bị tái sử dụng | Adapter thật từ chối callback cũ |
| Lỗi thực thi | Đường không tới hoặc trạm từ chối | FAILURE có lý do; không lặp retry vô hạn cùng tick |
| Chạy lâu | Hàng nghìn decision tick | Log và runtime không tăng vô hạn |

Ba dữ kiện đầu tiên đủ để phát hiện nhiều lỗi mà một màn hình đông NPC có thể che khuất. Kiểm thử A/B trọng số nên dùng cùng dữ kiện và cùng lịch sự kiện. Nếu một lượt tình cờ có nhiều chậu khô hơn, không thể kết luận bộ điểm mới tốt hơn chỉ từ số lần tưới.

### Đo bốn lớp khác nhau

1. **Đúng hợp đồng:** không chọn việc bất khả thi, không commit sau hủy, không có hai chủ sở hữu.
2. **Ổn định hành vi:** tần suất đổi việc, số việc hoàn tất, số lần hủy vì điểm sát nhau.
3. **Chi phí thực thi:** thời gian chấm điểm, số node đã tick, request navigation, memory và allocation trong engine.
4. **Trải nghiệm:** người chơi hiểu robot, không phải đợi quá lâu và nhận được tín hiệu rõ.

Một mô hình có nhiều việc hoàn tất không tự động dễ chơi hơn. NPC quá nhanh giải quyết hết các việc có thể làm mất cơ hội của người chơi. Những nhận xét đó cần playtest, không được suy từ tổng điểm utility.

### Mẫu trace nhỏ nhưng có ích

Mỗi quyết định nên cho phép truy ra:

- Tick quan sát và tick chọn.
- Các ứng viên, cờ eligible và lý do không eligible.
- Các yếu tố đã chuẩn hóa cùng điểm cuối.
- Công việc cũ, tuổi, công việc mới và lý do giữ/đổi.
- Node/action đang chạy.
- Kết quả commit hoặc từ chối, kèm token nếu có bất đồng bộ.

Ví dụ chỉ lưu start/abort/done và trả bảng rows từ step, để code không biến thành framework logging. Khi làm debug UI, hãy lấy rows trả về cùng tick thay vì chấm lại world sau commit rồi gán bảng mới cho quyết định cũ.

## 11. Lỗi thường gặp và cách sửa

| Dấu hiệu | Nguyên nhân có thể kiểm tra | Cách sửa hoặc phép thử cụ thể |
|---|---|---|
| Robot chờ mãi dù có việc | Idle nằm đầu selector và luôn SUCCESS | Đưa fallback chờ xuống cuối; trace từng con được tick |
| Action bắt đầu lại mỗi frame | Tạo runtime mới trước khi công việc cũ hoàn tất | Giữ instance khi RUNNING; đếm starts |
| Bình bị trừ nhiều lần | Condition có tác dụng phụ hoặc commit bị gọi lại | Condition thuần; kiểm tra thay đổi world chỉ ở commit |
| Việc mất điều kiện vẫn hoàn tất | Sequence nhớ bỏ qua guard | Guard ngoài mỗi tick hoặc observer abort; commit revalidate |
| Hành động cũ và mới cùng phát hiệu ứng | Đổi ID công việc nhưng không halt runtime cũ | Halt trước tạo runtime mới; test pending callback của lần cũ |
| Chọn tưới khi bình rỗng | Khả thi chỉ là một số trừ điểm | Loại bằng eligibility và assertion chọn không bao giờ vi phạm |
| Chọn khác sau khi đổi đơn vị world | Khoảng cách chưa chuẩn hóa nhất quán | Ghi đơn vị, đổi cả miền chuẩn hóa và test tương đương |
| Điểm xuất hiện NaN | Dữ liệu thiếu hoặc phép chia sai miền | Xác thực trước cập nhật; không sort NaN như điểm bình thường |
| NPC đổi việc liên tục | Điểm sát nhau và không có chính sách duy trì | Dwell hoặc switch margin; thử chuỗi dao động quanh biên |
| NPC bám việc quá lâu | Dwell quá dài hoặc eligibility không được cập nhật | Tách cấm thực hiện khỏi ưu tiên; log tuổi và lý do hold |
| Hai công việc đồng điểm chọn ngẫu nhiên giữa máy | Tie-break dựa thứ tự không ổn định | Dùng khóa ổn định; test hoán vị tập ứng viên |
| Bị halt nhưng callback vẫn áp dụng | Cancel không ngăn được phản hồi đã gửi | Kiểm tra token scene/actor/execution tại nơi nhận |
| Retry lỗi làm treo tick | Decorator lặp không giới hạn hoặc leaf block | Giới hạn công việc mỗi tick, cooldown/backoff và lý do lỗi |
| Debug nói lý do không khớp hành vi | Chấm lại sau khi world đã commit | Lưu snapshot và rows đúng lần ra quyết định |
| Một NPC vô tình thay tiến độ NPC khác | Chia sẻ runtime node có state | Dùng definition chung nhưng runtime riêng mỗi actor |
| Kiểm thử số pass nhưng trong game đi xuyên vật cản | Step “tiếp cận” bị hiểu nhầm là navigation thật | Tách adapter; kiểm tra navigation/physics trong engine |

Không sửa tất cả bằng một hệ số random hoặc “reset cả cây mỗi frame”. Hai cách đó thường làm trace khó hiểu hơn. Trước tiên xác định sai ở dữ liệu, chính sách chọn, runtime cây hay adapter thực thi.

## 12. Bài thực hành

Các bài độc lập, trừ khi đề nói tiếp tục một trace. Dữ kiện ngoài đề lấy đúng từ case nhà kính; không mang runtime của bài trước sang bài sau. Viết kết quả và giải thích trước khi mở phần đối chiếu.

### Bài 1 — Truyền ba kết quả

Một sequence theo thứ tự có ba con: C1 trả SUCCESS, A1 trả RUNNING, A2 nếu được tick sẽ trả SUCCESS.

1. Kết quả sequence là gì? A2 có được tick không?
2. Ở một sequence mới độc lập, nếu A1 trả FAILURE thì kết quả và các con được tick thay đổi ra sao?
3. Một reactive selector mới có con B1 trả FAILURE, B2 trả RUNNING, B3 trả SUCCESS. Kết quả là gì? B3 có chạy không?

Sản phẩm: ba dòng trace có tên từng con đã được gọi; không chỉ nêu kết quả gốc.

### Bài 2 — Guard nhớ và guard phản ứng

Tạo hai sequence độc lập, mỗi cây gồm Condition đọc allowed và StepAction cần 2 lượt tick. Một cây có memory, cây còn lại không có memory. Không có director bảo vệ bên ngoài.

- Trước tick 0, allowed = true.
- Trước tick 1, allowed = false.

Tính kết quả hai tick của từng cây, số starts và aborts của action. Sau đó chỉ ra một cách giữ memory mà vẫn chặn việc không hợp lệ trước khi action được tick lần hai.

### Bài 3 — Tính utility rồi mới áp eligibility

Dùng dữ kiện ban đầu: độ khô 80, nhiệt độ 29, bình 1/3, cửa đóng; khoảng cách lần lượt water = 4, vent = 2, refill = 6. Trọng số 0,75/0,25 và idle 0,05.

1. Tính từng nhu cầu, độ gần và điểm.
2. Bắt đầu lại với mọi dữ kiện như trên nhưng bình bằng 0. Điểm tưới còn là bao nhiêu? Nó có được chọn không?
3. Khi bình bằng 0 và không có việc hiện tại, lựa chọn nào thắng, với điểm bao nhiêu?

Sản phẩm: bảng có cả cột eligible; không được xóa hàng tưới rồi nói rằng điểm của nó bằng 0.

### Bài 4 — Biên chuyển và thời gian duy trì

Các ca độc lập. Công việc hiện tại A có điểm 0,6; B hợp lệ; minimum dwell là 2 tick; margin là 0,08; dùng quy tắc so sánh của hàm choose.

| Ca | Tuổi A | Điểm B | A còn eligible? |
|---|---:|---:|---|
| a | 1 | 0,95 | Có |
| b | 2 | 0,68 | Có |
| c | 2 | 0,6801 | Có |
| d | 0 | 0,95 | Không |

Nêu ID được chọn và lý do. Giải thích tại sao d không đợi đủ minimum dwell. Đề này dùng hàng điểm A/B tổng quát, không suy eligibility từ world nhà kính.

### Bài 5 — Pause giữa công việc

Tạo world ban đầu và director mới. Gọi step tại các tick liên tiếp:

- Tick 0: không pause.
- Trước tick 1: đặt paused = true.
- Trước tick 2: đặt paused = false.
- Tick 3 và 4: không thay dữ kiện khác.

Nêu các sự kiện start/abort/done, việc được trả về mỗi tick, thời điểm đầu tiên world bị tưới, và độ khô/bình cuối tick 4. Giả định pause chỉ đổi cờ, không thay clock; không dùng trace tạm dừng ở phần kiểm thử F vì trace đó đã hoàn tất tưới trước lúc pause.

### Bài 6 — Thêm công việc mà không làm điểm thành quyền thực hiện

Mở rộng trên giấy với việc gom lá trong nhà kính:

- ID là collect.
- Số lá là số nguyên 0–10.
- Eligible khi số lá > 0 và không pause.
- Nhu cầu = số lá/10.
- Khoảng cách = 8 đơn vị world, độ gần tính như công thức hiện tại.
- Tại thời điểm chấm, có 6 lá. Các dữ kiện water/vent/refill giữ như case ban đầu.
- Khi commit hợp lệ, gom toàn bộ số lá đang thuộc lần quan sát được chấp nhận. Đối tượng ô lá có generation và revision, có thể bị một tác nhân khác thay đổi.

1. Tính điểm collect và việc được chọn khi chưa có current.
2. Kể tên bốn nơi trong chương trình cần sửa hoặc mở rộng, không chỉ thêm một dòng trong rank.
3. Đề xuất hợp đồng commit nếu revision đã đổi trước lúc áp dụng: từ chối và quan sát lại hoặc một cách kiểm tra lại rõ ràng; không được xóa số lá mới bằng một snapshot cũ.
4. Nêu tối thiểu sáu ca kiểm thử, gồm số lá bằng 0, pause và kết quả cũ đến sau khi hủy.

Sản phẩm: công thức, danh sách trách nhiệm và bảng ca kiểm thử. Không bắt buộc làm engine adapter hoặc async backend.

<details>
<summary>Tự đối chiếu bài tập sau khi đã thử giải</summary>

### Bài 1

- Sequence đầu: C1, A1; gốc RUNNING, A2 không được tick.
- Sequence mới khi A1 FAILURE: C1, A1; gốc FAILURE, A2 không được tick. Các node được reset/halt theo hợp đồng sequence trong mã.
- Selector: B1, B2; gốc RUNNING, B3 không được tick. Selector không có nghĩa chạy mọi lựa chọn rồi lấy một kết quả.

### Bài 2

| Cây | Tick 0 | Tick 1 | Starts | Aborts |
|---|---|---|---:|---:|
| Memory | RUNNING | SUCCESS | 1 | 0 |
| Không memory | RUNNING | FAILURE | 1 | 1 |

Cây memory đi thẳng tới action ở tick 1; không nhìn lại allowed. Một guard bên ngoài được kiểm tra mỗi tick có thể halt cây trước khi tick action nếu allowed sai. Hoặc dùng sequence phản ứng cho guard bao quanh một cây con có memory. Riêng guard tại commit có thể ngăn thay world nhưng không đủ để dừng mọi hiệu ứng đang chạy trước commit; cleanup vẫn cần hợp đồng.

### Bài 3

| Việc | Nhu cầu ban đầu | Độ gần | Điểm | Eligible ban đầu |
|---|---:|---:|---:|---|
| water | 0,8 | 0,8 | 0,8 | Có |
| vent | 0,6 | 0,9 | 0,675 | Có |
| refill | 2/3 | 0,7 | 0,675 | Có |
| idle | Không dùng | Không dùng | 0,05 | Có |

Bình rỗng không đổi nhu cầu tưới hay khoảng cách, nên điểm thô water vẫn 0,8 nhưng eligible = false. Refill có nhu cầu 1, điểm 0,75 + 0,175 = 0,925, nên thắng. Tưới không được chọn dù có điểm thô cao hơn thông gió.

### Bài 4

- a: chọn A, lý do dwell.
- b: chọn A, lý do hold; bằng đúng biên không vượt biên. Mã còn có epsilon nhỏ để so số thực ổn định tại đây.
- c: chọn B, lý do higher.
- d: chọn B, lý do invalid; không còn được phép thực hiện thì ưu tiên không có quyền giữ A.

Dwell và margin là chính sách trong tập việc hợp lệ, không phải quyền vượt điều kiện bắt buộc.

### Bài 5

| Tick | ID trả về | Status | Sự kiện chính |
|---:|---|---|---|
| 0 | water | RUNNING | start water |
| 1 | null | FAILURE | abort water, reason none |
| 2 | water | RUNNING | start water mới |
| 3 | water | RUNNING | Tiếp cận xong và bắt đầu bước áp dụng |
| 4 | water | SUCCESS | done water, commit lần đầu |

Không có thay đổi độ khô/bình ở tick 0–3. Sau tick 4: độ khô 50, bình 0. Reason ở tick pause là none vì không có ứng viên nào, khác với invalid khi còn một ứng viên thay thế. Action cũ không được giữ lại để tiếp tục tiến độ sau pause trong hợp đồng này.

### Bài 6

Độ gần collect = 1 − 8/20 = 0,6. Nhu cầu 6/10 = 0,6. Điểm = 0,75 × 0,6 + 0,25 × 0,6 = 0,6. Water vẫn thắng với 0,8 khi chưa có current.

Ít nhất cần mở rộng: schema/validate; eligibility; rank; tạo task và commit. Có thể còn cần world setup, debug UI, dữ liệu cấu hình và reset, tùy cách triển khai. Chỉ thêm vào rank sẽ không làm task hoặc commit hiểu ID mới.

Một hợp đồng đơn giản: request giữ target ID, generation và revision; tại commit phải khớp và còn eligible mới áp dụng. Nếu không khớp, trả FAILURE có lý do, không xóa lá và yêu cầu quan sát lại ở tick sau. Đây là đề xuất mở rộng, mã gốc không cài đặt registry/version này.

Sáu nhóm kiểm thử:

1. Có 6 lá và dữ kiện ban đầu: collect = 0,6, water thắng.
2. Có 0 lá: collect bị loại, không sửa world.
3. Pause: collect bị loại dù số lá là 10.
4. Revision thay đổi trước commit: không áp snapshot cũ, không mất lá mới.
5. Target bị xóa rồi tạo lại cùng ID nhưng generation khác: từ chối.
6. Hủy rồi nhận callback cũ: token không khớp, không thay world.

Có thể bổ sung trường số lá âm, không nguyên, quá 10; khoảng cách ngoài miền; tie-break; cleanup reservation và scene reset.

</details>

## 13. Câu hỏi tự kiểm tra

Trước khi chỉnh hành vi cho một scene lớn, hãy trả lời bằng trace hoặc số liệu cụ thể:

1. Một node FAILURE có nhất thiết là lỗi phần mềm không? Cho một ví dụ bình thường và một đầu vào phải bị từ chối.
2. Selector có tự thử nhánh kế tiếp sau một con RUNNING không? Vì sao?
3. Khi nào guard đầu sequence bị bỏ qua? Trong case, lớp nào chặn hậu quả?
4. Chuẩn hóa về 0–1 có đủ làm mọi công việc so sánh công bằng không?
5. Vì sao một việc không eligible vẫn có điểm trong bảng rank?
6. Dwell khác switch margin như thế nào? Điều kiện mất eligibility đứng ở đâu trong thứ tự ưu tiên?
7. Vì sao halt không bảo đảm callback trễ không thay world? Cần những định danh nào khi mở rộng sang backend thật?
8. Một trace số học tốt có thể và không thể chứng minh điều gì về trải nghiệm người chơi?

<details>
<summary>Đáp án gợi ý cho tám câu hỏi tự kiểm tra</summary>

1. **FAILURE không nhất thiết là lỗi phần mềm.** Guard bình có nước trả FAILURE khi bình rỗng là một kết quả gameplay bình thường để cha thử phương án khác. Ngược lại, NaN ở độ khô vi phạm hợp đồng dữ liệu và phải bị validate từ chối; biến nó thành FAILURE thông thường sẽ che nguyên nhân sai.

2. **Selector dừng tại con RUNNING trong cùng lần tick.** Nó đang giao quyền cho một phương án chưa kết thúc, nên không được tự tick các con sau như các công việc song song. Reactive selector sẽ thử lại từ đầu ở tick sau và halt nhánh cũ nếu nhánh trước đó được chọn; đó là phản ứng qua tick, không phải thử hết trong một tick.

3. **Guard bị bỏ qua khi sequence nhớ tiếp tục từ cursor đang RUNNING ở phía sau guard.** Trong case, Director chấm eligibility trước mỗi lần tick cây và commit kiểm tra lại trước khi thay world. Hai lớp đó giữ ưu điểm bộ nhớ nhưng không cấp quyền bỏ qua điều kiện đã thay đổi.

4. **Đưa đầu vào về 0–1 chỉ làm miền số có thể so sánh, không chứng minh công bằng.** Đường cong và trọng số vẫn có thể khiến một nhu cầu thắng quá thường xuyên; các công việc còn khác hậu quả và thời gian thực thi. Cần bảng tình huống, trace và playtest phù hợp trước khi kết luận thiết kế tốt.

5. **Giữ hàng ineligible giúp giải thích lý do loại, tách khỏi mức ưu tiên.** Water bình rỗng vẫn có thể có điểm thô 0,8 nhưng không nằm trong tập được chọn. Nếu xóa hàng hoặc gán điểm 0, debug sẽ khó phân biệt việc bị cấm với việc hợp lệ nhưng ít đáng ưu tiên.

6. **Dwell giữ việc hợp lệ theo tuổi tối thiểu; margin đòi lợi thế đủ lớn để đổi sau đó.** Mất eligibility được xử lý trước cả hai, nên không phải chờ đủ tuổi hoặc vượt biên mới được hủy. Khi mọi việc đều bị loại, kết quả là không chọn việc nào chứ không giữ tạm việc cũ.

7. **Halt là yêu cầu kết thúc runtime, không thể thu hồi một kết quả đã ở trên đường về.** Adapter phải gắn scene identity, actor generation và execution token vào yêu cầu; tại nơi nhận và commit chỉ chấp nhận nếu chúng còn khớp lần thực thi đang có quyền. Nếu đối tượng đích có thể được tạo lại hoặc thay nội dung, còn phải kiểm tra generation/revision của đích theo hợp đồng.

8. **Trace số học chứng minh các kỳ vọng đã kiểm trong mô hình và dữ kiện ấy, không chứng minh toàn bộ game.** Nó giúp tái hiện lựa chọn, hủy và commit xác định. Navigation/physics, lịch callback, chi phí thực tế và khả năng người chơi đọc ý định vẫn cần tích hợp, profiling và playtest riêng; số checks không phải độ bao phủ hay chất lượng trải nghiệm.

</details>

Gợi ý cách học: chọn một câu chưa giải thích được, tạo một tình huống chỉ có hai việc hoặc hai node, ghi từng tick. Nếu phải đoán dựa trên màu của một node trong editor, chưa có đủ hợp đồng để tự viết kiểm thử.

## 14. Checklist nghiệm thu

- [ ] Tự chạy chương trình và giải thích được ba sự kiện hoàn tất ở tick 2, 5 và 8.
- [ ] Cố ý làm bình bằng 0 ở giữa lần tưới và thấy action bị hủy trước commit.
- [ ] Ghi được cả công việc thua, điểm của nó và lý do bị loại hoặc chưa vượt biên.
- [ ] Đổi thứ tự các ứng viên đầu vào mà tie-break theo ID vẫn ổn định.
- [ ] Chạy một lượt lâu với idle mà log không vượt 64 bản ghi.
- [ ] Phân biệt được phần đã kiểm tra bằng Node và phần còn phải kiểm tra trong engine.

- [ ] Xác thực NaN, số bình không nguyên và khoảng cách ngoài miền trước khi đổi world hoặc lastTick.
- [ ] Kiểm tra guard phản ứng và guard nhớ bằng cùng hai tick; ghi rõ cây nhớ không tự theo dõi điều kiện đã đi qua.
- [ ] Giữ eligibility riêng với điểm; ca bình rỗng không chọn water dù điểm thô còn cao.
- [ ] Kiểm tra tuổi 1/2 và các điểm B 0,68/0,6801 để xác nhận dwell và biên chuyển nghiêm ngặt.
- [ ] Halt runtime cũ trước khi tạo runtime mới; pause không commit và resume bắt đầu lần mới.
- [ ] Gọi reset khi scene đổi; nếu thêm backend bất đồng bộ, kiểm thử từ chối token cũ tại nơi nhận kết quả.

Đích cuối không phải một cây nhiều node. Đích là một quyết định có thể đọc lại: dữ liệu nào dẫn tới việc gì, vì sao giữ hoặc thay nó, ai có quyền áp dụng và chuyện gì xảy ra khi lần thực thi không còn hợp lệ.

## 15. Tài liệu tham khảo

Các liên kết sau được kiểm tra trong lúc soạn bài. Đọc theo phiên bản engine/thư viện dự án đang dùng; tài liệu trực tuyến có thể đổi. Các công thức, nhà kính, code và bài tập là nội dung minh họa tự xây dựng, không phải benchmark hoặc ví dụ chép từ những nguồn dưới đây.

1. [BehaviorTree.CPP — Sequences](https://behaviortree.dev/docs/nodes-library/SequenceNode/): đối chiếu các biến thể sequence và chính sách tiếp tục/đánh giá lại. Không giả định tên Sequence ở mọi framework có cùng bộ nhớ.
2. [BehaviorTree.CPP — Fallbacks](https://behaviortree.dev/docs/nodes-library/FallbackNode/): đối chiếu họ selector/fallback và khác biệt phản ứng. ReactiveSelector trong bài là một mô hình tối giản tự viết.
3. [BehaviorTree.CPP — Reactive and Asynchronous behaviors](https://behaviortree.dev/docs/tutorial-basics/tutorial_04_sequence/): tham khảo lifecycle của hành động kéo dài và yêu cầu không chặn tick. Mã bài không chạy backend bất đồng bộ.
4. [Epic Games — Behavior Tree Overview, Unreal Engine 4.27](https://dev.epicgames.com/documentation/en-us/unreal-engine/behavior-tree-overview?application_version=4.27): blackboard và cách tổ chức event-driven của một engine cụ thể; không phải chứng nhận mã JavaScript tương thích Unreal.
5. [David “Rez” Graham — An Introduction to Utility Theory, Game AI Pro](https://www.gameaipro.com/GameAIPro/GameAIPro_Chapter09_An_Introduction_to_Utility_Theory.pdf): nền tảng góc nhìn utility và quán tính lựa chọn. Thông số 0,75/0,25 và 0,08 của nhà kính là lựa chọn giảng dạy của bài.
6. [Node.js — Assert](https://nodejs.org/api/assert.html): API assertion dùng cho chương trình kiểm thử. Assertion pass không chứng minh một engine adapter, animation hay trải nghiệm người chơi đã được kiểm tra.
