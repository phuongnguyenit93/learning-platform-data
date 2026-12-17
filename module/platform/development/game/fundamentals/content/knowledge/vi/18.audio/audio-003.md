# Điều chỉnh âm lượng, cao độ và biến thể phát ngẫu nhiên

> **Trọng tâm bài học:** Thiết kế một lần phát có đơn vị gain/dB và bán âm/ratio rõ ràng, rồi chọn biến thể trong miền đã duyệt thay vì random tùy ý. **Nguyên tắc cốt lõi:** Mỗi tầng chỉ sở hữu một lần điều chỉnh; tính tái hiện của kế hoạch, ngân sách tín hiệu và chất lượng nghe là ba loại bằng chứng khác nhau, không thể thay thế cho nhau.

## Mục tiêu học tập

- Đổi giữa gain tuyến tính và dB gain, nêu rõ đại lượng đang đo và không nhầm với độ lớn cảm nhận.
- Ghép các tầng chỉnh mức mà không áp dụng hai lần cùng một điều khiển.
- Đổi bán âm sang tỉ số phát, đồng thời dự đoán thay đổi thời lượng khi dùng thay đổi tốc độ phát thông thường.
- Chọn biến thể theo trọng số, giải thích vì sao chính sách tránh lặp thay đổi phân bố.
- Tách bộ tạo kế hoạch âm thanh có thể kiểm thử khỏi bộ phát phụ thuộc engine.
- Thiết kế ca nghe và đo thực tế thay vì xem kiểm thử số học là chứng nhận chất lượng nghe.

## 1. Bài toán: cùng một hành động, nhiều lần nghe nhưng vẫn một ý nghĩa

Trong trò chơi chăm vườn, người chơi liên tục đặt lá vào giỏ, chạm nút xác nhận và mở hộp hạt giống. Nếu mỗi lần đặt lá đều phát đúng một bản thu, đúng mức âm lượng và đúng cao độ, sự lặp lại có thể trở thành thứ người chơi chú ý hơn chính hành động. Nhưng thay mọi thứ bằng số ngẫu nhiên không giải quyết được vấn đề: tiếng nhỏ mất tín hiệu xác nhận, tiếng cao bất ngờ đổi cảm giác vật liệu, còn nhiều âm chồng nhau có thể làm bản phối vượt ngân sách.

Mục tiêu không phải là “không có hai âm giống nhau”. Mục tiêu là **giữ nhận dạng và chức năng của tín hiệu, trong một miền biến thể đã được thiết kế và kiểm tra**. Một âm báo hoàn thành vẫn phải là âm báo hoàn thành khi nó được phát ở lần thứ ba trăm. Biến thể chỉ làm mới cách trình bày, không tự quyết định rằng hành động đã xảy ra.

Kiến thức cần có: sự kiện gameplay, hàm thuần, mảng, kiểm tra điều kiện và khái niệm tài nguyên âm thanh đã nạp. Không cần có thiết bị thu âm hoặc biết xử lý tín hiệu chuyên sâu để chạy ví dụ số học. Để hoàn thiện tích hợp, vẫn cần kiểm tra trên bản game, thiết bị và engine mục tiêu.

Bài thuộc phần nền tảng phát triển game: thông tin gameplay sinh ra một yêu cầu trình bày; bộ âm thanh chọn cách thể hiện; mixer tổng hợp nhiều nguồn; người chơi nhận phản hồi. Giữ ranh giới này giúp nguyên mẫu đơn giản vẫn có thể mở rộng sang nhiều nền tảng và chế độ chơi mà không để ngẫu nhiên âm thanh làm thay đổi luật chơi.

## 2. Hợp đồng đơn vị trước khi đặt bất kỳ thanh trượt nào

### 2.1. “Volume” không phải một đơn vị duy nhất

Các giao diện cùng ghi “volume” có thể nhận các giá trị khác nhau. Có chỗ cần hệ số biên độ không đơn vị; có chỗ cần dB; có chỗ là phần trăm giao diện đã qua một đường cong. Chúng không thể thay thế trực tiếp.

| Đại lượng | Ví dụ | Ý nghĩa trong bài | Không được suy ra trực tiếp |
|---|---:|---|---|
| Gain tuyến tính | 0.5 | Nhân mẫu tín hiệu với 0.5 tại một tầng | Người chơi thấy âm “nhỏ bằng một nửa” |
| dB gain | −6 dB | Thay đổi biên độ theo tỉ lệ logarit | Mức áp suất âm tại tai |
| Sample peak chuẩn hóa | 0.4 | Biên độ tuyệt đối lớn nhất trong miền được khai báo | Độ lớn cảm nhận của cả clip |
| dBFS sample peak | khoảng −7.96 dBFS | Peak 0.4 so với mốc biên độ số 1 | Mức dB SPL ngoài đời |
| Bán âm | +1 semitone | Khoảng cao độ theo hệ chia đều 12 bán âm/quãng tám | Cộng 1 vào tỉ số playback |
| Playback ratio | 1.059463 | Tỉ số tốc độ phát so với gốc | Đổi cao độ mà giữ nguyên thời lượng |
| Trọng số | 5, 3, 2 | Mức ưu tiên tương đối của các lựa chọn | Số lần bắt buộc xuất hiện trong mười lượt |
| Thời gian | 0.28 s | Thời lượng clip gốc trong ca học tập | Số frame render hoặc thời điểm nghe chính xác |

Trong phần số học, gain luôn không âm, pitch ratio luôn dương và chỉ xét phát tiến. Đảo ngược âm thanh, time-stretch giữ cao độ, thay đổi formant và xử lý phổ là những chủ đề khác. Không gán số âm cho pitch ratio rồi mặc định mọi backend đều phát ngược giống nhau.

Tên biến nên làm lộ đơn vị: `sourceDb`, `sourceGain`, `jitterSemitones`, `durationSeconds`. Tránh `volume = 0.7` đi qua ba hệ thống mà không biết đó là slider, gain hay dB. Nếu engine yêu cầu kiểu khác, chuyển đổi ở lớp kết nối thay vì để đơn vị mơ hồ lan vào dữ liệu thiết kế.

### 2.2. Phân biệt thay đổi tín hiệu với thay đổi cảm giác

Hai clip có cùng peak không nhất thiết nghe lớn như nhau. Một tiếng chạm ngắn có peak cao trong vài mẫu, trong khi tiếng quạt có mức kéo dài hơn. Tần số, thời lượng, phổ, độ nén, nền âm và điều kiện nghe đều ảnh hưởng cảm nhận. Vì vậy:

1. Dùng peak để kiểm tra một loại rủi ro kỹ thuật.
2. Dùng các chỉ số mức và quy trình phối phù hợp dự án để hỗ trợ so sánh.
3. Nghe trong ngữ cảnh ở mức nghe thoải mái, có thể dừng bất cứ lúc nào.
4. Không biến một phép đổi dB thành kết luận về thính lực hoặc an toàn y tế.

Bài không đưa ra mức âm vật lý “an toàn” cho tai nghe. Game thường không biết hiệu chuẩn loa, mức hệ điều hành hoặc thiết bị người dùng. Kiểm thử ở đây không phải đo dB SPL và không thay thế một quy trình chuyên môn khi dự án cần đánh giá đó.

### 2.3. Mốc tham chiếu phải được viết ra

Một giá trị −6 dB **gain** nghĩa là giảm tương đối ở tầng đang xét. Một giá trị −6 dBFS **sample peak** so với mốc số là mô tả mức tín hiệu, không phải vị trí thanh trượt. Thêm −6 dB gain vào tín hiệu peak −8 dBFS cho kết quả peak xấp xỉ −14 dBFS nếu tầng đó chỉ nhân gain và không có xử lý làm thay đổi peak.

Trong mixer có bộ nén, EQ, tái lấy mẫu hoặc kết hợp nhiều nguồn, phép cộng đó không thay thế phép đo cuối chuỗi. Một báo cáo tốt ghi cả vị trí đo: “sample peak sau bus SFX, trước master”, không chỉ ghi “âm đạt −14 dB”.

## 3. Điều chỉnh âm lượng bằng gain và dB

### 3.1. Công thức biên độ

Với hệ số biên độ dương `g`, mức thay đổi `d` tính theo dB là:

- `d = 20 × log10(g)`.
- `g = 10^(d / 20)`.

Số 20 xuất hiện vì đang nói tới tỉ số biên độ. Công thức dùng 10 áp dụng cho tỉ số công suất trong ngữ cảnh thích hợp. Không đổi 20 thành 10 chỉ vì tên biến là volume.

Một vài mốc hữu ích:

| dB gain | Gain tuyến tính gần đúng | Diễn giải kỹ thuật |
|---:|---:|---|
| 0 | 1 | Giữ nguyên biên độ tại tầng đó |
| −3 | 0.707946 | Giảm biên độ, không phải trừ 3 đơn vị mẫu |
| −6 | 0.501187 | Gần một nửa biên độ |
| −12 | 0.251189 | Gần một phần tư biên độ |
| +6 | 1.995262 | Gần gấp đôi biên độ; có thể cần thêm headroom |
| −60 | 0.001 | Rất nhỏ trong miền số, nhưng không phải zero |

Muốn đúng một nửa biên độ dùng gain 0.5, tương ứng khoảng −6.0206 dB. Nói “−6 dB là chia đôi” chấp nhận được như mẹo gần đúng, nhưng kiểm thử số phải dùng dung sai hoặc công thức đúng.

Gain 0 cho mẫu đầu ra bằng zero trong mô hình nhân. Logarit của zero không hữu hạn: có thể biểu diễn nó bằng `−Infinity` trong phép phân tích, nhưng dữ liệu lưu trữ nên có cờ mute riêng hoặc một quy ước rõ. Không gửi `NaN`, `Infinity` hoặc chuỗi `"-inf"` vào đường phát rồi trông chờ mọi engine tự sửa.

### 3.2. Vì sao các tầng gain nhân nhau nhưng dB cộng nhau?

Nếu nguồn được nhân `gSource`, bus được nhân `gBus` và master được nhân `gMaster`, thì:

`gTotal = gSource × gBus × gMaster`.

Với ba mức dB hữu hạn tương ứng:

`dTotal = dSource + dBus + dMaster`.

Ví dụ nguồn −6 dB, bus −3 dB, master −3 dB tạo tổng −12 dB, tương ứng gain khoảng 0.251189. Không cộng các gain tuyến tính thành 1.917; phép cộng đó mô tả một việc khác, không phải chuỗi nhân nối tiếp.

Trong dữ liệu bài học, tầng source có thể gồm:

`sourceDb = baseDb + assetTrimDb + randomOffsetDb`.

- `baseDb`: mức thiết kế cho loại sự kiện.
- `assetTrimDb`: chỉnh riêng một bản thu để tương thích với cả bộ.
- `randomOffsetDb`: biến thiên nhỏ được phép cho mỗi lần phát.

Bus và master nằm ngoài source. Nếu đã áp dụng tổng −12 dB tại source rồi tiếp tục đi qua bus −3 và master −3, mức thực sẽ là −18 dB. Đây là lỗi “đúng công thức, sai quyền sở hữu”.

