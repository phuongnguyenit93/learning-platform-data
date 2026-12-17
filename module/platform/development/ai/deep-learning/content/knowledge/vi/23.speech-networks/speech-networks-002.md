# Chuẩn bị cặp âm thanh-văn bản và kiểm tra chất lượng phiên âm

> **Học phần:** **AI_DEEP_LEARNING** — chương **Mạng cho giọng nói**. Một hệ thống nhận dạng tiếng nói (ASR) học từ các cặp waveform và transcript. Nếu audio trỏ nhầm file, đoạn cắt thiếu âm, transcript bỏ sót từ hoặc quy tắc viết không nhất quán, mô hình sẽ học từ tín hiệu sai dù kiến trúc và optimizer được thiết kế tốt. Bài học trình bày cách xây dựng manifest audio-text, kiểm tra chất lượng âm thanh và phiên âm, chuẩn hóa transcript tiếng Việt, căn chỉnh đoạn lời nói với thời gian, đo WER/CER và tổ chức quy trình kiểm duyệt dữ liệu có thể tái lập.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích cấu trúc của một cặp huấn luyện âm thanh–văn bản và vai trò của manifest.
2. Thiết kế schema metadata cho utterance, speaker, session, timestamp, transcript và audio file.
3. Kiểm tra tính toàn vẹn của đường dẫn, định dạng, sample rate, số kênh và thời lượng audio.
4. Phát hiện clipping, silence, noise, lỗi cắt đoạn và các vấn đề ảnh hưởng khả năng phiên âm.
5. Xây dựng quy tắc transcript nhất quán cho tiếng Việt, bao gồm dấu câu, chữ hoa, số, từ viết tắt và từ không rõ.
6. Phân biệt transcript normalization dùng cho huấn luyện với normalization dùng khi chấm điểm.
7. Tính WER, CER và diễn giải substitution, deletion, insertion.
8. Hiểu giới hạn của WER tiếng Việt khi đơn vị tách theo khoảng trắng là tiếng viết chứ chưa chắc là từ vựng.
9. Kiểm tra word/segment timestamps và hiểu vai trò cũng như giới hạn của forced alignment.
10. Chia train/validation/test theo speaker, session hoặc thời gian để tránh leakage.
11. Thiết kế human QA, adjudication, sampling và versioning cho corpus speech.
12. Xây dựng pipeline Python cơ bản để kiểm tra manifest, audio metadata và chất lượng transcript.

## 2. Cấu trúc của một cặp âm thanh–văn bản

### 2.1. Đơn vị dữ liệu

Một mẫu ASR cơ bản gồm:

\[
(x,y)
\]

trong đó:

- \(x\): tín hiệu âm thanh hoặc một đoạn waveform đã cắt;
- \(y\): transcript tương ứng với chính đoạn âm thanh đó.

Nếu dữ liệu có nhiều người nói, nhiều phiên ghi hoặc timestamp, một bản ghi nên mang thêm metadata để truy nguyên nguồn và kiểm tra ranh giới.

Ví dụ một utterance:

~~~text
utterance_id: utt_000184
audio_path: audio/session_07/utt_000184.wav
speaker_id: spk_12
session_id: session_07
start_time: 18.42
end_time: 22.86
sample_rate: 16000
channels: 1
transcript: "Hôm nay chúng ta học về mạng nơ-ron."
language: vi
~~~

Các giá trị trên chỉ minh họa schema. Transcript phải phản ánh nội dung thực sự nghe được trong đoạn audio, không được lấy từ câu dự kiến hoặc văn bản kịch bản nếu người nói đã đọc khác.

### 2.2. Manifest

Manifest là bảng mô tả các mẫu dữ liệu. Mỗi hàng thường đại diện cho một utterance hoặc một đoạn audio–text đã được xác định.

Một schema tối thiểu:

| Trường | Ý nghĩa | Bắt buộc? |
| --- | --- | --- |
| utterance_id | ID duy nhất của đoạn | Có |
| audio_path | Đường dẫn file hoặc object key | Có |
| transcript | Nội dung được nói trong đoạn | Có, trừ mẫu được đánh dấu không có lời |
| speaker_id | ID người nói đã ẩn danh | Nên có |
| session_id | Phiên ghi âm | Nên có |
| start_time | Mốc bắt đầu trong file nguồn, giây | Có nếu cắt từ recording dài |
| end_time | Mốc kết thúc trong file nguồn, giây | Có nếu cắt từ recording dài |
| sample_rate | Sample rate thực của file | Nên có, có thể đọc từ header |
| channels | Số kênh | Nên có, có thể đọc từ header |
| language | Ngôn ngữ | Nên có |
| split | train, validation hoặc test | Có sau khi chia tập |
| source_id | Nguồn, thiết bị hoặc corpus gốc | Nên có |
| annotation_status | trạng thái kiểm duyệt | Nên có |
| checksum | mã kiểm tra nội dung file | Nên có khi quản lý corpus lớn |

Không phải mọi dự án đều cần tất cả cột, nhưng các trường đủ để tái tạo cặp dữ liệu và kiểm tra nguồn gốc phải được giữ lại.

### 2.3. Một hàng manifest không phải một file audio bất kỳ

Một lỗi nghiêm trọng là transcript thuộc utterance A nhưng audio_path trỏ đến utterance B. Mô hình vẫn có thể train bình thường và loss vẫn giảm, nhưng gradient được cập nhật bằng cặp không liên quan.

Các kiểm tra cần có:
- utterance_id không trùng;
- audio_path tồn tại và có thể giải mã;
- transcript thuộc đúng đoạn;
- start_time nhỏ hơn end_time;
- timestamp nằm trong thời lượng file nguồn;
- speaker/session metadata không mâu thuẫn;
- không có hai bản ghi vô tình trỏ cùng đoạn nhưng mang transcript khác nhau mà không có lý do.

### 2.4. Phân biệt recording, utterance và chunk

- **Recording:** file ghi âm gốc, có thể kéo dài nhiều phút hoặc nhiều giờ.
- **Utterance:** một đơn vị lời nói tương đối hoàn chỉnh, thường gồm câu hoặc cụm phát ngôn.
- **Chunk:** đoạn nhỏ được tạo ra để phù hợp giới hạn model/context hoặc batch.

Một recording có thể chứa nhiều utterance; một utterance dài có thể được chia thành nhiều chunk. Khi chunking, transcript phải được chia tương ứng và không làm mất hoặc lặp từ ở ranh giới. Cần lưu source recording ID cùng offset gốc để truy vết.