### 3.3. Slider cho người dùng là một phép ánh xạ có lựa chọn

Có ít nhất hai chính sách hợp lệ cho một slider `x` trong đoạn 0..1:

- Tuyến tính theo gain: `g = x`.
- Tuyến tính theo dB trong một miền hữu hạn: `d = dMin + x × (dMax − dMin)`, rồi đổi sang gain.

Với miền −60..0 dB, vị trí giữa tạo −30 dB, gain khoảng 0.031623. Với slider tuyến tính gain, vị trí giữa tạo gain 0.5, khoảng −6.0206 dB. Hai vị trí 50% không cùng tác dụng. Không có lý do để cùng một nhãn số luôn đồng nghĩa với cùng cảm nhận.

Nếu slider phải có “tắt hoàn toàn”, dành điểm zero cho mute, còn các điểm dương ánh xạ vào miền dB đã chọn. Khi đọc cấu hình cũ, xác nhận đơn vị và phiên bản đường cong để tránh một lần cập nhật làm âm lượng thay đổi ngoài ý muốn.

Không dùng ngẫu nhiên để thay đổi lựa chọn của người dùng. Khi họ giảm SFX, offset ngẫu nhiên chỉ hoạt động trong giới hạn thiết kế dưới quyền điều khiển đó; không có nhánh “đặc biệt” tự tăng master để bù lại.

### 3.4. Chuyển mức liên tục và tiếng click

Nhảy đột ngột từ một hệ số sang hệ số khác khi dạng sóng đang khác zero có thể tạo gián đoạn. Với điều khiển liên tục, nên có ramp hoặc cơ chế làm mượt ở tầng audio, với thời gian và hành vi ngắt ramp được định nghĩa. Một đoạn `lerp` chạy theo frame render không tự chứng minh rằng đầu ra audio liên tục.

Với one-shot, có thể đặt gain trước khi bắt đầu nguồn. Với âm đang kéo dài, hỏi rõ:

- Khi kéo slider lần hai trước khi ramp kết thúc, bắt đầu từ mức hiện tại hay mục tiêu cũ?
- Mute là tắt tức thì theo yêu cầu hay fade ngắn theo chính sách đã chọn?
- Scene bị đóng có hủy automation và trả nguồn về pool không?
- Khi dùng lại voice, các đường cong cũ có còn tác động không?

Thời gian ramp không có một giá trị tối ưu cho mọi âm. Đánh giá độ trễ điều khiển, transient và khả năng người dùng dừng âm. Ví dụ lập kế hoạch ở mục 8 đặt tham số trước playback; nó không triển khai automation audio hay chứng minh không có click.

## 4. Cao độ: từ bán âm đến tỉ số phát

### 4.1. Cộng trong miền bán âm, nhân trong miền tỉ số

Trong quy ước 12 bán âm chia đều một quãng tám:

- `ratio = 2^(semitones / 12)`.
- `semitones = 12 × log2(ratio)`.
- `cents = 100 × semitones`.

| Đổi cao độ | Tỉ số gần đúng | Với bản thu dài 0.30 s, thời lượng phát theo tốc độ này |
|---:|---:|---:|
| −12 bán âm | 0.5 | 0.60 s |
| −1 bán âm | 0.943874 | 0.317839 s |
| 0 | 1 | 0.30 s |
| +1 bán âm | 1.059463 | 0.283162 s |
| +12 bán âm | 2 | 0.15 s |

Cột cuối dùng mô hình đổi tốc độ thông thường, không phải xử lý giữ thời lượng. Công thức là `Toutput = Tsource / ratio` nếu ratio giữ cố định. Với ratio thay đổi theo thời gian, phải xét sự tiến triển của playhead thay vì lấy một giá trị đại diện chia một lần.

Tăng +3 bán âm rồi +4 bán âm cho tổng +7 bán âm. Trong miền tỉ số, hai hệ số nhân nhau. Không cộng 1.189207 và 1.259921 để tìm kết quả cuối.

### 4.2. Tại sao ±10% playback ratio không đối xứng về cao độ?

Dải 0.9..1.1 trông đối xứng quanh 1 theo số học, nhưng nghịch đảo của 1.1 là khoảng 0.909091, không phải 0.9. Vì cao độ theo logarit, hai phía có độ lệch bán âm khác nhau.

Nếu ý đồ là ±0.7 bán âm, lấy số trong miền −0.7..+0.7 rồi đổi sang ratio. Dải tỉ số xấp xỉ 0.960373..1.041262, hai đầu là nghịch đảo nhau. Nếu ý đồ thực sự là giới hạn tốc độ trong một dải tuyến tính, có thể lấy mẫu ratio trực tiếp, nhưng phải gọi đúng tên chính sách.

Tương tự, ngẫu nhiên đồng đều trong dB không phải ngẫu nhiên đồng đều trong gain. Trung điểm dB tương ứng trung bình hình học của gain hai đầu. Chọn miền lấy mẫu dựa vào ý đồ thiết kế, không chỉ vì hàm random tiện nhận hai số.

### 4.3. Cao độ không chỉ là một biến “cho bớt lặp”

Đổi tốc độ cũng dịch cấu trúc thời gian, transient, độ dài đuôi âm và phổ của bản thu. Với tiếng lá ngắn, một dải nhỏ có thể phù hợp. Với giọng nói, giai điệu hoặc âm hiệu quy định một nốt rõ ràng, biến thiên đó có thể phá thông tin hoặc nhận dạng.

Trước khi cho random pitch vào một cue, xác nhận:

1. Cue có gắn với giai điệu, nhịp hoặc lời thoại cần bảo toàn không?
2. Thời lượng dài hơn ở đầu dải thấp có vượt cửa sổ hoạt ảnh hoặc voice budget không?
3. Mẫu sau resampling có phát sinh peak cao hơn peak đọc từ file gốc không?
4. Có một tầng khác đã thay pitch, chẳng hạn hiệu ứng toàn cục hoặc xử lý không gian không?
5. Trên thiết bị mục tiêu, đầu dải thấp/cao có tạo hiện tượng nghe khó chịu hoặc mất nét không?

Một thông số ratio trong giới hạn engine vẫn có thể không đạt ý đồ thẩm mỹ. Tính hợp lệ của API và tính phù hợp của âm thanh là hai cổng khác nhau.

### 4.4. Tránh nhân đôi cao độ ở lớp kết nối

Nếu kế hoạch chứa ratio tính từ bán âm, có hai cách biểu diễn tương đương ở một backend hỗ trợ cả hai kiểu:

- Đặt playback ratio đã tính và detune bằng zero.
- Đặt ratio nền bằng 1 và chuyển bán âm sang cents cho detune.