## 3. Kiểm tra tính toàn vẹn của audio

### 3.1. Đường dẫn và khả năng giải mã

Trước khi nghe hoặc trích xuất feature, kiểm tra:
- file có tồn tại;
- file không rỗng;
- định dạng được decoder hỗ trợ;
- metadata header đọc được;
- số frame và sample rate hợp lệ;
- file không bị cắt cụt hoặc hỏng.

Đuôi file không bảo đảm nội dung đúng định dạng. Một file có phần mở rộng WAV vẫn có thể chứa codec hoặc header không mong đợi. Nên đọc metadata bằng thư viện audio thay vì chỉ kiểm tra tên file.

### 3.2. Sample rate

Sample rate là số mẫu mỗi giây. Nếu file có sample rate \(f_s\), thời lượng từ \(N\) mẫu là:

\[
D=\frac{N}{f_s}.
\]

Không được đổi trường metadata từ 48 kHz thành 16 kHz mà không resample waveform. Làm vậy khiến tốc độ phát, thời lượng và tần số được diễn giải sai.

Nếu model cần sample rate cố định:
1. đọc sample rate thực;
2. resample bằng bộ lọc thích hợp;
3. lưu rõ sample rate đầu ra;
4. dùng cùng quy trình khi train và inference.

### 3.3. Số kênh

Audio có thể mono hoặc stereo. Cần xác định model nhận:
- một kênh mono;
- hai kênh stereo;
- hoặc nhiều microphone channels.

Downmix stereo bằng trung bình hai kênh là cách đơn giản nhưng có thể làm suy giảm tín hiệu nếu hai kênh lệch pha. Với dữ liệu nhiều microphone, spatial information có thể quan trọng và không nên bỏ kênh mà chưa kiểm tra.

### 3.4. Thời lượng và vùng âm thanh hợp lệ

Đo duration và kiểm tra outlier:
- file có duration bằng 0 hoặc cực ngắn;
- file quá dài so với giới hạn pipeline;
- khoảng lặng chiếm gần toàn bộ clip;
- timestamp segment vượt thời lượng;
- transcript rất dài nhưng audio quá ngắn;
- audio dài nhưng transcript rỗng hoặc chỉ có một từ.

Các outlier cần được xem xét, không nên tự động loại chỉ dựa trên ngưỡng chung. Một từ “vâng” có thể là utterance hợp lệ rất ngắn; một đoạn im lặng cũng có thể là mẫu negative trong tác vụ voice activity detection, nhưng không phải cặp ASR có transcript thông thường.

### 3.5. Clipping và mức tín hiệu

Clipping xảy ra khi biên độ vượt giới hạn biểu diễn và bị cắt ở mức cực đại/cực tiểu. Có thể kiểm tra:
- tỷ lệ mẫu gần full-scale;
- chuỗi dài các mẫu bằng cực đại hoặc cực tiểu;
- waveform có flat-top bất thường;
- distortion nghe được.

Peak gần 1.0 không tự động có nghĩa audio bị clipping; cần xét encoding, gain và waveform. Không có một threshold duy nhất phù hợp mọi thiết bị.

### 3.6. Noise và SNR

Noise có thể đến từ quạt, giao thông, tiếng người khác, echo hoặc microphone. SNR là một chỉ báo hữu ích trong một số trường hợp, nhưng ước lượng noise/speech không dễ khi không có đoạn noise-only đáng tin cậy.

Không nên loại mọi clip có noise. Nếu môi trường triển khai có noise, dữ liệu đa dạng có thể giúp model robust hơn. Cần phân nhóm chất lượng để đánh giá theo điều kiện thu âm.

## 4. Kiểm tra transcript và tính nhất quán

### 4.1. Transcript phải phản ánh lời nói thực tế

Transcript chuẩn (reference transcript) là bản ghi nội dung thực sự được phát ra trong audio theo quy ước annotation. Không nên:
- sửa câu nói thành văn phong trang trọng hơn;
- thêm từ theo ngữ cảnh dù không nghe thấy;
- bỏ từ lặp chỉ vì câu trở nên kém trôi chảy;
- thay từ địa phương bằng từ phổ thông nếu không có chính sách;
- đoán tên riêng khi âm thanh không đủ rõ.

Nếu dự án cần transcript đã biên tập để phục vụ người đọc, đó là một lớp annotation khác với verbatim transcript dùng để huấn luyện ASR. Phải ghi rõ loại transcript.

### 4.2. Verbatim và clean verbatim

Hai quy ước thường gặp:

- **Strict verbatim:** ghi cả từ đệm, lặp, ngập ngừng, sửa lời và các âm thanh lời nói theo quy định.
- **Clean verbatim:** lược bỏ một số từ đệm/lặp không mang nội dung theo chính sách nhất quán, nhưng vẫn giữ ý nghĩa và từ ngữ được nói.

Ví dụ:

~~~text
Audio: "Ờ, tôi... tôi muốn đặt một, một lịch hẹn."
Strict: "Ờ, tôi tôi muốn đặt một một lịch hẹn."
Clean:  "Tôi muốn đặt một lịch hẹn."
~~~

Không có quy ước nào luôn đúng cho mọi corpus. Nếu train dùng clean transcript nhưng test dùng strict transcript, WER có thể phản ánh khác biệt annotation thay vì lỗi nhận dạng.

### 4.3. Chính sách dấu câu

Âm thanh không phát ra dấu phẩy hay dấu chấm trực tiếp. Dấu câu là annotation suy ra từ ngữ điệu, cú pháp và quy ước biên tập.

Cần quyết định:
- có chấm câu hay không;
- viết hoa đầu câu và tên riêng;
- cách biểu diễn câu hỏi;
- cách xử lý ngập ngừng hoặc ngắt câu;
- có dùng dấu câu trong reference khi tính WER hay loại khỏi scoring.

Chính sách train và evaluation phải tương thích. Nếu model không được huấn luyện punctuation restoration, có thể bỏ dấu câu trong ASR scoring và đánh giá punctuation ở một tác vụ riêng.

### 4.4. Số, ngày tháng và đơn vị

Cùng một phát ngôn có thể được viết theo nhiều dạng:
- “mười hai” hoặc “12”;
- “ba giờ mười lăm” hoặc “03:15”;
- “năm phần trăm” hoặc “5%”.

Cần quy định có chuẩn hóa số về chữ hay chữ về số, xử lý ngày tháng, tiền tệ, đơn vị đo và số điện thoại. Không được dùng quy tắc khác nhau giữa reference và hypothesis khi chấm điểm.

### 4.5. Từ viết tắt, tên riêng và ngoại ngữ

Đặt quy tắc cho:
- chữ viết tắt đọc theo tên chữ cái;
- acronym đọc thành từ;
- tên người, địa danh, tổ chức;
- từ tiếng Anh trong câu tiếng Việt;
- mã sản phẩm, email, URL và ký hiệu.

Nếu có nhiều cách viết hợp lệ, xây dựng lexicon hoặc normalization rule được công bố. Không sửa transcript tùy theo kết quả ASR vì như vậy sẽ làm lệch reference về phía hypothesis.

### 4.6. Từ không rõ và âm thanh phi lời nói

Khi không thể nghe rõ một đoạn, dùng nhãn annotation nhất quán như:
- [không rõ];
- [nhiều người nói chồng lấn];
- [tiếng cười];
- [ho];
- [tiếng ồn].

Đây là ví dụ nhãn nội bộ, không phải chuỗi chuẩn chung. Cần quyết định chúng có được đưa vào training transcript, được bỏ khỏi scoring hay có nhãn riêng. Nếu một đoạn không thể phiên âm đáng tin cậy, có thể đánh dấu cần adjudication hoặc loại theo tiêu chí chất lượng đã định.

## 5. Chuẩn hóa transcript tiếng Việt

### 5.1. Giữ dấu tiếng Việt

Dấu thanh và dấu nguyên âm có thể phân biệt từ và ý nghĩa. Không bỏ dấu chỉ để làm sạch dữ liệu. Chuẩn hóa Unicode về NFC có thể giúp các chuỗi tương đương được biểu diễn nhất quán, nhưng không được làm mất dấu.

Ví dụ các chuỗi có thể nhìn giống nhau nhưng dùng cách mã hóa Unicode khác nhau. Nên chuẩn hóa ở một điểm cố định trong pipeline và áp dụng giống nhau cho train, validation, test và inference.

### 5.2. Tiếng viết và từ vựng

Tiếng Việt thường có khoảng trắng giữa các tiếng viết. Một từ vựng có thể gồm nhiều tiếng, ví dụ “học sinh”, “xử lý”, “ngôn ngữ tự nhiên”. Vì vậy:
- WER dùng whitespace split thường đếm lỗi theo tiếng;
- WER theo từ vựng cần một word segmenter đã xác định;
- CER đếm lỗi theo đơn vị ký tự theo quy ước.

Khi công bố WER tiếng Việt, phải ghi rõ đơn vị tokenization. Có thể báo song song syllable-WER và word-segmented WER nếu phù hợp. Không so sánh hai kết quả dùng segmentation khác nhau như thể cùng một metric.

### 5.3. Chuẩn hóa khoảng trắng

Có thể:
- loại khoảng trắng đầu/cuối;
- gộp nhiều khoảng trắng liên tiếp thành một;
- chuẩn hóa newline;
- thống nhất khoảng trắng quanh dấu câu.

Không được xóa khoảng trắng hoàn toàn nếu metric hoặc segmentation dựa trên ranh giới token.

### 5.4. Chữ hoa và dấu câu

Nếu tác vụ ASR cơ bản không đánh giá capitalization/punctuation, có thể lowercase và loại punctuation khỏi cả reference lẫn hypothesis. Nếu sản phẩm cần transcript có dấu câu, giữ một bộ đánh giá riêng cho punctuation hoặc dùng normalization nhất quán.

Không được chỉ lowercase reference hoặc chỉ bỏ dấu câu ở một phía.

### 5.5. Chuẩn hóa số

Có thể chọn một canonical form:
- số được đọc bằng chữ thì giữ chữ;
- hoặc chuyển cách viết số về dạng chữ số;
- hoặc dùng một normalizer ngôn ngữ có quy tắc rõ.

Với tiếng Việt, chuyển số cần xử lý cách đọc theo ngữ cảnh, số thập phân, ngày tháng, năm, tiền tệ và mã. Không dùng một phép thay thế chuỗi đơn giản cho mọi trường hợp.

### 5.6. Hai lớp normalization

Nên phân biệt:
1. **Training text normalization:** định dạng transcript model học, có thể giữ dấu câu nếu tác vụ cần.
2. **Scoring normalization:** chuẩn hóa reference và hypothesis trước khi tính WER/CER để loại khác biệt không thuộc mục tiêu đo.

Lưu raw transcript gốc bên cạnh normalized transcript để truy vết. Không ghi đè bản gốc khi thử một quy tắc mới.

## 6. Kiểm tra sự tương ứng giữa audio và transcript

### 6.1. Nghe đối chiếu

Cách đáng tin cậy nhất để kiểm tra transcript là nghe đoạn audio và đối chiếu từng phần với văn bản. Người kiểm duyệt cần:
- nghe toàn đoạn ít nhất một lần;
- nghe lại đoạn có nghi vấn ở tốc độ phù hợp;
- kiểm tra tên riêng, số, từ phủ định và từ ngắn;
- kiểm tra từ đầu/cuối clip có bị cắt;
- ghi chú mức độ chắc chắn hoặc vùng cần adjudication.

Tự động kiểm tra có thể phát hiện bất thường nhưng không thể xác nhận đầy đủ transcript có đúng nội dung hay không.

### 6.2. Kiểm tra tỷ lệ văn bản trên thời lượng

Có thể tính số token transcript trên giây audio để phát hiện outlier:

\[
R=\frac{\text{số token transcript}}{\text{duration (seconds)}}.
\]

Rất thấp có thể là clip dài nhiều silence, transcript thiếu hoặc đoạn audio không lời. Rất cao có thể là audio bị cắt ngắn, transcript ghép thừa hoặc tốc độ nói nhanh. Đây chỉ là heuristic; cần phân tích theo ngôn ngữ, loại nội dung và người nói.

### 6.3. Kiểm tra từ đầu và cuối

Lỗi phổ biến:
- clip bắt đầu sau khi từ đầu đã phát;
- clip kết thúc trước khi từ cuối hoàn tất;
- transcript chứa từ thuộc clip kế tiếp;
- khoảng lặng bị cắt quá sát làm mất phụ âm đầu/cuối;
- chunk overlap tạo lặp từ ở ranh giới.

Khi chunking recording dài, nên có overlap hoặc quy tắc cắt theo boundary để tránh mất âm vị. Sau khi cắt, transcript phải được kiểm tra lại trên từng chunk.