Không đặt cả ratio đã đổi **và** detune cùng một độ lệch. Khi hai điều khiển cùng góp vào tốc độ, kết quả có thể thành gấp đôi khoảng bán âm dự kiến. [Đặc tả Web Audio](https://www.w3.org/TR/webaudio-1.0/#AudioBufferSourceNode) mô tả quan hệ ghép của các tham số đó; lớp kết nối cần chỉ ra bên nào sở hữu độ lệch.

## 5. Thiết kế biến thể: dữ liệu tốt trước, ngẫu nhiên sau

### 5.1. Bộ biến thể phải cùng một chức năng nghe

Giả sử cue `leaf.place` có ba bản thu:

| ID | Trọng số | Trim riêng | Thời lượng gốc | Peak bound khai báo |
|---|---:|---:|---:|---:|
| leaf-a | 5 | 0 dB | 0.28 s | 0.4 |
| leaf-b | 3 | −1 dB | 0.30 s | 0.4 |
| leaf-c | 2 | −0.5 dB | 0.26 s | 0.4 |

Các số trên là dữ kiện học tập tự đặt, không phải phép đo bản thu thật. Trong sản phẩm, phải có tài nguyên, quyền sử dụng, quy trình biên tập và kiểm tra. Cả ba cần truyền đạt cùng sự kiện “lá đã được đặt”, không để một bản nghe như lỗi và một bản nghe như thành công đặc biệt.

Trước khi thêm random, nghe từng bản ở mức kiểm tra đã thống nhất, rà đoạn im lặng đầu/cuối, các click cắt file, sắc thái quá khác và mức chênh lệch. Trim không nhất thiết làm peak bằng nhau; nó là quyết định phối được kiểm chứng, không phải cuộc thi đưa mọi file tới cùng đỉnh.

Không ép cùng một bộ biến thể cho mọi vật liệu. Lá, gỗ và mặt kính có thể cần bộ khác nhau. Nhãn vật liệu và trạng thái gameplay chọn nhóm hợp lệ trước; ngẫu nhiên chỉ chọn bên trong nhóm đã đúng ngữ cảnh.

### 5.2. Ba cơ chế khác nhau

- **Chọn bản thu:** đổi cấu trúc âm chi tiết bằng một asset khác.
- **Lệch mức:** thay hệ số biên độ trong một dải nhỏ.
- **Lệch cao độ:** thay ratio hoặc tham số pitch theo miền đã duyệt.

Kết hợp cả ba không có nghĩa cần dải rộng. Chúng có thể cộng hưởng: bản B vốn có transient sắc hơn, lại trúng mức cao và pitch cao, làm sự khác biệt lớn hơn dự tính. Kiểm thử góc dải quan trọng không kém vài lần nghe ngẫu nhiên.

Hãy có chế độ debug khóa từng nguồn biến thiên. Ví dụ phát lần lượt A/B/C ở zero jitter, rồi cố định A và thay các đầu dải mức, rồi mới thay pitch. Nếu bật tất cả từ đầu, khi có âm bất thường sẽ khó biết lỗi thuộc asset, gain, cao độ hay lựa chọn ngẫu nhiên.

### 5.3. Trọng số là tỉ lệ tương đối

Với trọng số 5, 3, 2 và tổng 10, nếu mọi lựa chọn hợp lệ và không có tránh lặp:

- A có xác suất mô hình 5/10.
- B có xác suất mô hình 3/10.
- C có xác suất mô hình 2/10.

Nhân mọi trọng số với cùng một hệ số dương không thay đổi phân bố lý tưởng. Trọng số zero loại biến thể khỏi lựa chọn; trọng số âm là lỗi dữ liệu, không phải “cực hiếm”. Khi tất cả trọng số hợp lệ đều bằng zero, phải skip hoặc dùng fallback đã định nghĩa, không chia zero và không chọn ngẫu nhiên một phần tử bất kỳ.

Trong phần cài đặt, dùng các khoảng nửa kín trên một số `u` thuộc [0,1):

- A ứng với [0,0.5).
- B ứng với [0.5,0.8).
- C ứng với [0.8,1).

Điểm 0.5 thuộc B, không thuộc A. Dùng `<` thay vì `<=` ở so sánh tích lũy để tránh một biên nhận hai định nghĩa. Giá trị `u = 1` bị từ chối, không âm thầm ép về phần tử cuối để che một RNG sai hợp đồng.

Đây là phân bố mô hình liên tục; một bộ sinh số hữu hạn lấy mẫu trên một lưới hữu hạn. Không hứa từng tỷ lệ thập phân sẽ xuất hiện chính xác trong một chuỗi ngắn.

### 5.4. Tránh lặp liên tiếp thay đổi phân bố

Nếu vừa chọn A và còn B/C khả dụng, loại A rồi chuẩn hóa lại trọng số:

- B có xác suất điều kiện 3/(3+2) = 0.6.
- C có xác suất điều kiện 2/(3+2) = 0.4.

Sau B, tập ứng viên lại là A/C. Không có một bảng 50%/30%/20% cố định áp cho mọi lượt nữa. Một chuỗi không được lặp liên tiếp cũng không độc lập: biết lượt trước sẽ làm thay đổi dự đoán lượt sau.

Với đúng mô hình loại duy nhất phần tử trước, có ít nhất hai lựa chọn, mọi trọng số dương và tập không đổi, tần suất dài hạn lý tưởng tỉ lệ với `w_i × (W − w_i)`. Trong bộ 5:3:2, các tử số là 25, 21, 16, tổng 62. Tỷ lệ dài hạn xấp xỉ 40.32%, 33.87%, 25.81%, không phải 50%, 30%, 20%. Đây là phân tích của mô hình bài học; không dùng công thức này cho shuffle bag, lịch sử nhiều bước hoặc pool thay đổi.

Có thể kiểm tra quan hệ cân bằng cho hai lựa chọn i và j: khối lượng chuyển từ i sang j tỉ lệ với `w_i × (W−w_i) × w_j/(W−w_i) = w_i × w_j`, đối xứng với chiều ngược. Giải thích này cũng cho thấy vì sao việc giữ trọng số thiết kế và thêm tránh lặp không bảo toàn mọi tỷ lệ cũ.

Nếu chỉ còn một biến thể sẵn sàng có trọng số dương, chính sách bài là **cho phép lặp biến thể đó**. Nó ưu tiên phản hồi còn dùng được hơn yêu cầu đa dạng vốn không khả thi. Không viết vòng `while` chọn lại cho tới khi khác: với một lựa chọn, vòng đó không thể kết thúc.

### 5.5. Không phải mọi cơ chế đa dạng đều là weighted random

Shuffle bag cho vào một túi rồi lấy dần thường phù hợp khi cần phân bố gần đúng theo từng đợt, nhưng tạo trạng thái và nhịp khác. Một chu trình A/B/C không ngẫu nhiên vẫn có thể ít lặp hơn chọn độc lập. Lịch sử tránh hai hoặc ba lần gần nhất có thể làm cạn tập nhỏ.

Chọn cơ chế theo nhu cầu:

| Nhu cầu | Cơ chế có thể dùng | Đổi lại |
|---|---|---|
| Dễ dự đoán xác suất mỗi lượt | Weighted independent | Có thể lặp ngay |
| Không cùng asset hai lần liên tiếp | Loại asset vừa chọn, rồi weighted | Tỷ lệ dài hạn thay đổi |
| Gần đủ bộ trước khi quay lại | Shuffle bag | Có trạng thái túi và quy luật cục bộ |
| Bảo toàn chuỗi âm nhạc có nhịp | Sequence có thiết kế | Không còn là chọn tự do |
| Hai bản ghi mô tả cùng hành động nhưng khác vật liệu | Lọc ngữ cảnh rồi chọn | Phải có metadata đáng tin |

Không cần dùng cơ chế phức tạp hơn chỉ để gọi nó là “ngẫu nhiên tự nhiên”. Một bộ ba asset phù hợp, mức vừa phải và log rõ thường có giá trị hơn một thuật toán khó kiểm thử.

## 6. Kiến trúc sự kiện và trạng thái ngẫu nhiên

### 6.1. Sinh biến thể một lần cho một lần phát

Sự kiện `leaf.place` được gameplay xác nhận. Tầng âm thanh đọc cấu hình và tài nguyên sẵn sàng, chọn một bản và tham số, rồi chuyển kế hoạch sang backend. Không gọi lại random mỗi frame trong khi cùng một one-shot đang phát: điều đó có thể làm gain hoặc pitch rung liên tục và tiêu thụ trạng thái ngẫu nhiên phụ thuộc FPS.

Một kế hoạch tối thiểu lưu:

- ID cue và ID biến thể.
- Gain nguồn hoặc dB nguồn, kèm quy ước bus/master.
- Ratio phát hoặc bán âm theo quyền sở hữu đã thống nhất.
- Dải cấu hình, phiên bản cấu hình và quyết định mute/skip.
- Danh tính sự kiện hoặc thứ tự sự kiện khi cần điều tra lặp.
- Dữ liệu cần tái hiện lựa chọn; không thu âm người dùng hay dữ liệu riêng tư không cần thiết.

Sơ đồ dưới minh họa ranh giới điều khiển. Nó không mô phỏng mixer chạy mẫu âm thanh.

```mermaid
flowchart TD
  A["Sự kiện đặt lá đã được gameplay xác nhận"] --> B["Kiểm tra dữ liệu và đơn vị"]
  B --> C{"Người dùng đã mute?"}
  C -- "Có" --> D["Skip, không tiêu thụ số ngẫu nhiên"]
  C -- "Không" --> E["Lọc asset sẵn sàng và trọng số dương"]
  E --> F{"Có ứng viên?"}
  F -- "Không" --> G["Skip có lý do, không đổi asset trước"]
  F -- "Có" --> H["Áp dụng tránh lặp nếu khả thi"]
  H --> I["Rút ba số: asset, dB, bán âm"]
  I --> J["Tạo kế hoạch có gain và ratio hữu hạn"]
  J --> K["Backend đặt tham số rồi lên lịch phát"]
  K --> L["Log kết quả và giải phóng voice đúng vòng đời"]
```

### 6.2. Một stream ngẫu nhiên không nên điều khiển cả khu vườn

Nếu cây lớn lên, phần thưởng và âm thanh dùng chung một RNG toàn cục, việc tắt tiếng có thể làm chuỗi số gameplay thay đổi. Người dùng điều chỉnh một thiết lập trình bày mà kết quả trò chơi đổi theo là một ranh giới thiết kế không tốt.

Trong nguyên mẫu, dùng stream riêng cho biến thể âm thanh, hoặc suy ra lựa chọn từ một khóa sự kiện đã ổn định theo một thiết kế phù hợp. Ví dụ chạy được dùng LCG 32 bit riêng, chỉ để kiểm thử tái hiện kế hoạch. Nó không phải RNG mật mã và không phải bảo đảm chống gian lận.

Ngay cả khi tách stream, “cùng seed” chỉ đủ khi cấu hình, thứ tự pool, tập tài nguyên sẵn sàng, chuỗi sự kiện và chính sách tiêu thụ RNG đều giống nhau. Nếu sửa trọng số hoặc thay thứ tự các bản thu, seed cũ có thể tạo chuỗi khác. Để điều tra lỗi khó tái hiện, ghi trực tiếp lựa chọn và tham số đã quyết định thường rõ hơn chỉ ghi seed.

### 6.3. Hợp đồng tiêu thụ số ngẫu nhiên

Mô hình bài cố định ba lần lấy số cho một kế hoạch `play`: chọn asset, offset dB, offset bán âm. Kể cả khi độ rộng jitter bằng zero, vẫn tiêu thụ hai số tương ứng. Skip vì mute hoặc không có ứng viên không tiêu thụ số nào. Dữ liệu không hợp lệ bị từ chối trước khi lấy số.

Chính sách này không phải chuẩn chung của mọi engine. Nó là hợp đồng giúp kiểm thử và lý giải thay đổi. Nếu dùng stream toàn cục, ngay cả skip không lấy số cũng có thể thay đổi sự tương ứng giữa sự kiện và chuỗi số; cần ghi nhận điều đó khi replay.

RNG trả giá trị sai có thể làm một kế hoạch lỗi sau khi đã lấy một phần số. Không “thử lại vô hạn” và mong seed vẫn tái hiện như trước. Trong sản phẩm, ngăn lỗi ở cổng RNG, ghi lý do và dùng chính sách phục hồi hữu hạn.

### 6.4. “Đã chọn” không đồng nghĩa “đã nghe”

Bộ lập kế hoạch không biết backend có được phép phát không, tài nguyên đã bị giải phóng chưa, voice bị cắt hay thiết bị đổi giữa chừng. Trong ca học tập, trạng thái `previous` theo kế hoạch đã được chấp nhận; nó không phải cảm biến cho biết người dùng thật sự nghe asset nào.

Tích hợp có thể chọn cập nhật lịch sử sau khi backend xác nhận lịch phát. Khi đó phải quy định rõ thất bại có thay đổi RNG và lịch sử không. Tránh hứa “không bao giờ nghe hai bản giống nhau liên tiếp” chỉ vì hai lệnh kế hoạch liên tiếp khác nhau: một lệnh giữa chúng có thể không phát được.

Với game nhiều người, việc mọi máy phát cùng đúng biến thể thường không cần thiết nếu âm chỉ mang tính trình bày. Nếu một cue cần tái hiện thống nhất, chọn hợp đồng cụ thể và giữ tác động gameplay độc lập với quyết định có phát âm hay không.

## 7. Sản phẩm mẫu: tiếng đặt lá trong nhà kính

### 7.1. Đầu vào và ràng buộc

Dùng đúng bộ asset A/B/C ở mục 5.1. Cấu hình cue:

- `baseDb = −6`.
- `jitterDb = 1.5`, phân bố đồng đều trong dải nửa kín [−1.5,+1.5).
- `busDb = −3`, `masterDb = −3`.
- `baseSemitones = 0`, `jitterSemitones = 0.7`.
- Ratio cho phép từ 0.8 tới 1.25; toàn bộ dải thiết kế phải nằm trong đó.
- Tránh lặp trực tiếp nếu có hơn một asset sẵn sàng có trọng số dương.
- Không tự bật lại âm khi người dùng đã mute.
- Tối đa bốn nguồn loại này đồng thời trong phép tính ngân sách minh họa.

Nguồn asset không được tải hoặc phát trong ví dụ. `peak = 0.4` là một **bound đầu vào của mô hình**, giả sử còn đúng sau biến đổi phát. Nếu chỉ đo peak file gốc nhưng resampling gây overshoot, không được dùng kết quả số này để khẳng định peak thực tế chắc chắn nhỏ hơn.

### 7.2. Tính trước các góc dải

Trong trường hợp mức lớn nhất, asset A có trim 0, jitter tiến sát +1.5 dB:

`totalDb ≤ −6 + 0 + 1.5 − 3 − 3 = −10.5 dB`.

Lấy đầu trên đóng để có một bound bảo thủ dù bộ sinh không trả đúng đầu đó. Gain xấp xỉ 0.298538. Với bound peak nguồn 0.4, bound sau chuỗi gain của một nguồn là khoảng 0.119415.

Nếu bốn nguồn cùng đạt bound và cộng đồng pha theo chiều bất lợi nhất:

`peakSumBound ≤ 4 × 0.4 × 10^(−10.5/20) ≈ 0.477661`.

Ngân sách dự án trong bài là peak bound không quá 0.5 tại vị trí cuối chuỗi mô hình. Bốn nguồn đạt; năm nguồn có bound khoảng 0.597077 nên không đạt **ngân sách 0.5**, dù con số đó vẫn nhỏ hơn 1. Không gọi kết quả “chắc chắn clipping”: nó là vi phạm một khoảng dự phòng tự đặt, không phải đo waveform thật.

Không lấy tổng dB của bốn nguồn để tìm mức cộng. dB của các tầng nối tiếp được cộng; tín hiệu nhiều nguồn đồng thời phải tổng hợp trong miền mẫu hoặc dùng một bound phù hợp. Với bốn bản cùng biên độ và hoàn toàn đồng pha, biên độ có thể gấp bốn; với tín hiệu khác nhau, mức thực phụ thuộc thời gian và tương quan.

### 7.3. Đầu ra dự kiến của một lựa chọn khóa số

Khóa ba số ngẫu nhiên lần lượt thành 0.9, 0.5, 0.5, không có asset trước:

1. 0.9 chọn C trong khoảng [0.8,1).
2. 0.5 cho offset dB bằng zero.
3. 0.5 cho bán âm bằng zero, ratio 1.
4. Source dB là −6.5; cộng bus/master thành −12.5 dB.
5. Gain tổng khoảng 0.237137; thời lượng vẫn 0.26 s.

Ca này cố ý không phụ thuộc seed, giúp kiểm tra lớp số học và mapping riêng với bộ RNG. Nó không chứng minh file C nghe tốt; muốn kiểm tra đó phải có file và phép nghe.

**Sản phẩm bàn giao của ca:** Bộ lập kế hoạch hoàn chỉnh ở mục 8 nhận pool, config, RNG, lịch sử và mute; trả một kế hoạch `play` hoặc `skip` có lý do. Với đầu vào khóa ở trên, đầu ra số phải khớp mục 7.3; toàn bộ chương trình còn phải in đúng JSON ở mục 8.1 và vượt các assertion. Đây là đầu ra điều khiển có thể chạy lại, chưa phải âm thanh đã dựng hoặc đã nghe.

### 7.4. Vì sao chọn kiến trúc này?

- **Dùng bán âm cho jitter pitch:** dải hai phía có ý nghĩa khoảng cao độ đối xứng, thay vì phần trăm ratio đối xứng về số học.
- **Tách trim khỏi random:** bản B hơi khác mức có thể sửa một cách bền vững, không trông chờ random bù lại.
- **Tách source/bus/master:** kế hoạch chứa số để chẩn đoán, nhưng backend không nhân lại các tầng đã sở hữu bởi mixer.
- **Lọc ứng viên trước tránh lặp:** asset chưa sẵn sàng không được chọn chỉ vì nó giúp lịch sử trông đa dạng.
- **Có fallback một ứng viên:** tránh vòng chọn lại không kết thúc.
- **Tính bound trước khi chạy:** thấy được giới hạn đồng thời thuộc phạm vi nào; không dùng limiter để che mọi tăng mức vô hạn.

### 7.5. Ngoại lệ cần có kết quả rõ

Nếu tất cả asset không sẵn sàng, trả `skip/NO_ELIGIBLE_VARIANT`, không đổi lịch sử. Nếu một asset còn sẵn sàng, phát nó dù bằng asset trước. Nếu cấu hình chứa trọng số âm hoặc dải pitch không nằm trong ratio cho phép, báo lỗi cấu hình; đừng âm thầm đổi dữ liệu để tiếp tục.

Một lỗi dữ liệu trong công cụ phát triển có thể dừng kiểm thử ngay. Trong bản phát hành, cổng tiếp nhận cần chính sách không làm sập game, chẳng hạn bỏ cue sai, ghi log có giới hạn và giữ phản hồi trực quan. Hai lớp không mâu thuẫn: phát hiện nghiêm trong mô hình, xử lý ổn định ở biên sản phẩm.

## 8. Ví dụ chạy được: bộ lập kế hoạch biến thể thuần JavaScript

Mã dưới chạy với Node.js và không cần thư viện ngoài. Chép toàn bộ khối vào `audio-variation.cjs`, chạy `node audio-variation.cjs`. Nó chỉ lập kế hoạch và kiểm tra số học, không mở thiết bị âm thanh, không tải asset và không tạo thêm âm trong lúc kiểm thử.

Các giới hạn dữ liệu là chính sách của ví dụ: pool 1..64 phần tử, trọng số hữu hạn không âm không quá một triệu, gain dB trong miền số học của hàm, cue chỉ phát tiến. Chúng không mô tả đầy đủ giới hạn của một engine cụ thể. Chỉ dùng các entry đã qua validator khi gọi các helper cấp thấp như `pickWeighted`.

```javascript
"use strict";

// Node.js: save this entire block as audio-variation.cjs, then run node.
// Pure control-plan example: it does NOT load or play audio.
let checks = 0;
function check(ok, label) {
  checks++;
  if (!ok) throw new Error("CHECK FAILED: " + label);
}
function near(a, b, eps = 1e-10) {
  return Math.abs(a - b) <= eps * Math.max(1, Math.abs(a), Math.abs(b));
}
function raises(fn) {
  try { fn(); return false; } catch { return true; }
}
function finite(x, name) {
  if (typeof x !== "number" || !Number.isFinite(x))
    throw new TypeError(name + " must be finite");
  return x;
}
function within(x, lo, hi, name) {
  finite(x, name);
  if (x < lo || x > hi) throw new RangeError(name + " out of project range");
  return x;
}
function dbToGain(db) {
  // Project numerical contract, NOT an engine-wide API limit.
  within(db, -240, 60, "db");
  return 10 ** (db / 20);
}
function gainToDb(gain) {
  finite(gain, "gain");
  if (gain < 0) throw new RangeError("gain must be nonnegative");
  return gain === 0 ? -Infinity : 20 * Math.log10(gain);
}
function semitonesToRatio(semitones) {
  within(semitones, -24, 24, "semitones");
  return 2 ** (semitones / 12);
}
function ratioToSemitones(ratio) {
  finite(ratio, "ratio");
  if (ratio <= 0) throw new RangeError("ratio must be positive");
  return 12 * Math.log2(ratio);
}
function makeRng(seed) {
  if (!Number.isInteger(seed) || seed < 0 || seed > 0xffffffff)
    throw new RangeError("seed must be uint32");
  let state = seed >>> 0;
  return function next() {
    state = (Math.imul(1664525, state) + 1013904223) >>> 0;
    return state / 4294967296; // [0, 1), never 1.
  };
}
function unit(rng) {
  const u = rng();
  if (typeof u !== "number" || !Number.isFinite(u) || u < 0 || u >= 1)
    throw new RangeError("RNG must return [0, 1)");
  return u;
}
function validatePool(pool) {
  if (!Array.isArray(pool) || pool.length === 0 || pool.length > 64)
    throw new RangeError("pool size must be 1..64");
  const ids = new Set();
  for (const a of pool) {
    if (!a || typeof a.id !== "string" || a.id.length === 0 || ids.has(a.id))
      throw new TypeError("variant ids must be nonempty and unique");
    ids.add(a.id);
    within(a.weight, 0, 1e6, "weight");
    within(a.trimDb, -12, 12, "trimDb");
    within(a.peak, Number.MIN_VALUE, 1, "peak");
    within(a.duration, 0.001, 60, "duration");
    if (typeof a.ready !== "boolean") throw new TypeError("ready must be boolean");
  }
}
function validateConfig(c) {
  if (!c || typeof c !== "object") throw new TypeError("config required");
  within(c.baseDb, -60, 0, "baseDb");
  within(c.jitterDb, 0, 3, "jitterDb");
  within(c.busDb, -60, 0, "busDb");
  within(c.masterDb, -60, 0, "masterDb");
  within(c.baseSemitones, -12, 12, "baseSemitones");
  within(c.jitterSemitones, 0, 2, "jitterSemitones");
  within(c.minRatio, 0.25, 4, "minRatio");
  within(c.maxRatio, 0.25, 4, "maxRatio");
  if (c.minRatio > c.maxRatio) throw new RangeError("reversed ratio range");
  if (typeof c.avoidRepeat !== "boolean") throw new TypeError("avoidRepeat boolean");
  const lo = semitonesToRatio(c.baseSemitones - c.jitterSemitones);
  const hi = semitonesToRatio(c.baseSemitones + c.jitterSemitones);
  if (lo < c.minRatio || hi > c.maxRatio)
    throw new RangeError("entire pitch range must fit the approved ratio range");
}
function candidates(pool, previous, avoidRepeat) {
  let eligible = pool.filter(a => a.ready && a.weight > 0);
  if (avoidRepeat && eligible.length > 1 && eligible.some(a => a.id === previous))
    eligible = eligible.filter(a => a.id !== previous);
  return eligible;
}
function pickWeighted(eligible, u) {
  // Caller already validates pool; explicit u is useful for boundary tests.
  within(u, 0, 1, "u");
  if (u === 1 || eligible.length === 0) throw new RangeError("bad pick input");
  const total = eligible.reduce((s, a) => s + a.weight, 0);
  const target = u * total;
  let cumulative = 0;
  for (const a of eligible) {
    cumulative += a.weight;
    if (target < cumulative) return a;
  }
  // Floating-point last-boundary fallback, not rejection sampling.
  return eligible[eligible.length - 1];
}
function planVariant(pool, c, rng, previous = null, muted = false) {
  validatePool(pool);
  validateConfig(c);
  if (typeof rng !== "function") throw new TypeError("rng required");
  if (previous !== null && typeof previous !== "string") throw new TypeError("previous");
  if (typeof muted !== "boolean") throw new TypeError("muted");
  if (muted) return { kind: "skip", reason: "MUTED", previous, draws: 0 };
  const eligible = candidates(pool, previous, c.avoidRepeat);
  if (eligible.length === 0)
    return { kind: "skip", reason: "NO_ELIGIBLE_VARIANT", previous, draws: 0 };
  // Fixed consumption: one draw for variant, one for dB, one for semitones.
  const random = [unit(rng), unit(rng), unit(rng)];
  const a = pickWeighted(eligible, random[0]);
  const jitterDb = (2 * random[1] - 1) * c.jitterDb;
  const semitones = c.baseSemitones + (2 * random[2] - 1) * c.jitterSemitones;
  const ratio = semitonesToRatio(semitones);
  const sourceDb = c.baseDb + a.trimDb + jitterDb;
  const totalDb = sourceDb + c.busDb + c.masterDb;
  return {
    kind: "play", id: a.id, previous: a.id, draws: 3, random,
    jitterDb, semitones, ratio, sourceDb, totalDb,
    sourceGain: dbToGain(sourceDb),
    busGain: dbToGain(c.busDb), masterGain: dbToGain(c.masterDb),
    totalGain: dbToGain(totalDb),
    duration: a.duration / ratio,
    peakBound: a.peak * dbToGain(totalDb)
  };
}
function worstPeakBound(pool, c, concurrent) {
  validatePool(pool);
  validateConfig(c);
  if (!Number.isInteger(concurrent) || concurrent < 0 || concurrent > 64)
    throw new RangeError("concurrent must be 0..64");
  const eligible = pool.filter(a => a.ready && a.weight > 0);
  const peak = Math.max(0, ...eligible.map(a =>
    a.peak * dbToGain(c.baseDb + a.trimDb + c.jitterDb + c.busDb + c.masterDb)));
  // Assumes the stated source peak bounds survive playback/resampling.
  return concurrent * peak;
}

const pool = [
  { id: "leaf-a", weight: 5, trimDb: 0, peak: 0.4, duration: 0.28, ready: true },
  { id: "leaf-b", weight: 3, trimDb: -1, peak: 0.4, duration: 0.30, ready: true },
  { id: "leaf-c", weight: 2, trimDb: -0.5, peak: 0.4, duration: 0.26, ready: true }
];
const config = {
  baseDb: -6, jitterDb: 1.5, busDb: -3, masterDb: -3,
  baseSemitones: 0, jitterSemitones: 0.7,
  minRatio: 0.8, maxRatio: 1.25, avoidRepeat: true
};

// Numerical contracts and rejection behavior.
check(near(dbToGain(0), 1), "unity gain");
check(near(dbToGain(-6), 0.5011872336272722), "-6 dB");
check(near(gainToDb(0.5), -6.020599913279624), "half amplitude");
check(gainToDb(0) === -Infinity, "mute sentinel");
check(near(semitonesToRatio(12), 2), "octave up");
check(near(semitonesToRatio(-12), 0.5), "octave down");
check(near(ratioToSemitones(1.5), 7.019550008653875), "ratio conversion");
for (let i = 0; i <= 600; i++) {
  const d = -120 + i / 5;
  check(near(gainToDb(dbToGain(d)), d), "dB round trip");
}
for (let i = 0; i <= 480; i++) {
  const s = -24 + i / 10;
  check(near(ratioToSemitones(semitonesToRatio(s)), s), "pitch round trip");
}
for (const bad of [NaN, Infinity, -Infinity, "0", null]) {
  check(raises(() => dbToGain(bad)), "invalid dB");
  check(raises(() => semitonesToRatio(bad)), "invalid semitone");
}
check(raises(() => gainToDb(-1)), "negative gain");
check(raises(() => ratioToSemitones(0)), "zero ratio");
check(raises(() => unit(() => 1)), "RNG endpoint");
check(raises(() => makeRng(-1)), "bad seed");
check(raises(() => planVariant(pool, { ...config, jitterDb: -1 }, makeRng(1))), "bad config");
check(raises(() => planVariant(pool, { ...config, maxRatio: 1 }, makeRng(1))), "range mismatch");
check(raises(() => planVariant([{ ...pool[0], weight: -1 }], config, makeRng(1))), "bad weight");
check(raises(() => planVariant([pool[0], pool[0]], config, makeRng(1))), "duplicate id");

// Weighted intervals for pool weights 5:3:2 are [0,.5), [.5,.8), [.8,1).
for (const [u, id] of [[0, "leaf-a"], [0.499999, "leaf-a"],
  [0.5, "leaf-b"], [0.799999, "leaf-b"], [0.8, "leaf-c"], [0.999999, "leaf-c"]])
  check(pickWeighted(pool, u).id === id, "weighted boundary");
const afterA = candidates(pool, "leaf-a", true);
check(near(afterA[0].weight / 5, 0.6), "conditional B probability");
check(pickWeighted(afterA, 0.599999).id === "leaf-b", "conditional left");
check(pickWeighted(afterA, 0.6).id === "leaf-c", "conditional boundary");
check(candidates(pool, "missing", true).length === 3, "stale previous");
check(candidates([pool[0]], "leaf-a", true).length === 1, "single variant fallback");

// Skips consume no random values and do not replace the previous id.
let consumed = 0;
const counted = () => { consumed++; return 0.5; };
const muted = planVariant(pool, config, counted, "leaf-a", true);
check(muted.kind === "skip" && muted.previous === "leaf-a", "mute skip");
check(consumed === 0, "mute consumes zero");
const unavailable = pool.map(a => ({ ...a, ready: false }));
const missing = planVariant(unavailable, config, counted, "leaf-a");
check(missing.reason === "NO_ELIGIBLE_VARIANT", "unavailable skip");
check(consumed === 0, "missing consumes zero");
const zeroWeight = pool.map(a => ({ ...a, weight: 0 }));
check(planVariant(zeroWeight, config, counted).kind === "skip", "zero-weight skip");
check(consumed === 0, "zero weight consumes zero");
const center = planVariant([pool[0]], config, counted, "leaf-a");
check(consumed === 3 && center.draws === 3, "play consumes three");
check(center.id === "leaf-a" && near(center.semitones, 0), "single center result");

// Deterministic replay of PLANS under identical config, pool and input sequence.
const rngA = makeRng(2026), rngB = makeRng(2026);
let previousA = null, previousB = null;
let minGain = Infinity, maxGain = -Infinity;
const totals = Object.fromEntries(pool.map(a => [a.id, 0]));
for (let i = 0; i < 1000; i++) {
  const a = planVariant(pool, config, rngA, previousA);
  const b = planVariant(pool, config, rngB, previousB);
  check(JSON.stringify(a) === JSON.stringify(b), "same-seed plan");
  check(a.id !== previousA, "no immediate repeat");
  check(a.jitterDb >= -1.5 && a.jitterDb < 1.5, "dB interval");
  check(a.semitones >= -0.7 && a.semitones < 0.7, "semitone interval");
  check(a.ratio >= config.minRatio && a.ratio <= config.maxRatio, "ratio limit");
  check(near(a.sourceGain * a.busGain * a.masterGain, a.totalGain), "stage ownership");
  const asset = pool.find(x => x.id === a.id);
  check(near(a.duration * a.ratio, asset.duration), "rate-duration contract");
  check(a.peakBound <= worstPeakBound(pool, config, 1) + 1e-12, "single peak bound");
  totals[a.id]++;
  minGain = Math.min(minGain, a.totalGain);
  maxGain = Math.max(maxGain, a.totalGain);
  previousA = a.previous; previousB = b.previous;
}
for (const id of Object.keys(totals)) check(totals[id] > 0, "all variants visited");
const bound4 = worstPeakBound(pool, config, 4);
const bound5 = worstPeakBound(pool, config, 5);
check(bound4 <= 0.5, "four-source project headroom budget");
check(bound5 > 0.5, "fifth source fails project budget");
check(worstPeakBound(unavailable, config, 4) === 0, "no active candidate bound");
check(worstPeakBound(pool, config, 0) === 0, "zero concurrency bound");

const fixedValues = [0.9, 0.5, 0.5];
const sample = planVariant(pool, config, () => fixedValues.shift(), null);
const rounded = x => Number(x.toFixed(6));
console.log(JSON.stringify({
  example: { id: sample.id, totalDb: sample.totalDb,
    totalGain: rounded(sample.totalGain), ratio: rounded(sample.ratio),
    duration: rounded(sample.duration) },
  bound4: rounded(bound4), bound5: rounded(bound5),
  totals, observedGainRange: [rounded(minGain), rounded(maxGain)], checks
}, null, 2));
```

### 8.1. Kết quả đối chiếu

Khối mã in kết quả sau, làm tròn một số đại lượng tới sáu chữ số thập phân:

```json
{
  "example": {
    "id": "leaf-c",
    "totalDb": -12.5,
    "totalGain": 0.237137,
    "ratio": 1,
    "duration": 0.26
  },
  "bound4": 0.477661,
  "bound5": 0.597077,
  "totals": {
    "leaf-a": 406,
    "leaf-b": 330,
    "leaf-c": 264
  },
  "observedGainRange": [
    0.188478,
    0.298533
  ],
  "checks": 9133
}
```

Các con số đếm A/B/C chỉ mô tả chuỗi 1.000 kế hoạch với seed 2026 và cấu hình đã ghi. Không xem 406/330/264 là định nghĩa xác suất hay chỉ tiêu buộc mọi lần chạy ngắn phải đạt. Đổi seed có thể đổi số đếm. Kiểm thử không buộc histogram ngắn phải khớp một tỷ lệ lý tưởng.

`observedGainRange` là khoảng gain **đã gặp** trong chuỗi, không phải toàn miền hợp lệ. Bound lý thuyết phải tính từ dữ liệu và dải cấu hình, không suy ra bằng cách lấy giá trị lớn nhất của một lần chạy ngẫu nhiên rồi hy vọng tương lai không vượt.

### 8.2. Kiểm thử đã chứng minh điều gì?

Các assertion kiểm tra:

- Công thức đổi gain/dB và bán âm/ratio trên các lưới số đã chọn.
- Từ chối các kiểu dữ liệu và miền không hợp lệ được liệt kê.
- Đúng biên của các khoảng trọng số và chuẩn hóa có điều kiện sau A.
- Một ứng viên vẫn có kết quả hữu hạn; tất cả zero hoặc không ready thì skip.
- Mute/skip không tiêu thụ RNG; một kế hoạch play tiêu thụ ba giá trị.
- Cùng seed, pool, cấu hình và chuỗi lời gọi tạo cùng **kế hoạch**.
- Không lặp ngay khi còn đủ lựa chọn; tham số ở trong dải đã khai báo.
- Chuỗi gain nối tiếp đúng quyền sở hữu theo công thức.
- Thời lượng của mô hình giữ quan hệ `duration × ratio = durationSource`.
- Ngân sách bốn nguồn đạt 0.5, còn năm nguồn không đạt trong giả định đã nêu.

Đây không phải kiểm định đầy đủ mọi số dấu phẩy động, chứng minh âm thanh không clipping trong mọi mixer, hay đánh giá không có click. Không có dạng sóng nào được render. Không có con người nào tham gia phép nghe trong việc chạy khối mã.

### 8.3. Vì sao vẫn cần validator dù mã chỉ lập kế hoạch?

Một weight `NaN` có thể làm mọi so sánh tích lũy sai mà không ném lỗi ngay. ID trùng làm lịch sử tránh lặp loại nhầm nhiều entry. Thời lượng zero làm dự đoán vòng đời vô nghĩa. Một asset không ready không nên xuất hiện chỉ vì object của nó vẫn còn trong mảng.

Validator là chỗ ghi các giả định đó thành điều kiện thực thi. Các giới hạn như 64 entry và weight một triệu giúp tổng trọng số nằm trong miền số thuận tiện cho ví dụ; không dùng chúng như khẳng định về khả năng tối đa của engine. Nếu sản phẩm cần nhiều hơn, xem lại thuật toán, chi phí và ổn định số trước khi nới giới hạn.

Đừng gọi validator toàn pool hàng chục nghìn lần mỗi frame trong một hệ thống thật chỉ vì ví dụ làm vậy để độc lập. Có thể validate khi nạp hoặc sửa cấu hình, tạo cấu trúc đã biên dịch bất biến, rồi runtime kiểm tra các điều kiện biến động như ready/mute. Tách đường dữ liệu tin cậy và dữ liệu thay đổi cần được thiết kế rõ; không bỏ mọi kiểm tra vì mục tiêu tối ưu chưa đo.

### 8.4. Tái hiện kế hoạch có phạm vi

LCG sử dụng phép toán 32 bit và phép chia cho 2^32 để có miền [0,1). Cách này đủ cho bài học deterministic, không bảo đảm một bản phối có chất lượng nghệ thuật hay tính không dự đoán cần cho bảo mật.

Hai máy có kế hoạch tương đương không đồng nghĩa hai waveform đầu ra trùng từng bit. Resampler, định dạng tài nguyên, automation, lịch audio và hiệu ứng có thể khác. Khi ghi “replay PASS”, hãy nêu đó là replay quyết định lựa chọn và thông số, không phải kiểm tra âm thanh phát ra giống nhau tuyệt đối.

## 9. Đưa kế hoạch sang engine mà không đổi nghĩa

### 9.1. Bản đồ quyền sở hữu

Lập bảng cho dự án trước khi viết adapter:

| Giá trị kế hoạch | Bên áp dụng | Không áp dụng lại ở đâu |
|---|---|---|
| `sourceGain` hoặc `sourceDb` | Gain riêng của voice, trước khi phát | Không đưa thêm `totalGain` vào cùng voice |
| `busGain` hoặc `busDb` | Bus SFX, nếu bus đó là chủ sở hữu | Không nhân mỗi voice lần hai nếu mixer đã xử lý |
| `masterGain` hoặc `masterDb` | Master theo lựa chọn người dùng | Không cộng vào source rồi lại chỉnh master |
| `ratio` | Một điều khiển tốc độ phát được chọn | Không đồng thời áp cùng bán âm qua detune |
| `duration` | Dự đoán vòng đời trong mô hình cố định | Không dùng thay sự kiện kết thúc khi backend có semantics khác |
| `peakBound` | Chẩn đoán trong giả định đã khai báo | Không xem như đo peak thiết bị thực |

Ví dụ có `totalGain` vì nó giúp kiểm tra số học và bound. Việc giá trị tồn tại trong object không có nghĩa backend cần gán tất cả các field vào các node. Một field có thể chỉ dành cho log và kiểm thử.

Nếu user master đổi sau khi một voice đã bắt đầu, bus/master thật cần cập nhật các voice đang phát theo lựa chọn kiến trúc; bản snapshot trong kế hoạch không tự thực hiện việc đó. Bound tính từ snapshot cũ cũng phải được xem lại nếu các tầng gain hoặc hiệu ứng đổi.

### 9.2. Một số điểm đối chiếu API

[Web Audio](https://www.w3.org/TR/webaudio-1.0/#GainNode) dùng gain nhân các mẫu của một node. [AudioStreamPlayer của Godot 4.5](https://docs.godotengine.org/en/4.5/classes/class_audiostreamplayer.html) cung cấp `volume_db`, `volume_linear` và `pitch_scale`; tài liệu mô tả pitch scale đồng thời tác động tốc độ. [Unity AudioSource.volume](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/AudioSource-volume.html) dùng miền 0..1 cho thuộc tính đó.

Đây chỉ là các điểm vào để ánh xạ đơn vị. Khóa phiên bản engine và kiểm tra loại resource trước khi tích hợp; không suy ra rằng một ví dụ ratio được mọi backend chấp nhận như nhau. [Unity AudioSource.pitch](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/AudioSource-pitch.html) có ghi chú riêng theo loại tài nguyên, cho thấy không nên áp cùng một giả định cho mọi nguồn phát.

Không cần viết lại bộ chọn nếu engine đã có công cụ phù hợp. [AudioStreamRandomizer của Godot 4.5](https://docs.godotengine.org/en/4.5/classes/class_audiostreamrandomizer.html) có pool, trọng số, chế độ phát và các điều khiển biến thiên. Nhưng phải đối chiếu chính sách thực tế của công cụ với yêu cầu bài: dải, lịch sử, fallback và sự tiêu thụ trạng thái có thể không trùng mô hình tự viết.

### 9.3. Tránh hai tầng random ngoài ý muốn

Nếu middleware hoặc resource đã chọn asset và lệch pitch, còn code gameplay lại chọn một lần nữa, dải tổng có thể rộng hơn thiết kế. Hai offset bán âm cộng lại; hai ratio nhân nhau; hai offset dB cộng lại. Hai phép ngẫu nhiên độc lập cùng dải không tạo cùng phân bố như một phép duy nhất có dải gấp đôi, dù các cực trị có thể cộng.

Ví dụ code cho ±0.7 bán âm và resource cũng cho ±0.7 bán âm. Tổng có thể tiến sát ±1.4 bán âm, trong khi người thiết kế tưởng dải chỉ ±0.7. Cách sửa không phải tiếp tục thêm clamp ở cuối để giấu lỗi. Xác định một chủ sở hữu của biến thể, rồi tắt hoặc khai báo rõ tầng còn lại.

Với nguồn lấy từ voice pool, reset các tham số và automation được quản lý trước khi dùng lại. Một clip mới không được kế thừa pitch, gain hoặc loop flag từ lần phát cũ chỉ vì backend tái sử dụng cùng object. Việc kết thúc và hủy giữa chừng phải đều trả trạng thái về quy ước.

### 9.4. Sẵn sàng tài nguyên và thứ tự cấu hình

Một quy trình tích hợp có thể là:

1. Cue gameplay được xác nhận và có danh tính.
2. Tra asset đã nạp; lập snapshot eligible theo chính sách.
3. Tạo kế hoạch hoặc skip có lý do.
4. Cấp voice đúng loại; đặt clip, gain, ratio, routing và vòng đời trước khi bắt đầu.
5. Đưa lịch phát vào backend; ghi được cả kết quả thành công/thất bại.
6. Khi kết thúc hoặc hủy, giải phóng voice và các handler đúng một lần.

Vì nạp tài nguyên có thể bất đồng bộ, việc tạo kế hoạch quá sớm rồi phát trễ nhiều giây có thể không còn phù hợp hành động. Đặt chính sách cho sự kiện quá hạn: bỏ cue không còn ý nghĩa, hoặc chỉ phát fallback ngắn nếu thiết kế cho phép. Đừng để âm xác nhận cũ gây hiểu nhầm về hành động hiện tại.

Bài không triển khai loader hay voice manager hoàn chỉnh. Danh sách trên là hợp đồng kết nối cần kiểm tra, không phải tuyên bố rằng hàm `planVariant` đã xử lý tất cả.

## 10. Headroom và sự đồng thời: random không phải limiter

### 10.1. Cận tổng mẫu khác với ước lượng công suất

Nếu `|x_i(t)| ≤ P_i` và gain không âm là `g_i`, bất đẳng thức tam giác cho bound:

`|sum(g_i × x_i(t))| ≤ sum(g_i × P_i)`.

Dùng nó để phát hiện một cấu hình chắc chắn vượt ngân sách bảo thủ. Bound có thể lỏng, vì các peak không nhất thiết trùng thời điểm hoặc cùng dấu. Không vì bound lỏng mà thay nó bằng một giả định “âm ngẫu nhiên sẽ tự triệt tiêu”.

Một ước lượng dựa trên năng lượng hoặc tín hiệu không tương quan có giả định khác và không phải bảo đảm peak. Cần ghi rõ đang tính loại nào; không dùng kết quả RMS như chứng nhận không bao giờ vượt sample peak.

### 10.2. Pitch có thể ảnh hưởng peak thực và thời gian chồng

Với dải pitch thấp, clip dài hơn nên số one-shot chồng nhau có thể tăng dù tần suất sự kiện không đổi. Nếu voice chỉ được giải phóng sau thời lượng gốc thay vì thời lượng phát đúng hoặc kết thúc backend, clip có thể bị cắt.

Resampling cũng có thể khiến peak của dạng sóng phát không còn đúng bằng peak mẫu gốc. Khi dùng bound 0.4 trong bài, nó là giả định đầu vào mà người tích hợp phải xác minh hoặc thay bằng bound đủ bảo thủ. Số học không khắc phục việc metadata đầu vào sai.

Thử nghiệm nên bao gồm đầu pitch thấp với tần suất sự kiện cao nhất được thiết kế, thay vì chỉ nghe ratio 1. Kiểm tra cả cắt voice, đuôi âm và mức tổng; không giảm mọi jitter về zero chỉ để tránh phải đo phần tương tác.

### 10.3. Chọn phản ứng khi quá ngân sách

Có nhiều chính sách, không nên mặc định tăng số voice không giới hạn:

- Giới hạn đồng thời theo cue hoặc nhóm.
- Gộp một cụm sự kiện giống nhau thành một cue đại diện có thiết kế.
- Bỏ các cue ít quan trọng hoặc quá hạn.
- Ưu tiên tín hiệu thiết yếu, không để âm trang trí che thông tin.
- Chỉnh mức và bản phối ở nguồn.
- Dùng xử lý động thích hợp như một phần chuỗi được đánh giá, không coi đó là phép sửa mọi lỗi.

Một limiter có thể bảo vệ một vị trí trong chuỗi nhưng cũng đổi động học và sắc thái. Nó không biến một bản phối quá dày thành dễ hiểu, và không chứng minh mức âm vật lý tại tai phù hợp. Ngân sách kỹ thuật, khả năng nghe rõ và lựa chọn người dùng cần được kiểm tra riêng.

## 11. Quy trình nghe và đo có thể lặp lại

### 11.1. Chia kiểm tra thành các lớp

**Lớp dữ liệu:** ID duy nhất, weight hợp lệ, asset có thật, trim có đơn vị, dải pitch hợp lệ, không trùng một file dưới nhiều ID vô tình. Hai ID khác nhau trỏ cùng waveform vẫn có thể nghe lặp dù thuật toán tránh cùng ID.

**Lớp điều khiển:** khóa số random, kiểm tra biên khoảng, mute/skip, vòng đời, reset pool và quyền sở hữu gain. Lớp này chạy không cần loa.

**Lớp tích hợp:** thử trên engine mục tiêu, kiểm tra đường routing, bus, thời điểm đặt tham số, trạng thái thiết bị và hành vi khi mất/đổi tài nguyên. Quan sát kế hoạch có được áp đúng không.

**Lớp tín hiệu và trải nghiệm:** nghe/đo bản phối thật trong các cảnh đủ tải. Bắt đầu ở mức thoải mái, giữ quyền dừng, không dùng bài kiểm tra để ép người tham gia chịu một mức khó chịu. Không suy luận y tế từ phản hồi cá nhân.

Kết quả lớp trước không miễn lớp sau. “9.133 checks PASS” mô tả các assertion trong chương trình này, không phải 9.133 phép nghe hay số người tham gia.

### 11.2. Ma trận thay một yếu tố

Một ma trận nhỏ có thể gồm:

| Ca | Asset | Jitter mức | Jitter cao độ | Mục đích |
|---|---|---|---|---|
| A | Phát từng bản theo thứ tự | 0 | 0 | So độ tương thích của bộ nguồn |
| B | Khóa A | Hai đầu dải và zero | 0 | Tìm lệch mức khó chấp nhận |
| C | Khóa A | 0 | Hai đầu dải và zero | Nghe biến đổi thời lượng/sắc thái |
| D | Theo weighted, khóa seed | Dải thiết kế | Dải thiết kế | Tái hiện cùng chuỗi biến thể |
| E | Cấu hình D, tải cao | Dải thiết kế | Đầu dải thấp | Kiểm tra chồng nguồn và vòng đời |
| F | Mute, thay master, thiếu asset | Theo chính sách | Theo chính sách | Kiểm tra quyền điều khiển và fallback |

Dùng cùng cảnh, trạng thái game và chuỗi sự kiện khi so hai cấu hình. Nếu một lần chỉ có một tiếng lá và lần khác có cả mưa/nhạc, khác biệt nghe được chưa thể quy cho random pitch.

Với so sánh A/B, cân nhắc thứ tự trình bày và kỳ vọng của người nghe. Nếu ai cũng biết cấu hình “mới” là thứ cần đánh giá cao hơn, kết quả dễ lệch. Một nguyên mẫu nhỏ vẫn có thể ghi ngắn những gì đã thay và điều kiện kiểm tra.

### 11.3. Log đủ để sửa, không thu thập thừa

Một dòng log chẩn đoán hữu ích có thể ghi cue, ID asset, `sourceDb`, ratio, bus, lý do skip, số voice và phiên bản cấu hình. Với kế hoạch lỗi, ghi loại điều kiện sai và ID nội bộ cần tìm. Không cần ghi thông tin nhận dạng cá nhân hay thu âm môi trường.

Log cần giới hạn tốc độ. Một sự kiện sai lặp mỗi frame có thể làm tắc hệ thống log, che mất lỗi gốc và tạo tải mới. Có thể gộp số đếm theo lỗi/cue, giữ một vài mẫu đại diện và tổng số, không phát vô hạn hàng triệu dòng.

Khi hoàn thành một lần kiểm tra, báo đúng phạm vi: “đã nghe ba asset trên thiết bị X với cấu hình Y” khác “đã kiểm tra mọi thiết bị”. Ví dụ của bài mới xác minh lớp số học; những lớp còn lại là công việc tích hợp cần thực hiện.

## 12. Lỗi thường gặp và cách sửa

| Dấu hiệu | Nguyên nhân có thể kiểm tra | Cách sửa cụ thể |
|---|---|---|
| Đặt −6 vào một API gain làm âm bất thường | Nhầm dB với hệ số tuyến tính | Đổi bằng công thức hoặc dùng đúng field dB; ghi đơn vị ở adapter |
| SFX nhỏ hơn dự kiến đúng một tầng bus | Đã nhân total gain tại source rồi áp bus/master lần nữa | Chốt bảng quyền sở hữu và kiểm tra tích gain từng tầng |
| Mute nhưng vẫn có một số tiếng “đặc biệt” | Nhánh sự kiện bỏ qua thiết lập người dùng | Cho mọi cue đi qua cổng mute hoặc bus thuộc quyền người dùng |
| Pitch lệch gấp đôi ý đồ | Ratio đã chứa bán âm nhưng detune còn chứa cùng độ lệch | Chọn một nơi áp độ lệch; reset điều khiển còn lại |
| Cùng asset phát liên tục dù ID thay đổi | Nhiều ID trỏ cùng file, hoặc backend giữ clip cũ | Rà catalog và xác nhận clip thực trên voice trước playback |
| Thống kê không về 50/30/20 | Có tránh lặp hoặc lọc ready | Tính xác suất điều kiện; không xem histogram ngắn là xác suất chính xác |
| Game treo khi pool còn một asset | Vòng chọn lại tới khi khác không có nghiệm | Tạo tập hợp lệ hữu hạn trước; định nghĩa fallback một ứng viên |
| Mute làm kết quả gameplay đổi | RNG trình bày dùng chung stream với luật chơi | Tách stream và giữ logic gameplay độc lập đường phát |
| Âm kéo dài bị cắt ở pitch thấp | Vòng đời tính theo thời lượng gốc | Dùng semantics kết thúc backend hoặc dự đoán đúng trong phạm vi được đảm bảo |
| Lâu lâu bản phối quá lớn dù random mức nhỏ | Chồng nhiều voice hoặc peak metadata thiếu bảo thủ | Kiểm tra giới hạn đồng thời, đo sau pitch/mixer và rà headroom |
| Thay đổi FPS làm chuỗi biến thể đổi mạnh | Random chạy trong update thay vì tại sự kiện | Chốt thông số một lần theo cue; không random lại tham số one-shot mỗi frame |
| Một lỗi không tái hiện chỉ bằng seed | Pool, thứ tự sự kiện hoặc config đã khác | Ghi lựa chọn/param/version và trạng thái ready cần thiết |
| Âm trở lại rất lớn khi mở scene mới | Voice tái sử dụng giữ automation/pitch/gain cũ | Reset các field được quản lý và hủy handler/ramp cũ theo lifecycle |
| “PASS” nhưng vẫn nghe không phù hợp | Chỉ chạy assertion số học | Thực hiện ca nghe/đo, nêu rõ thiết bị và giới hạn, không nâng cấp tuyên bố bằng suy đoán |

Đừng sửa mọi triệu chứng bằng cách random rộng hơn. Nếu chỉ một bản thu có click, thay pitch không xóa được gốc lỗi. Nếu tín hiệu cần nghe rõ mà bị nền che, tăng ngẫu nhiên âm lượng cũng không tạo độ rõ ổn định. Sửa ở tầng gây ra vấn đề.

## 13. Bài thực hành

Các bài dưới độc lập, trừ khi đề nêu rõ. Không dùng trạng thái `previous` còn sót từ một bài khác. Có thể dùng máy tính hoặc các hàm thuần trong ví dụ; chưa cần phát âm thanh.

### Bài 1 — Hai slider cùng ghi 50%

Một thanh trượt dùng gain tuyến tính `g = x`. Thanh khác dùng dB tuyến tính trong đoạn −60..0 dB: `d = −60 + 60x`. Cả hai ở `x = 0.5`.

Tính gain và dB của mỗi thanh. Đề xuất cách biểu diễn mute hoàn toàn nếu bản thứ hai dành đoạn dB hữu hạn cho mọi giá trị dương. Đầu ra cần có bốn giá trị số và một quy ước mute rõ, không được kết luận hai cách nghe lớn bằng nhau.

### Bài 2 — Theo dấu một lần áp gain

Cue có `baseDb = −6`, asset trim −1 dB, offset ngẫu nhiên đã khóa +1.2 dB. Bus −3 dB, master −3 dB, không có hiệu ứng khác.

Tính source dB, total dB, source gain và total gain. Nếu backend gán `totalGain` vào source rồi vẫn đi qua bus/master trên, tính tổng dB thực và nêu lỗi quyền sở hữu. Dùng sai số gain tuyệt đối không quá 0.000001 khi làm tròn.

### Bài 3 — Cao độ và thời lượng

Một clip dài 0.30 s được phát theo cơ chế đổi tốc độ thông thường. Xét riêng hai lần phát: +0.7 bán âm và −0.7 bán âm; không có tầng pitch nào khác.

Tính ratio và thời lượng mỗi lần. Cho biết trường hợp nào cần cửa sổ vòng đời dài hơn 0.30 s. Giải thích vì sao kết quả không thể áp nguyên xi cho một bộ xử lý giữ thời lượng.

### Bài 4 — Một lựa chọn có trạng thái trước

Dùng pool và config nguyên gốc trong ví dụ. Trạng thái trước là `leaf-a`. Ba số được trả lần lượt là `[0.6, 0.25, 0.75]`.

Tính tập ứng viên, ID được chọn, offset dB, bán âm, source dB, total dB, total gain, ratio và thời lượng. Phân biệt tại sao số 0.6 chọn khác với khi `previous = null`. Cần trình bày các mốc khoảng, không chỉ đưa ID.

### Bài 5 — Tránh lặp không thể giữ mọi lời hứa

Với pool trọng số 5:3:2, không thay dữ liệu giữa các lượt:

1. Tính xác suất B/C ngay sau A.
2. Tính tỷ lệ dài hạn lý tưởng của mô hình tránh lặp bằng công thức ở mục 5.4.
3. Nếu chỉ A còn `ready = true`, A cũng là asset trước, hãy nêu kết quả và số lần lấy RNG.
4. Nếu cả ba entry có weight 0, hãy nêu kết quả, lịch sử sau lượt đó và số lần lấy RNG.

Giả định cấu hình còn hợp lệ và không mute. Không coi trường hợp mọi weight 0 là dữ liệu có trọng số âm.

### Bài 6 — Tăng đồng thời nhưng giữ ngân sách

Giữ pool gốc và các tầng như ca nhà kính, ngoại trừ yêu cầu mới cho phép tối đa năm nguồn đồng thời. Ngân sách vẫn là bound tổng không quá 0.5. Chỉ được thay `baseDb`; trim lớn nhất vẫn 0 dB, jitter lớn nhất dùng bound +1.5 dB, bus và master mỗi tầng −3 dB. Giả định peak bound 0.4 còn đúng sau phát.

Tìm `baseDb` lớn nhất thỏa ngân sách bảo thủ. Kiểm tra một lựa chọn làm tròn xuống thành −7.6 dB có đạt không. Nêu thêm hai việc cần làm trên engine thật trước khi tuyên bố đã đạt bản phối, không được trả lời “mọi thứ an toàn” từ phép tính này.

<details>
<summary>Đáp án gợi ý và cách tự đối chiếu</summary>

**Bài 1.** Thanh gain tuyến tính cho `g = 0.5`, khoảng −6.020600 dB. Thanh dB tuyến tính cho −30 dB, gain khoảng 0.031623. Một quy ước là `x = 0` bật cờ mute/zero gain; `x > 0` ánh xạ vào miền hữu hạn theo đường cong đã công bố. Khi load/save, cần lưu rõ ý nghĩa dữ liệu. Đây là so sánh biên độ điều khiển, không phải đo độ lớn cảm nhận.

**Bài 2.** Source là `−6 −1 +1.2 = −5.8 dB`, gain khoảng 0.512861. Tổng là −11.8 dB, gain khoảng 0.257040. Nếu áp total gain ở nguồn rồi vẫn áp bus/master, tổng thành `−11.8 −3 −3 = −17.8 dB`. Bus/master đã bị tính hai lần. Thay bằng source gain ở voice hoặc chọn kiến trúc khác có unity ở các tầng đã gộp, chứ không vừa gộp vừa áp lại.

**Bài 3.** +0.7 bán âm cho ratio khoảng 1.041262153, thời lượng 0.288111884 s. −0.7 cho ratio khoảng 0.960372945, thời lượng 0.312378646 s. Đầu thấp kéo dài hơn. Một bộ xử lý giữ thời lượng có thuật toán và artifact khác; không còn chỉ là playhead chạy ratio cố định để suy ra cùng công thức thời lượng.

**Bài 4.** Loại A, còn B trọng số 3 và C trọng số 2. B ứng với [0,0.6), C ứng với [0.6,1), nên điểm 0.6 chọn C. Offset dB là `(2×0.25−1)×1.5 = −0.75`; bán âm là `(2×0.75−1)×0.7 = +0.35`. Source dB là `−6 −0.5 −0.75 = −7.25`. Total dB là −13.25, gain khoảng 0.217520403. Ratio khoảng 1.020422536; thời lượng C khoảng 0.254796411 s. Không có previous, số 0.6 nằm trong khoảng B của pool đầy đủ. Trọng số có điều kiện khác nên cùng số ngẫu nhiên có thể chọn khác.

**Bài 5.** Ngay sau A, B = 3/5 và C = 2/5. Tỷ lệ dài hạn theo mô hình là A = 25/62, B = 21/62, C = 16/62. Chỉ còn A thì phát A, tiêu thụ ba số và previous vẫn A theo kế hoạch. Tất cả weight 0 thì skip `NO_ELIGIBLE_VARIANT`, giữ previous đầu vào và tiêu thụ zero số. Nếu có weight âm, đó là lỗi validator chứ không phải nhánh skip trên.

**Bài 6.** Cần `5×0.4×10^((baseDb+1.5−3−3)/20) ≤ 0.5`. Suy ra tổng dB ở góc lớn nhất không quá khoảng −12.041199827 dB; do đó `baseDb ≤ −7.541199827 dB`. Chọn −7.6 dB cho bound khoảng 0.496626621, đạt ngân sách mô hình. Trên engine thật cần kiểm tra peak sau resampling và toàn chuỗi xử lý; kiểm tra số voice/thời gian chồng tại dải pitch thấp và cảnh tải cao; nghe độ rõ và mức phù hợp với quyền điều khiển người dùng. Không đồng nhất ngân sách 0.5 với chứng nhận mức âm vật lý.

</details>

## 14. Câu hỏi tự kiểm tra

Trả lời bằng lời trước khi xem lại các mục tương ứng:

1. Vì sao một nửa biên độ là gần −6 dB nhưng không đủ để nói người chơi nghe nhỏ bằng một nửa?
2. Dữ liệu nào phải biết trước khi cộng ba con số dB thành mức tổng của một đường phát?
3. Khi nào có thể dùng thời lượng clip chia ratio, và khi nào cách đó không đủ?
4. Vì sao tránh cùng ID hai lần liên tiếp không bảo đảm người dùng không nghe cùng âm hai lần?
5. Với một pool chỉ còn một ứng viên hợp lệ, tại sao chọn lại cho tới khi khác là lỗi thuật toán?
6. Cùng seed nhưng thay đổi mute, ready hoặc thứ tự sự kiện có thể ảnh hưởng replay kế hoạch như thế nào?
7. Các assertion trong ví dụ chưa chứng minh được những tính chất nghe nào?
8. Khi cần thêm voice, tại sao không chỉ giảm mức ngẫu nhiên rồi bỏ qua phép đo?

<details>
<summary>Đáp án gợi ý cho tám câu hỏi tự kiểm tra</summary>

1. Gain 0.5 tương ứng khoảng −6.0206 dB vì đang lấy logarit của tỉ số biên độ. Cảm nhận độ lớn còn phụ thuộc phổ, thời lượng, nền âm và điều kiện nghe; con số biên độ không đủ xác định cảm giác “một nửa”.
2. Cần biết ba con số là **gain tương đối của các tầng nối tiếp**, cùng đường phát, chưa tầng nào bị gộp hoặc áp lại. Nếu đó là mức của ba nguồn đồng thời hoặc ba phép đo ở mốc khác nhau, cộng thẳng dB không cho mức tổng đúng.
3. Dùng `Tsource / ratio` khi nguồn phát tiến theo mô hình đổi tốc độ và ratio cố định, không có cắt/loop hoặc xử lý giữ thời lượng làm đổi giả định. Ratio biến thiên cần theo dõi playhead; time-stretch và vòng đời backend phải theo hợp đồng riêng.
4. Hai ID có thể trỏ cùng waveform, hoặc một kế hoạch ở giữa không phát được. Tránh lặp ID trong **kế hoạch** chỉ kiểm soát danh tính đã chọn, không quan sát âm thực đến tai người chơi.
5. Khi chỉ còn một ứng viên, yêu cầu “chọn khác” không có nghiệm. Lọc một lần và dùng fallback lặp có chủ đích hoặc skip theo thiết kế sẽ kết thúc hữu hạn; vòng chọn lại có thể treo game.
6. Mute/skip không lấy số, còn play lấy ba số; thay ready còn đổi tập và khoảng xác suất. Vì vậy cùng seed nhưng khác chuỗi điều kiện/lời gọi có thể ánh xạ số sang sự kiện khác. Tách stream gameplay và lưu lựa chọn/param/version giúp tái hiện đúng phạm vi.
7. Assertion chỉ xác minh số học và nhánh điều khiển đã liệt kê. Chúng chưa chứng minh không click, độ rõ, mức cảm nhận, peak sau resampling, chất lượng từng asset hay mức âm vật lý ở thiết bị; các lớp đó cần tích hợp, nghe và đo riêng.
8. Mức ngẫu nhiên nhỏ trong một chuỗi không bảo đảm góc lớn nhất tương lai; thêm voice còn đổi chồng nguồn và thời gian chiếm voice ở pitch thấp. Phải tính lại bound theo dải, kiểm tra tải/vòng đời và đo bản phối thực thay vì dùng một lần nghe hoặc histogram làm bảo đảm.

</details>

Một bản tích hợp có thể tự đối chiếu bằng những bằng chứng sau: đơn vị được ghi ở dữ liệu; kế hoạch tái hiện bằng số khóa; không áp gain/pitch hai lần; có kết quả cho mute, thiếu asset và một ứng viên; biết rõ trạng thái history nói về kế hoạch hay playback; có báo cáo kiểm tra bound và phép nghe thật riêng biệt.

Nếu chưa giải thích được một mục, quay lại đúng hợp đồng gây mơ hồ thay vì thêm một phép clamp tùy ý. Clamp là một chính sách cần có lý do, không phải cách biến mọi đầu vào sai thành đầu ra có vẻ hợp lệ.

## 15. Checklist nghiệm thu

Chỉ đánh dấu theo bằng chứng đã có. Các mục cần engine hoặc phép nghe vẫn để trống khi mới chạy bộ lập kế hoạch số học.

- [ ] Catalog ghi rõ ID duy nhất, weight không âm, trim theo dB, thời lượng giây, trạng thái ready và nguồn của peak bound; dữ liệu sai bị từ chối trước khi lấy RNG.
- [ ] Kiểm thử đổi gain/dB gồm unity, một nửa biên độ, zero/mute và đầu vào không hữu hạn; báo cáo không nhầm gain dB với dBFS hay dB SPL.
- [ ] Sơ đồ routing chỉ ra chủ sở hữu source, bus và master; tích gain từng tầng khớp total gain và không áp `totalGain` lần nữa tại source.
- [ ] Backend chỉ áp một biểu diễn lệch cao độ; kiểm tra ratio và detune không cộng cùng độ lệch hai lần, và dải ratio được chấp thuận trọn vẹn.
- [ ] Ca khóa số tại các biên 0, 0.5, 0.8 và ngay trước 1 chọn đúng khoảng; RNG trả 1 hoặc dữ liệu sai có kết quả từ chối rõ.
- [ ] Ca sau A dùng đúng xác suất B/C có điều kiện; một ứng viên được xử lý hữu hạn, tất cả zero hoặc không ready trả skip mà không sửa lịch sử.
- [ ] Mute và skip tiêu thụ zero RNG; mỗi play tiêu thụ ba số theo hợp đồng; stream trình bày không quyết định kết quả gameplay.
- [ ] Báo cáo replay ghi đủ pool/config/version/thứ tự sự kiện; phân biệt kế hoạch đã chọn, lịch backend chấp nhận và âm thật đã phát.
- [ ] Kiểm thử đầu dải pitch thấp xác nhận dự đoán thời lượng và chính sách giải phóng; hủy scene/tái sử dụng voice không giữ automation, pitch hoặc gain cũ.
- [ ] Ngân sách đồng thời dùng bound đầu vào có căn cứ và dải mức lớn nhất; thay số voice, pitch hoặc mixer phải rà lại giả định, không dùng peak đã gặp làm cận lý thuyết.
- [ ] Trên engine mục tiêu, ghi riêng kết quả kiểm tra routing, peak sau resampling/chuỗi xử lý và cảnh đủ tải; không trình bày assertion mô phỏng như phép đo thiết bị.
- [ ] Ca nghe thay một yếu tố, giữ mức thoải mái và quyền dừng; xác nhận mute/cài đặt người dùng được tôn trọng, mô tả thiết bị và giới hạn thay vì kết luận y tế hoặc chất lượng toàn cục.

Hoàn thành phần số học giúp bạn biết một kế hoạch có nhất quán không. Hoàn thành âm thanh trong game còn cần bản thu phù hợp, lớp kết nối đúng, đo chuỗi thực và nghe trong ngữ cảnh. Giữ riêng những bằng chứng đó là cách làm biến thể đa dạng mà vẫn đáng tin cậy.

## 16. Tài liệu tham khảo

Các nguồn sau được đối chiếu khi soạn bài; nên khóa phiên bản tương ứng với dự án. Các bộ dữ liệu nhà kính, công thức lập kế hoạch, RNG kiểm thử, thuật toán tránh lặp và bài tập là mô hình tự xây dựng trong bài, không phải bản sao mã engine hoặc phép đo được các nguồn này xác nhận.

1. [W3C — Web Audio API 1.0, GainNode và AudioBufferSourceNode](https://www.w3.org/TR/webaudio-1.0/): đối chiếu semantics gain và quan hệ giữa các điều khiển tốc độ/detune. Đặc tả không chứng nhận mọi trình duyệt, thiết bị hay adapter của dự án đã hoạt động đúng.
2. [Godot 4.5 — AudioStreamPlayer](https://docs.godotengine.org/en/4.5/classes/class_audiostreamplayer.html): đối chiếu các thuộc tính mức và pitch của nguồn phát phi vị trí.
3. [Godot 4.5 — AudioStreamRandomizer](https://docs.godotengine.org/en/4.5/classes/class_audiostreamrandomizer.html): xem công cụ pool/trọng số/chế độ chọn và các thuộc tính biến thiên có sẵn; không giả định nội bộ của nó trùng bộ lập kế hoạch JavaScript.
4. [Godot 4.5 — AudioServer](https://docs.godotengine.org/en/4.5/classes/class_audioserver.html): tra API bus và các điểm quan sát mức khi xây dựng báo cáo tích hợp.
5. [Unity 6000.0 — AudioSource.volume](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/AudioSource-volume.html): đối chiếu miền giá trị của thuộc tính nguồn phát, tránh gửi dB vào field gain.
6. [Unity 6000.0 — AudioSource.pitch](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/AudioSource-pitch.html): đọc ghi chú theo loại tài nguyên trước khi ánh xạ ratio hoặc đưa ra giả định về phát tiến/đảo chiều.