### 6.4. Nhiều người nói và speech overlap

Nếu hai người nói đồng thời, transcript đơn giản có thể không thể hiện đầy đủ cả hai luồng. Cần quyết định:
- chỉ transcript speaker chính;
- transcript tất cả speaker với speaker labels;
- tách speaker streams nếu có diarization;
- đánh dấu vùng overlap và loại khỏi một số tác vụ.

Không nên ép một đoạn overlap thành một câu duy nhất nếu nội dung thực tế không thể sắp thành một chuỗi tuyến tính.

## 7. Căn chỉnh thời gian và forced alignment

### 7.1. Segment-level và word-level timestamps

Một transcript có thể chỉ gắn với toàn utterance, hoặc có timestamp ở cấp câu/từ:

~~~text
start    end      text
0.20     0.58     "Hôm"
0.58     0.91     "nay"
0.91     1.30     "chúng"
1.30     1.72     "ta"
1.72     2.40     "học"
~~~

Timestamp hữu ích cho:
- cắt audio;
- subtitle;
- đánh giá lỗi theo thời gian;
- streaming;
- huấn luyện mô hình dự đoán frame/token.

Cần quy định timestamp tương đối theo utterance hay tuyệt đối theo recording nguồn.

### 7.2. Forced alignment là gì?

Forced alignment nhận waveform và transcript đã biết, rồi ước lượng vị trí thời gian mà các token/phoneme trong transcript xuất hiện. Nó không tự chứng minh transcript đúng.

Nếu transcript sai, aligner vẫn có thể ép chuỗi token vào audio và tạo timestamp có vẻ hợp lý. Vì vậy:
- transcript cần được kiểm tra trước;
- alignment score hoặc confidence chỉ là tín hiệu hỗ trợ;
- vùng align bất thường cần nghe lại;
- không coi forced alignment là người gán nhãn thay thế.

### 7.3. Kiểm tra timestamp

Các kiểm tra tự động:
- start_time nhỏ hơn end_time;
- timestamp nằm trong duration;
- thứ tự segment tăng hợp lý;
- không có gap/overlap bất thường theo quy tắc dataset;
- segment text không rỗng ngoài chủ đích;
- word timestamps không vượt utterance boundary.

Một số âm thanh có speech overlap thật hoặc từ phát âm kéo dài; không áp dụng quy tắc cấm mọi overlap một cách máy móc.

### 7.4. Đơn vị và độ chính xác

Ghi rõ timestamp theo giây, mili giây hay sample index. Nếu lưu sample index, phải gắn sample rate nguồn. Khi resample, sample index thay đổi nhưng thời gian thực vẫn giữ nguyên nếu resampling đúng.

Không nên lưu timestamp với độ chính xác giả tạo. Một mốc 1.234567 giây không có nghĩa annotation chính xác tới microsecond nếu người gán nhãn chỉ xác định được khoảng thời gian xấp xỉ.

## 8. Đánh giá transcript bằng WER

### 8.1. Định nghĩa

Word Error Rate (WER) đo số phép chỉnh sửa tối thiểu để biến chuỗi reference thành hypothesis, chia cho số từ trong reference:

\[
WER=\frac{S+D+I}{N},
\]

trong đó:
- \(S\): số substitution — từ bị thay bằng từ khác;
- \(D\): số deletion — từ reference bị thiếu;
- \(I\): số insertion — từ thừa trong hypothesis;
- \(N\): tổng số từ reference.

WER có thể lớn hơn 1 (100%) nếu số lỗi lớn hơn số từ reference, đặc biệt khi có nhiều insertion. Nếu reference rỗng, WER không được xác định theo công thức thông thường; phải quy định cách xử lý mẫu rỗng.

### 8.2. Ví dụ tính WER

Reference:

~~~text
tôi muốn uống cà phê
~~~

Hypothesis:

~~~text
tôi muốn uống trà
~~~

Với whitespace tokenization, reference có 5 token còn hypothesis có 4 token. Một alignment tối thiểu gồm một substitution và một deletion, nên WER là \((1+1)/5=0.4\). Cách căn chỉnh có thể khác nếu đơn vị token là từ đã phân đoạn; do đó phải tính trên chuỗi token đã xác định, không đếm lỗi theo trực giác câu.

Ví dụ đơn giản hơn:

~~~text
Reference:   tôi muốn uống nước
Hypothesis:  tôi muốn uống trà
~~~

Có một substitution trên bốn token:

\[
WER=\frac{1+0+0}{4}=0.25.
\]

### 8.3. CER

Character Error Rate (CER) tương tự WER nhưng dùng đơn vị ký tự:

\[
CER=\frac{S_c+D_c+I_c}{N_c},
\]

trong đó các phép chỉnh sửa được tính trên chuỗi ký tự theo quy ước normalization. CER hữu ích khi:
- chính tả và ký tự là mục tiêu quan trọng;
- ngôn ngữ không có ranh giới từ rõ;
- muốn đo lỗi nhỏ trong tên riêng hoặc từ hiếm.

Cần nêu CER có tính khoảng trắng hay không, tính Unicode code point hay grapheme cluster, và đã chuẩn hóa NFC hay chưa.

### 8.4. WER tiếng Việt

Vì tiếng Việt dùng khoảng trắng giữa các tiếng, WER từ phép split khoảng trắng thường là **syllable-level WER**. Ví dụ “học sinh” bị coi là hai đơn vị; nếu word segmenter ghép thành “học_sinh”, đó là một đơn vị từ vựng.

Hai cách chấm có thể cho kết quả khác nhau. Báo cáo cần ghi:
- tokenizer/word segmenter;
- normalization rules;
- punctuation policy;
- casing policy;
- number normalization;
- cách xử lý filler và vùng không rõ.

### 8.5. WER corpus-level và sentence-level

Corpus-level WER thường cộng tổng S, D, I trên toàn corpus rồi chia tổng số reference tokens:

\[
WER_{\mathrm{corpus}}=
\frac{\sum_j(S_j+D_j+I_j)}{\sum_jN_j}.
\]

Sentence-level average là trung bình WER của từng utterance. Hai phép tính khác nhau vì câu ngắn và câu dài có trọng số khác nhau. Phải công bố aggregation rule.

## 9. Phân tích loại lỗi phiên âm

### 9.1. Substitution

Mô hình nhận ra một từ nhưng thay bằng từ khác. Nguyên nhân có thể:
- âm gần nhau;
- noise hoặc accent;
- từ hiếm không có trong vocabulary;
- language model ưu tiên từ phổ biến;
- transcript reference không nhất quán.

### 9.2. Deletion

Một từ được nói nhưng bị bỏ qua:
- từ ngắn hoặc không nhấn;
- speech overlap;
- âm lượng thấp;
- đoạn cắt thiếu;
- model bỏ qua filler hoặc từ lặp.

### 9.3. Insertion

Mô hình tạo từ không có trong audio:
- hallucination do language model;
- noise bị hiểu thành tiếng nói;
- lặp token;
- khoảng lặng hoặc hơi thở bị nhận dạng thành từ;
- decoding/endpointing lỗi.

### 9.4. Phân tích theo nhóm

Không chỉ xem WER tổng. Nên phân nhóm theo:
- speaker/accent;
- sample rate và thiết bị;
- SNR/noise condition;
- thời lượng utterance;
- tốc độ nói;
- tên riêng/số/từ chuyên ngành;
- vùng overlap;
- phiên âm strict/clean;
- nhóm từ hiếm.

Error analysis giúp xác định lỗi do dữ liệu, annotation, frontend, acoustic model hay language model.

## 10. Human QA và adjudication

### 10.1. Hướng dẫn annotator

Một guideline tốt cần nêu:
- loại transcript: strict hay clean;
- cách viết số, ngày, giờ, đơn vị;
- quy tắc dấu câu và viết hoa;
- cách ghi từ viết tắt/tên riêng;
- xử lý từ ngoại ngữ;
- xử lý filler, tiếng cười, ho và âm thanh phi lời;
- nhãn cho đoạn không nghe rõ;
- cách ghi speaker khi nhiều người nói;
- cách xử lý từ bị cắt ở đầu/cuối.

Guideline nên có ví dụ đúng/sai và quy trình hỏi lại khi không chắc chắn.

### 10.2. Double annotation

Một phần dữ liệu được hai annotator độc lập phiên âm. So sánh giúp phát hiện:
- câu có nhiều cách nghe hợp lý;
- guideline chưa rõ;
- annotator chưa được huấn luyện đủ;
- audio chất lượng thấp;
- tên riêng/thuật ngữ thiếu lexicon.

Không nên coi bất đồng tự động là lỗi của một annotator. Cần xem audio và quy tắc annotation.

### 10.3. Adjudication

Khi hai transcript khác nhau:
1. người adjudicator nghe audio;
2. đối chiếu hai phương án và guideline;
3. quyết định transcript hoặc gắn cờ không thể xác định;
4. ghi lý do nếu bất đồng liên quan quy tắc;
5. cập nhật guideline khi phát hiện trường hợp chưa được định nghĩa.

Giữ cả transcript ban đầu, transcript adjudicated và annotator metadata để kiểm toán. Không ghi đè lịch sử annotation.

### 10.4. Sampling để QA

Có thể chọn:
- mẫu ngẫu nhiên để ước lượng chất lượng tổng;
- mẫu khó theo noise, duration, accent hoặc ASR confidence;
- mẫu có WER cao;
- mẫu transcript/audio duration bất thường;
- mẫu mới từ annotator hoặc thiết bị mới.

Nếu oversample nhóm lỗi để kiểm tra, không dùng tỷ lệ lỗi trong mẫu oversampled làm ước lượng chất lượng toàn corpus nếu chưa điều chỉnh trọng số.

### 10.5. Confidence và uncertainty

Annotator có thể đánh dấu:
- chắc chắn;
- có một vùng nghi ngờ;
- không thể xác định.

Confidence không thay thế transcript; nó giúp ưu tiên review. Nên lưu timestamp của vùng nghi ngờ để reviewer không phải nghe lại toàn recording.

## 11. Chia tập dữ liệu và ngăn data leakage

### 11.1. Split theo speaker

Nếu cùng một speaker xuất hiện ở train và test, model có thể tận dụng đặc điểm giọng riêng. Điều đó có thể phù hợp nếu mục tiêu là nhận dạng người dùng đã biết, nhưng không phù hợp khi muốn tổng quát hóa sang speaker mới.

Cần chọn protocol:
- speaker-independent: speaker không giao nhau giữa split;
- speaker-dependent: speaker có thể giao nhau nhưng recording/session phải độc lập;
- cross-device hoặc cross-domain: kiểm tra khả năng chuyển miền.

### 11.2. Split theo session và recording

Các utterance cắt từ cùng một recording có nền noise, microphone và ngữ cảnh giống nhau. Nếu một số chunk vào train và số khác vào test, kết quả có thể lạc quan.

Nên split theo recording/session trước khi chunking. Nếu mục tiêu là generalize sang nguồn ghi âm mới, cân nhắc group theo thiết bị, địa điểm hoặc ngày ghi.

### 11.3. Split theo thời gian

Nếu hệ thống sẽ triển khai trên dữ liệu tương lai, temporal split giúp mô phỏng điều kiện đó. Dùng dữ liệu cũ train, giai đoạn sau validation và giai đoạn mới nhất test. Không dùng test để chọn normalization, vocabulary, checkpoint hay decoding parameters.

### 11.4. Augmentation sau split

Chia tập trước khi augmentation. Các bản augmented của cùng audio gốc phải ở cùng split với bản gốc. Nếu tạo noise-augmented version ở train và giữ clean original ở test, điều đó có thể hợp lệ như robustness evaluation; nhưng không được để cùng recording leakage ngoài mục tiêu thiết kế.

## 12. Python: kiểm tra manifest và metadata audio

Ví dụ sau dùng CSV làm manifest và soundfile để đọc metadata. Đường dẫn audio được hiểu tương đối với thư mục gốc corpus.

~~~python
import csv
from pathlib import Path
import soundfile as sf


REQUIRED_COLUMNS = {
    "utterance_id",
    "audio_path",
    "transcript",
    "speaker_id",
    "session_id",
}


def validate_manifest(manifest_path, corpus_root):
    manifest_path = Path(manifest_path)
    corpus_root = Path(corpus_root)

    seen_ids = set()
    problems = []
    records = []

    with manifest_path.open(
        "r", encoding="utf-8-sig", newline=""
    ) as handle:
        reader = csv.DictReader(handle)

        missing = REQUIRED_COLUMNS - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"Missing columns: {sorted(missing)}")

        for row_number, row in enumerate(reader, start=2):
            utterance_id = row["utterance_id"].strip()
            relative_path = row["audio_path"].strip()
            transcript = row["transcript"].strip()

            if not utterance_id:
                problems.append((row_number, "empty utterance_id"))
                continue

            if utterance_id in seen_ids:
                problems.append((row_number, "duplicate utterance_id"))
            seen_ids.add(utterance_id)

            if not relative_path:
                problems.append((row_number, "empty audio_path"))
                continue

            audio_path = corpus_root / relative_path
            if not audio_path.is_file():
                problems.append((row_number, "audio file missing"))
                continue

            if not transcript:
                problems.append((row_number, "empty transcript"))

            try:
                info = sf.info(str(audio_path))
            except Exception as exc:
                problems.append(
                    (row_number, f"audio decode/header error: {exc}")
                )
                continue

            if info.frames <= 0 or info.samplerate <= 0:
                problems.append((row_number, "invalid audio metadata"))
                continue

            duration = info.frames / info.samplerate

            records.append({
                "utterance_id": utterance_id,
                "audio_path": str(audio_path),
                "sample_rate": info.samplerate,
                "channels": info.channels,
                "duration": duration,
                "transcript": transcript,
            })

    return records, problems
~~~

Hàm này kiểm tra header và metadata cơ bản. Đọc được header không bảo đảm toàn bộ audio giải mã thành công; với corpus quan trọng, nên decode toàn file hoặc kiểm tra một quy trình đọc waveform đầy đủ.

### 12.1. Kiểm tra thời lượng và tỷ lệ transcript

~~~python
def transcript_rate(transcript, duration):
    tokens = transcript.split()
    if duration <= 0:
        return None
    return len(tokens) / duration


def find_duration_outliers(records, min_seconds=0.2, max_seconds=30.0):
    outliers = []

    for record in records:
        duration = record["duration"]
        if duration < min_seconds or duration > max_seconds:
            outliers.append({
                "utterance_id": record["utterance_id"],
                "duration": duration,
                "token_rate": transcript_rate(
                    record["transcript"], duration
                ),
            })

    return outliers
~~~

Các giá trị min/max chỉ là ví dụ cho utterance ngắn. Cần điều chỉnh theo corpus: câu trả lời một từ có thể ngắn hơn, trong khi audiobook có thể có utterance dài hơn nhiều.

### 12.2. Kiểm tra clipping cơ bản

~~~python
import numpy as np
import soundfile as sf


def audio_level_stats(audio_path, near_clip_threshold=0.999):
    waveform, sample_rate = sf.read(
        str(audio_path),
        dtype="float32",
        always_2d=True,
    )

    peak = float(np.max(np.abs(waveform)))
    rms = float(np.sqrt(np.mean(np.square(waveform))))
    near_clip_ratio = float(
        np.mean(np.abs(waveform) >= near_clip_threshold)
    )

    return {
        "sample_rate": sample_rate,
        "channels": waveform.shape[1],
        "peak": peak,
        "rms": rms,
        "near_clip_ratio": near_clip_ratio,
    }
~~~

Near-clip ratio là cờ cảnh báo để review, không phải quyết định loại file tự động. Codec lossy, gain và đặc tính thiết bị có thể ảnh hưởng giá trị.

## 13. Python: chuẩn hóa transcript nhất quán

### 13.1. Unicode NFC và whitespace

~~~python
import re
import unicodedata


def normalize_transcript(text):
    text = unicodedata.normalize("NFC", text)
    text = text.strip()
    text = re.sub(r"\s+", " ", text)
    return text
~~~

Hàm này chỉ chuẩn hóa Unicode NFC và khoảng trắng. Nó không tự lowercase, bỏ dấu câu, chuẩn hóa số hay xóa filler. Các bước đó phải là chính sách rõ ràng của dự án.

### 13.2. Scoring normalization

Ví dụ một scoring normalizer có lowercase và loại một số punctuation:

~~~python
import re
import unicodedata


PUNCTUATION_PATTERN = r"""[.,!?;:"“”‘’()\[\]{}]"""


def normalize_for_scoring(text):
    text = unicodedata.normalize("NFC", text)
    text = text.casefold()
    text = re.sub(PUNCTUATION_PATTERN, " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()
~~~

Đây chỉ là ví dụ. Với tiếng Việt, không bỏ dấu. Nếu dấu câu có ý nghĩa đánh giá, không dùng bước loại punctuation. Nếu cần word-level WER, hãy chạy cùng word segmenter cho reference và hypothesis sau normalization.

### 13.3. Giữ raw và normalized text

Manifest có thể lưu:
- transcript_raw;
- transcript_normalized;
- normalization_version;
- annotation_guideline_version.

Không nên ghi đè raw transcript bằng bản đã chuẩn hóa vì có thể cần audit, thay đổi scoring policy hoặc huấn luyện một tác vụ khác.

## 14. Python: tính WER và CER

### 14.1. Hàm edit distance có đếm S/D/I

~~~python
def edit_counts(reference_units, hypothesis_units):
    n = len(reference_units)
    m = len(hypothesis_units)

    # Mỗi ô lưu (edit_distance, substitutions, deletions, insertions).
    dp = [[None] * (m + 1) for _ in range(n + 1)]
    dp[0][0] = (0, 0, 0, 0)

    for i in range(1, n + 1):
        prev = dp[i - 1][0]
        dp[i][0] = (prev[0] + 1, prev[1], prev[2] + 1, prev[3])

    for j in range(1, m + 1):
        prev = dp[0][j - 1]
        dp[0][j] = (prev[0] + 1, prev[1], prev[2], prev[3] + 1)

    for i in range(1, n + 1):
        for j in range(1, m + 1):
            if reference_units[i - 1] == hypothesis_units[j - 1]:
                prev = dp[i - 1][j - 1]
                diagonal = (prev[0], prev[1], prev[2], prev[3])
            else:
                prev = dp[i - 1][j - 1]
                diagonal = (
                    prev[0] + 1,
                    prev[1] + 1,
                    prev[2],
                    prev[3],
                )

            prev = dp[i - 1][j]
            deletion = (
                prev[0] + 1,
                prev[1],
                prev[2] + 1,
                prev[3],
            )

            prev = dp[i][j - 1]
            insertion = (
                prev[0] + 1,
                prev[1],
                prev[2],
                prev[3] + 1,
            )

            dp[i][j] = min(
                diagonal, deletion, insertion,
                key=lambda item: item[0],
            )

    return dp[n][m]


def wer(reference, hypothesis, tokenizer=str.split):
    ref_units = tokenizer(reference)
    hyp_units = tokenizer(hypothesis)

    if len(ref_units) == 0:
        return None

    edits, substitutions, deletions, insertions = edit_counts(
        ref_units, hyp_units
    )

    return {
        "wer": edits / len(ref_units),
        "substitutions": substitutions,
        "deletions": deletions,
        "insertions": insertions,
        "reference_units": len(ref_units),
    }


def cer(reference, hypothesis):
    # list(str) đếm Unicode code point, không phải grapheme cluster.
    ref_chars = list(reference)
    hyp_chars = list(hypothesis)

    if len(ref_chars) == 0:
        return None

    edits, substitutions, deletions, insertions = edit_counts(
        ref_chars, hyp_chars
    )

    return {
        "cer": edits / len(ref_chars),
        "substitutions": substitutions,
        "deletions": deletions,
        "insertions": insertions,
        "reference_characters": len(ref_chars),
    }
~~~

Hàm dùng quy hoạch động và trả về số phép chỉnh sửa tối thiểu cùng một cách đếm S/D/I. Khi có nhiều alignment cùng edit distance, cách phân loại substitution/deletion/insertion có thể khác nhau dù tổng WER không đổi.

### 14.2. Ví dụ sử dụng

~~~python
reference = "tôi muốn uống nước"
hypothesis = "tôi muốn uống trà"

result = wer(reference, hypothesis)
print(result)
# WER = 0.25 với whitespace tokenization
~~~

Để tính CER, chuẩn hóa cả hai chuỗi bằng cùng scoring policy rồi truyền vào hàm cer. Nếu cần grapheme-level CER, phải dùng thư viện Unicode segmentation phù hợp thay vì list(str).

### 14.3. Tính corpus-level WER

Không nên chỉ lấy trung bình WER từng câu nếu muốn báo corpus-level WER. Có thể cộng S/D/I và reference units:

~~~python
def corpus_wer(pairs, tokenizer=str.split):
    total_s = 0
    total_d = 0
    total_i = 0
    total_n = 0

    for reference, hypothesis in pairs:
        ref_units = tokenizer(reference)
        hyp_units = tokenizer(hypothesis)

        if not ref_units:
            continue

        _, s, d, i = edit_counts(ref_units, hyp_units)
        total_s += s
        total_d += d
        total_i += i
        total_n += len(ref_units)

    if total_n == 0:
        return None

    return {
        "wer": (total_s + total_d + total_i) / total_n,
        "S": total_s,
        "D": total_d,
        "I": total_i,
        "N": total_n,
    }
~~~

Các mẫu có reference rỗng bị bỏ qua trong ví dụ. Trong production, cần báo số mẫu bị bỏ qua và lý do; không được âm thầm làm thay đổi mẫu số đánh giá.

## 15. Đánh giá chất lượng corpus trước khi train

### 15.1. Chỉ số ở cấp dữ liệu

Có thể theo dõi:
- tỷ lệ file thiếu hoặc lỗi decode;
- tỷ lệ transcript rỗng;
- tỷ lệ duplicate utterance ID;
- tỷ lệ duplicate audio/checksum;
- phân bố duration;
- phân bố sample rate/channel;
- tỷ lệ clipping và silence;
- tỷ lệ transcript/audio duration outlier;
- tỷ lệ mẫu có annotation uncertainty;
- tỷ lệ mẫu cần adjudication.

### 15.2. Chỉ số nhất quán annotation

Trên phần dữ liệu double-annotated:
- WER/CER giữa hai annotator;
- tỷ lệ mẫu hoàn toàn trùng;
- tỷ lệ bất đồng tên riêng/số/filler;
- tỷ lệ vùng không rõ;
- tỷ lệ cần adjudication.

Inter-annotator WER cao có thể phản ánh audio khó hoặc guideline chưa rõ, không chỉ năng lực annotator. Phân tích theo nhóm giúp tìm nguyên nhân.

### 15.3. Kiểm tra phân bố corpus

Nên thống kê:
- số speaker;
- số session;
- giờ audio theo split;
- số utterance và tổng thời lượng;
- phân bố độ dài transcript;
- accent, domain, thiết bị và môi trường;
- số mẫu có overlap hoặc nhiều speaker;
- tỷ lệ từ hiếm, số, tên riêng và ngoại ngữ.

Một corpus lớn nhưng chỉ có vài speaker hoặc một điều kiện microphone có thể không tổng quát tốt.

## 16. Quy trình QA đề xuất

1. **Schema validation:** kiểm tra cột, kiểu dữ liệu, ID và đường dẫn.
2. **Audio integrity:** đọc metadata, decode, duration, sample rate, channel và clipping.
3. **Transcript validation:** Unicode, whitespace, ký tự bất thường, text rỗng và quy tắc viết.
4. **Pair validation:** nghe audio đối chiếu transcript, tập trung vào từ đầu/cuối, số và tên riêng.
5. **Timestamp validation:** kiểm tra segment bounds và alignment.
6. **Human review:** lấy mẫu ngẫu nhiên và mẫu rủi ro cao.
7. **Adjudication:** xử lý bất đồng và cập nhật guideline.
8. **Split validation:** speaker/session/time không leakage theo protocol.
9. **Corpus report:** ghi thống kê chất lượng, nhóm lỗi và số mẫu bị loại.
10. **Version release:** khóa manifest, transcript version, audio checksum và guideline.

### 16.1. Phân loại lỗi dữ liệu

Một taxonomy lỗi có thể gồm:

| Nhóm lỗi | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| Audio missing/corrupt | File không tồn tại, decode lỗi | Sửa nguồn hoặc loại có ghi nhận |
| Wrong pairing | Transcript không khớp audio | Đối chiếu lại nguồn, gán lại cặp |
| Truncated speech | Mất âm đầu/cuối | Cắt lại từ recording gốc |
| Transcript omission | Bỏ từ được nói | Sửa transcript |
| Transcript insertion | Thêm từ không có trong audio | Sửa transcript |
| Normalization mismatch | Khác viết hoa/số/dấu câu | Áp dụng guideline thống nhất |
| Unintelligible region | Không thể xác định lời | Gắn cờ hoặc loại theo policy |
| Speaker overlap | Nhiều người nói đồng thời | Annotation speaker-aware hoặc gắn cờ |
| Timestamp error | Segment ngoài duration | Re-align hoặc sửa timestamp |
| Metadata error | Sai speaker/session/sample rate | Truy nguyên nguồn và sửa metadata |

Không gộp tất cả lỗi thành một nhãn “bad sample”; phân loại nguyên nhân giúp quyết định sửa, giữ hay loại.

## 17. Bài tập và tự đối chiếu

### 17.1. Đề bài

1. Một cặp ASR tối thiểu cần những thành phần nào? Vì sao chỉ có audio path và transcript đôi khi chưa đủ cho corpus dài?
2. Một file có 320.000 mẫu ở sample rate 16 kHz. Tính duration.
3. Vì sao không được chỉ đổi metadata 48 kHz thành 16 kHz?
4. Phân biệt recording, utterance và chunk.
5. Transcript strict verbatim và clean verbatim khác nhau thế nào? Khi nào phải chọn rõ một quy ước?
6. Reference có 100 token, alignment cho thấy 8 substitutions, 5 deletions và 2 insertions. Tính WER.
7. Một câu tiếng Việt có các cụm “học sinh” và “sinh viên”. Vì sao whitespace WER và word-segmented WER có thể khác nhau?
8. Forced alignment tạo timestamp cho transcript. Vì sao điều đó không chứng minh transcript đúng?
9. Một utterance dài 4 giây nhưng transcript có 60 token. Nên làm gì trước khi tự động loại mẫu?
10. Vì sao split theo utterance ngẫu nhiên có thể gây leakage khi nhiều utterance đến từ cùng recording?
11. Nếu transcript raw có Unicode NFD còn hypothesis là NFC, cần làm gì trước khi tính CER?
12. Tại sao cần báo corpus-level WER thay vì chỉ trung bình WER từng utterance?
13. Một dataset có nhiều audio clipping nhưng được thu từ môi trường triển khai có clipping tương tự. Có nên loại hết không?
14. Nêu ba loại mẫu nên ưu tiên trong human QA sampling.

### 17.2. Tự đối chiếu

1. Tối thiểu cần waveform/đoạn audio và transcript tương ứng. Corpus dài nên có utterance ID, source recording, speaker/session, timestamp và metadata để truy nguyên và chia tập.
2. \(320.000/16.000=20\) giây.
3. Metadata không thay đổi số mẫu/giây; audio sẽ bị phát/diễn giải sai tốc độ và tần số. Cần resample waveform.
4. Recording là file nguồn; utterance là đơn vị phát ngôn; chunk là đoạn nhỏ hơn được tạo từ utterance/recording cho model hoặc pipeline.
5. Strict giữ từ đệm, lặp và ngập ngừng theo guideline; clean có thể bỏ một số yếu tố không mang nội dung. Phải chọn rõ để train/test không lệch quy ước.
6. \(WER=(8+5+2)/100=0,15\), tức 15%.
7. Whitespace split coi từng tiếng viết là token; word segmentation có thể ghép nhiều tiếng thành một từ. Đơn vị căn chỉnh khác nhau làm S/D/I và mẫu số thay đổi.
8. Aligner ép transcript đã cung cấp vào waveform; transcript sai vẫn có thể tạo alignment có vẻ hợp lý. Cần nghe đối chiếu độc lập.
9. Kiểm tra duration và transcript/audio rate như heuristic, nghe lại audio, kiểm tra cắt đoạn, tốc độ nói và pairing. Không loại chỉ dựa trên một ngưỡng.
10. Chunk cùng recording chia sẻ speaker, noise, microphone và ngữ cảnh; train/test có thể chứa đoạn gần giống nhau. Split theo recording/session trước khi chunk.
11. Chuẩn hóa cả reference và hypothesis về cùng Unicode form, thường NFC theo policy, rồi mới tính CER.
12. Corpus-level WER cộng tổng lỗi và chia tổng reference units, trọng số theo số đơn vị. Mean sentence WER cho mỗi utterance trọng số bằng nhau nên có thể khác đáng kể.
13. Không tự động loại hết. Đánh giá clipping có phản ánh môi trường mục tiêu không; giữ nhóm hợp lệ và báo metric theo điều kiện, loại file hỏng không thể dùng.
14. Mẫu ngẫu nhiên; mẫu ASR confidence thấp/WER cao hoặc duration bất thường; mẫu theo speaker/thiết bị/noise/annotator mới. Nếu oversample nhóm lỗi, cần điều chỉnh khi ước lượng chất lượng toàn corpus.

## 18. Checklist chuẩn bị cặp âm thanh–văn bản

- [ ] Manifest có utterance ID duy nhất và audio path hợp lệ.
- [ ] Audio path trỏ đúng đoạn và transcript tương ứng.
- [ ] Source recording, speaker, session và timestamp được lưu khi cần.
- [ ] File audio đọc được; duration, sample rate và channel được kiểm tra.
- [ ] Resampling/downmix thực hiện bằng xử lý tín hiệu, không sửa metadata đơn thuần.
- [ ] Clipping, silence, noise và audio outlier được gắn cờ để review.
- [ ] Transcript theo strict/clean verbatim guideline nhất quán.
- [ ] Dấu tiếng Việt được giữ; Unicode normalization được cố định.
- [ ] Quy tắc dấu câu, số, viết tắt, tên riêng, filler và vùng không rõ được công bố.
- [ ] Raw transcript được giữ cùng normalized transcript và version.
- [ ] WER/CER dùng normalization và tokenization giống nhau cho reference/hypothesis.
- [ ] WER tiếng Việt ghi rõ syllable-level hay word-segmented.
- [ ] Timestamp/forced alignment được kiểm tra và không dùng thay transcript QA.
- [ ] Split theo speaker/session/recording/time phù hợp mục tiêu, tránh leakage.
- [ ] Human QA có sampling, double annotation và adjudication.
- [ ] Corpus report có thống kê lỗi, phân bố speaker/domain và mẫu bị loại.
- [ ] Manifest, audio checksum, guideline và normalization version được khóa cùng model data version.

**Kết luận:** Chất lượng mô hình nhận dạng tiếng nói bắt đầu từ chất lượng cặp âm thanh–văn bản. Manifest phải truy nguyên được file và đoạn; audio cần đúng sample rate, channel và ranh giới; transcript phải phản ánh lời nói theo một guideline nhất quán. WER/CER giúp định lượng sai khác nhưng không thay thế nghe kiểm tra, đặc biệt với tiếng Việt nơi whitespace tokenization thường đếm tiếng chứ không nhất thiết đếm từ vựng. Một corpus đáng tin cần kết hợp kiểm tra tự động, human review, timestamp validation, split chống leakage và versioning đầy đủ.
