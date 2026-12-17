# Đánh giá độ trễ, cửa sổ ngữ cảnh và chất lượng khi suy luận thời gian thực

Trong module **AI_DEEP_LEARNING**, các mạng nơ-ron cho giọng nói phải xử lý tín hiệu âm thanh theo thời gian, nhận biết nội dung và tạo đầu ra trong giới hạn latency của ứng dụng. Với suy luận offline, hệ thống có thể đợi toàn bộ bản ghi rồi mới xử lý. Với suy luận thời gian thực, audio đến từng phần; hệ thống phải phát ra kết quả khi người dùng vẫn đang nói hoặc ngay sau khi họ kết thúc. Một mô hình có WER tốt trên file hoàn chỉnh vẫn có thể không phù hợp nếu phản hồi quá chậm, cần nhìn quá xa vào tương lai hoặc không duy trì được tốc độ khi nhiều luồng hoạt động đồng thời.

Đánh giá speech model thời gian thực cần xem xét đồng thời **độ trễ**, **cửa sổ ngữ cảnh** và **chất lượng**. Độ trễ gồm thời gian thu nhận, buffering, tiền xử lý, suy luận, giải mã, endpointing và truyền kết quả. Cửa sổ ngữ cảnh quyết định mô hình được dùng bao nhiêu âm thanh quá khứ và tương lai khi tạo dự đoán. Chất lượng có thể suy giảm khi giảm chunk size, giới hạn lookahead hoặc cắt context để đáp ứng deadline. Vì vậy, cần đo cả chất lượng nhận dạng lẫn thời điểm kết quả có thể sử dụng.

Bài học thuộc chương **Mạng cho giọng nói** trình bày cách định nghĩa latency theo mốc thời gian, real-time factor, streaming/chunked inference, left context, right context, lookahead, cache và endpointing. Ta xây dựng protocol benchmark phát audio theo thời gian thực, đo p50/p95/p99 latency, WER/CER và deadline misses, đồng thời so sánh các cấu hình theo Pareto frontier. Ví dụ PyTorch minh họa đo thời gian CUDA, tính RTF và tổng hợp metrics; các phần thực hành giúp tránh benchmark sai do xử lý toàn bộ audio trước, bỏ qua queue hoặc dùng dữ liệu tương lai.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt suy luận offline, streaming và chunked inference cho speech models.
2. Xác định các thành phần tạo nên end-to-end latency của một hệ thống giọng nói.
3. Phân biệt first-partial latency, endpointing delay, finalization latency và model compute time.
4. Tính real-time factor (RTF), throughput và deadline miss rate.
5. Giải thích left context, right context, lookahead, chunk size và state/cache.
6. Phân tích ảnh hưởng của context window đến WER/CER, độ ổn định và khả năng phát hiện từ ở biên.
7. So sánh CTC, RNN-T và streaming Transformer ở góc nhìn latency và state management.
8. Thiết kế benchmark phát audio theo thời gian thay vì đưa toàn bộ file vào model ngay lập tức.
9. Đo latency bằng wall clock và CUDA events đúng cách.
10. Đánh giá p50/p95/p99, jitter, queueing delay và latency dưới tải đồng thời.
11. Đánh giá chất lượng bằng WER/CER và phân tích lỗi theo độ dài, noise, speaker và domain.
12. Thiết kế ablation cho chunk duration, lookahead, left context, batching và decoding.
13. Nhận diện các lỗi gây benchmark lạc quan như data leakage, cache reset sai và bỏ qua preprocessing.
14. Chọn cấu hình phù hợp với yêu cầu sản phẩm dựa trên trade-off chất lượng, latency, memory và throughput.

## 2. Offline inference và streaming inference

**Offline inference** nhận toàn bộ waveform hoặc utterance trước khi chạy mô hình. Hệ thống có thể sử dụng toàn bộ tín hiệu để tạo kết quả. Cách này phù hợp với xử lý file ghi âm, đánh giá batch hoặc tác vụ không yêu cầu phản hồi tức thời.

**Streaming inference** nhận audio theo các chunk liên tiếp. Mô hình phải duy trì trạng thái cần thiết giữa các chunk và tạo partial hypotheses khi đủ bằng chứng. Hệ thống không được dùng những mẫu audio chưa đến tại thời điểm dự đoán.

**Chunked inference** chia audio thành các đoạn có kích thước hữu hạn. Nó có thể là streaming thực sự nếu chunk được cung cấp theo lịch thời gian và trạng thái được chuyển đúng; cũng có thể chỉ là một cách chia file offline. Chia file thành chunk không tự động biến model thành streaming model.

### 2.1. Ví dụ luồng xử lý

```mermaid
flowchart TD
    A["Microphone / audio stream"] --> B["Capture buffer"]
    B --> C["Resample and feature extraction"]
    C --> D["Streaming model"]
    D --> E["Partial hypothesis"]
    E --> F["Stability / endpointing"]
    F --> G["Final transcript or event"]
    D --> H["State and cache"]
    H --> D
```

Trong mỗi bước, hệ thống có thể phát partial output rồi cập nhật lại khi nhận thêm audio. Kết quả cuối cùng chỉ được chốt khi mô hình hoặc endpointing logic xác định utterance đã kết thúc.

### 2.2. Vì sao offline score không đủ?

Một model offline có thể dùng cả phần sau của câu để sửa quyết định ở đầu câu. Streaming model có thể chưa nhận được phần đó nên phải đưa ra dự đoán với ngữ cảnh hạn chế. Nếu benchmark chỉ chạy file hoàn chỉnh, hệ thống có thể vô tình sử dụng lookahead không khả dụng trong triển khai.

Do đó, cần đánh giá theo đúng chế độ vận hành: audio đến tuần tự, giới hạn buffer, context, compute budget và điều kiện tải tương tự production.

## 3. Các thành phần của end-to-end latency

Độ trễ người dùng cảm nhận không chỉ là thời gian forward của neural network. Một pipeline speech thường có các thành phần:

1. **Capture latency:** thời gian microphone/audio driver tích lũy mẫu trước khi ứng dụng nhận được.
2. **Buffering latency:** thời gian chờ đủ mẫu cho frame hoặc chunk.
3. **Preprocessing latency:** resampling, channel conversion, normalization và feature extraction.
4. **Queueing latency:** thời gian chờ CPU/GPU hoặc inference server.
5. **Model latency:** thời gian encoder/decoder hoặc transducer xử lý dữ liệu.
6. **Decoding latency:** beam search, token filtering, language model fusion hoặc text normalization.
7. **Endpointing latency:** thời gian xác định người nói đã dừng và chốt transcript.
8. **Transport/rendering latency:** truyền kết quả và hiển thị tới ứng dụng.

Tổng latency phụ thuộc cách định nghĩa mốc đầu/cuối. Khi đo, phải ghi timestamp ở các điểm quan trọng thay vì chỉ đo một lệnh gọi model.

### 3.1. First partial latency

First partial latency đo thời gian từ lúc hệ thống bắt đầu nhận utterance đến khi có partial result đầu tiên:

\[
L_{\text{first}}=t_{\text{first-partial}}-t_{\text{audio-start}}.
\]

Chỉ số này cho biết người dùng phải chờ bao lâu trước khi thấy phản hồi đầu tiên. Nó phụ thuộc chunk accumulation, VAD, model startup, decoding và policy phát partial.

Một hệ thống có first partial nhanh vẫn có thể liên tục sửa transcript hoặc chậm chốt kết quả cuối.

### 3.2. Partial lag

Partial lag so sánh thời điểm kết quả được phát ra với thời điểm audio tương ứng đã được thu nhận. Nếu hệ thống phát một từ khi phần audio chứa từ đó đã đến được 700 ms, partial lag xấp xỉ 700 ms theo quy ước đo đó.

Cần định nghĩa alignment giữa token và audio span. Không thể tính partial lag chính xác chỉ từ thời điểm phát chuỗi nếu không biết token tương ứng với đoạn audio nào.

### 3.3. Finalization latency

Finalization latency đo khoảng thời gian từ mẫu audio cuối cùng của utterance đến khi transcript cuối được chốt:

\[
L_{\text{final}}=
t_{\text{final-output}}-t_{\text{last-audio-sample}}.
\]

Chỉ số này gồm VAD hangover/endpointing, phần audio lookahead còn thiếu, inference cuối, decoding và truyền kết quả. Với một số ứng dụng, finalization latency quan trọng hơn first partial latency.

### 3.4. Model compute latency

Model compute latency đo thời gian phần model xử lý một chunk hoặc một utterance. Nó không bao gồm đầy đủ capture, buffering, queueing hay endpointing nếu các thành phần đó nằm ngoài vùng đo.

Nên báo riêng model latency và end-to-end latency để biết nút thắt nằm ở neural network hay hệ thống bao quanh.

## 4. Real-time factor (RTF)

Real-time factor so sánh thời gian xử lý với thời lượng audio:

\[
RTF=\frac{T_{\text{processing}}}{T_{\text{audio}}}.
\]

- RTF = 1: xử lý mất đúng bằng thời lượng audio.
- RTF < 1: xử lý nhanh hơn tốc độ phát audio trong phép đo tương ứng.
- RTF > 1: xử lý chậm hơn tốc độ phát audio.

Ví dụ, xử lý 30 giây audio mất 6 giây:

\[
RTF=\frac{6}{30}=0.2.
\]

### 4.1. RTF không bảo đảm latency thấp

Một hệ thống có RTF trung bình 0,2 vẫn có thể tạo latency cao nếu chờ chunk dài, queue bị dồn hoặc endpointing chậm. RTF thường phản ánh throughput xử lý, còn latency phản ánh thời điểm một kết quả cụ thể sẵn sàng.

Với streaming, cần đo RTF theo từng chunk và theo toàn phiên, đồng thời đo thời gian chờ buffer và queue.

### 4.2. Throughput

Có thể báo throughput theo audio seconds per wall-clock second:

\[
Throughput=
\frac{\text{audio seconds processed}}
{\text{wall-clock seconds}}.
\]

Throughput cao cho biết server xử lý được nhiều audio trong một đơn vị thời gian. Nó không thay thế latency per stream: batching lớn có thể tăng throughput nhưng khiến từng stream phải chờ lâu hơn.

## 5. Chunk size và buffering latency

Chunk size là lượng audio được gom trước khi đưa vào model. Nếu sample rate là `f_s` và chunk duration là `T_c`:

\[
N_c=\lfloor f_s T_c\rfloor.
\]

Ví dụ ở 16 kHz:
- Chunk 20 ms có 320 mẫu.
- Chunk 100 ms có 1.600 mẫu.
- Chunk 500 ms có 8.000 mẫu.

Chunk nhỏ cho phép phản hồi thường xuyên hơn nhưng tăng số lần gọi model, overhead kernel và chi phí scheduling. Chunk lớn giảm overhead và có thể tăng hiệu quả tính toán nhưng phải đợi lâu hơn trước khi xử lý.

### 5.1. Trade-off

| Chunk duration | Lợi ích | Rủi ro |
|---|---|---|
| Rất ngắn | Partial output thường xuyên, buffering nhỏ | Thiếu ngữ cảnh, overhead gọi model lớn |
| Trung bình | Cân bằng latency và context | Cần chọn theo kiến trúc và tác vụ |
| Dài | Tận dụng batch/kernel tốt, context cục bộ nhiều hơn | Tăng wait time và first response delay |

Chunk size không nên chọn chỉ theo benchmark throughput. Cần xem first partial, finalization, WER/CER và deadline miss rate.

### 5.2. Buffering latency do chunk accumulation

Nếu ứng dụng đợi đủ chunk duration T_c mới gọi model, mẫu đầu tiên trong chunk có thể chờ gần T_c trước khi được xử lý. Với audio đến liên tục và xử lý ngay khi đủ chunk, thời gian chờ trung bình do accumulation thường gần một nửa chunk duration nếu thời điểm đến phân bố đều; giá trị thực phụ thuộc lịch scheduler và cách đo.

Ngoài chunk duration, frame window của feature extractor cũng có thể cần lookahead để tính frame ở biên.

## 6. Cửa sổ ngữ cảnh: left context và right context

Trong streaming speech, context thường được chia thành:

- **Left context:** audio quá khứ đã nhận và có thể dùng để dự đoán hiện tại.
- **Current chunk:** audio mới đang được xử lý.
- **Right context/lookahead:** audio tương lai mà mô hình đợi thêm trước khi chốt output.

```mermaid
flowchart LR
    A["Left context"] --> B["Current chunk"]
    B --> C["Right lookahead"]
    A -.-> D["Model output"]
    B -.-> D
    C -.-> D
```

Left context dài có thể giúp phân biệt âm vị, từ và ngữ cảnh câu. Right context có thể giúp xử lý âm cuối, đồng âm, ranh giới từ và quyết định phụ thuộc phần tiếp theo. Tuy nhiên, right context đòi hỏi chờ audio tương lai, trực tiếp làm tăng algorithmic latency.

### 6.1. Left context

Left context là phần audio đã qua hoặc hidden states được giữ lại từ trước. Nó có thể là:
- Một cửa sổ waveform/feature cố định.
- Encoder hidden states từ các chunk trước.
- Convolution cache.
- Attention key/value cache.
- Recurrent state trong RNN/transducer.

Giữ left context giúp model không phải xử lý lại toàn bộ lịch sử ở mỗi chunk. Tuy nhiên, context quá dài tăng memory hoặc chi phí attention nếu cache không được quản lý.

### 6.2. Right context và lookahead

Lookahead là lượng audio tương lai mà model cần trước khi tạo output ổn định. Nếu lookahead là 200 ms, một dự đoán ở thời điểm t có thể phải đợi thêm khoảng 200 ms audio.

Lookahead bằng 0 không có nghĩa toàn hệ thống không có latency: vẫn còn chunk accumulation, feature windows, compute, queueing và endpointing. Một số feature extractors cần frame window centered nên bản thân frontend có thể đòi hỏi mẫu tương lai; streaming implementation cần dùng causal framing hoặc tính chính xác độ trễ biên.

### 6.3. Context window và attention window

Với Transformer streaming, attention có thể giới hạn vào một vùng thời gian:
- Local attention: mỗi chunk nhìn một số frame trước đó.
- Chunkwise attention: xử lý theo block và cho phép một lượng lookahead xác định.
- Memory/cache attention: giữ biểu diễn quá khứ để tái sử dụng.
- Blockwise causal attention: không nhìn frame tương lai ngoài giới hạn cho phép.

Giới hạn attention window giúp kiểm soát memory/compute, nhưng nếu cắt quá mạnh, thông tin dài hạn có thể bị mất.

## 7. Receptive field của frontend và convolution

Không chỉ Transformer attention mới có context. Convolutional frontend cũng có receptive field theo thời gian. Một tầng convolution với kernel k, dilation d và stride s mở rộng receptive field và thay đổi độ phân giải thời gian.

Nếu stack nhiều tầng, receptive field đầu ra phụ thuộc toàn bộ kernel, dilation và stride. Một frame output có thể tổng hợp nhiều frame input; do đó latency và timestamp alignment cần tính theo frontend thực tế.

### 7.1. STFT window và frame shift

Với log-Mel features, window length xác định lượng mẫu dùng cho mỗi frame, còn hop length xác định khoảng cách giữa hai frame. Nếu dùng centered STFT, frame ở biên có thể cần mẫu ở cả hai phía quanh thời điểm đại diện. Trong streaming, điều này có thể tạo lookahead xấp xỉ phần nửa cửa sổ phía sau, tùy implementation.

Không suy ra algorithmic latency chỉ từ hop length. Cần kiểm tra center, padding và cách streaming feature extractor phát frame.

### 7.2. Cumulative latency

Nếu frontend đợi 25 ms để hoàn tất frame, chunk scheduler đợi thêm 100 ms và model cần 40 ms compute, thì tổng thời gian chờ có thể cộng dồn theo pipeline. Một số stage chạy song song hoặc pipeline overlap, nên không phải lúc nào tổng latency bằng phép cộng đơn giản; timestamp instrumentation sẽ cho biết thực tế.

## 8. Streaming architectures cho speech

Các họ kiến trúc có đặc điểm streaming khác nhau.

| Kiến trúc | Cách tạo output | Trạng thái/context | Điểm cần đo |
|---|---|---|---|
| CTC encoder | Frame-level token probabilities rồi collapse | Encoder thường cần causal/chunked context để streaming | Frame latency, blank behavior, chunk stitching |
| RNN-T | Joint network kết hợp encoder frames và predictor state | Encoder state và label predictor state | Token emission delay, search cost, state reset |
| Streaming Transformer | Chunked/local causal attention | KV/cache hoặc memory states | Lookahead, cache size, attention compute |
| Streaming Conformer | Convolution + attention theo chunk | Conv cache và attention cache | Context, chunk schedule, subsampling delay |
| Offline encoder-decoder | Thường chờ source/utterance rồi decode | Có thể dùng toàn bộ source | Không mặc định là streaming chỉ vì có thể chia input |

### 8.1. CTC

CTC tạo phân phối trên vocabulary cộng blank ở từng frame. Decoder collapse các chuỗi lặp và blank thành transcript. Streaming CTC cần encoder phát frame theo thời gian và duy trì context/cache hợp lệ.

Nếu encoder là bidirectional và nhìn toàn bộ utterance, việc chia input sau đó không làm nó thành causal model. Cần kiến trúc hoặc chế độ chunked được thiết kế để không dùng tương lai vượt giới hạn.

### 8.2. RNN-T

RNN-T gồm encoder acoustic, prediction network và joint network. Prediction network duy trì trạng thái theo các token đã phát; encoder duy trì trạng thái theo audio. Mô hình có thể phát token khi có đủ bằng chứng mà không cần đợi toàn utterance.

Latency phụ thuộc encoder chunk/lookahead, blank emissions, beam/search strategy và chính sách commit token. Cần đo cả thời gian đến token đầu tiên lẫn thời gian chốt transcript.

### 8.3. Streaming Transformer/Conformer

Streaming Transformer thường giới hạn attention bằng causal mask, local window hoặc chunkwise lookahead. Conformer bổ sung convolution để mô hình hóa local patterns. Khi dùng cache, cần xác định frame nào được giữ, frame nào bị loại và cache có được reset đúng session không.

Một Transformer offline với full bidirectional attention không thể được xem là streaming chỉ bằng cách gọi forward trên từng chunk; cách đó có thể thay đổi output và làm mất thông tin mà model đã được huấn luyện để sử dụng.

### 8.4. Encoder-decoder speech models

Một số speech encoder-decoder được thiết kế chủ yếu cho offline transcription. Có thể chia audio dài thành chunk để giới hạn memory, nhưng chunking không đảm bảo partial hypotheses ổn định hay latency thấp. Cần đánh giá đúng checkpoint, tokenizer, timestamping và quy tắc stitching.

## 9. State, cache và reset theo session

Streaming model thường có state xuyên chunk. Ví dụ:
- Recurrent hidden state.
- Convolution cache.
- Attention key/value cache.
- Predictor state của RNN-T.
- Decoder history hoặc partial token state.

State cần được gắn với đúng stream/session. Nếu reset mỗi chunk, model mất ngữ cảnh. Nếu không reset khi bắt đầu recording mới, thông tin từ người nói hoặc phiên trước có thể rò sang phiên sau.

### 9.1. State ownership

Mỗi stream cần state riêng. Khi batch nhiều stream, scheduler phải giữ ánh xạ stream ID, batch slot và cache. Nếu slot được tái sử dụng sau khi một stream kết thúc, phải reset toàn bộ state liên quan trước khi gán stream mới.

### 9.2. Cache length

Cache dài có thể tăng memory và latency. Có thể giới hạn cache bằng sliding window hoặc memory compression, nhưng cần đo ảnh hưởng đến chất lượng. Nếu loại bỏ quá nhiều lịch sử, model có thể mất tham chiếu dài hạn, tên riêng hoặc ngữ cảnh đã xuất hiện trước đó.

### 9.3. Chunk equivalence

Một test quan trọng là so sánh output khi xử lý full sequence trong chế độ tương thích với output khi chia cùng sequence thành các chunk. Với streaming model, output không nhất thiết trùng hoàn toàn ở biên do lookahead và decoding policy, nhưng phải khớp trong tolerance/contract đã định nghĩa.

## 10. Endpointing và finalization

Endpointing xác định khi nào người nói đã kết thúc utterance để hệ thống chốt transcript. Endpointing có thể dựa trên VAD, silence duration, acoustic end-of-speech model hoặc logic kết hợp.

### 10.1. Endpointing delay

Nếu VAD chờ 500 ms im lặng trước khi xác nhận kết thúc, hệ thống thêm khoảng chờ đó sau khi người nói dừng. Ngưỡng ngắn giúp final output nhanh nhưng có thể cắt nhầm khoảng dừng giữa câu. Ngưỡng dài giảm false endpoint nhưng tăng finalization latency.

### 10.2. Partial hypotheses và stability

Một model có thể phát partial transcript rồi sửa các từ trước đó khi có thêm audio. Điều này giúp phản hồi sớm nhưng giao diện có thể nhấp nháy hoặc thay đổi nội dung liên tục.

Có thể dùng commit policy:
- Chỉ hiển thị phần transcript ổn định.
- Giữ một vùng cuối chưa commit để có thể sửa.
- Chỉ chốt toàn bộ khi endpointing xác nhận.
- Gắn timestamp hoặc revision ID cho partials.

### 10.3. Endpointing và chunk boundaries

Chunk boundary không đồng nghĩa utterance boundary. Không nên reset state hoặc chốt transcript chỉ vì hết một chunk. Nếu người nói ngừng ngắn giữa hai từ hoặc mệnh đề, VAD có thể cần hangover/context để không cắt nhầm.

## 11. Đo chất lượng nhận dạng

### 11.1. Word Error Rate

WER thường được định nghĩa:

\[
WER=\frac{S+D+I}{N},
\]

trong đó S là số substitution, D là deletion, I là insertion và N là số từ trong reference. WER có thể lớn hơn 1 nếu số lỗi nhiều hơn số từ tham chiếu.

Cần cố định normalization, tokenization, punctuation/case policy và cách xử lý số. Với tiếng Việt, khoảng trắng thường tách âm tiết; nếu benchmark dùng word-level WER, cần quy định word segmentation nhất quán. Có thể báo CER bổ sung để giảm phụ thuộc segmentation.

### 11.2. Character Error Rate

\[
CER=\frac{S_c+D_c+I_c}{N_c}.
\]

CER hữu ích khi ranh giới từ khác nhau hoặc với ngôn ngữ có cách phân tách từ phức tạp. Tuy nhiên CER vẫn không phản ánh đầy đủ mức độ nghiêm trọng của lỗi ngữ nghĩa.

### 11.3. Domain và noise slices

Không chỉ báo WER trung bình. Nên phân tích theo:
- Utterance duration.
- Speaker/accent.
- Noise level và SNR.
- Microphone/channel.
- Speaking rate.
- Code-switching và từ hiếm.
- Câu có số, tên riêng, thuật ngữ.
- Audio bị clipping hoặc có silence dài.

Một cấu hình streaming có thể tốt trên câu ngắn nhưng suy giảm rõ với câu dài hoặc tốc độ nói nhanh.

## 12. Đo latency và deadline behavior

Một benchmark thực tế cần ghi timestamp cho mỗi stream và mỗi chunk.

Các timestamp gợi ý:
- t_capture_start: mẫu đầu tiên được thu.
- t_chunk_ready: đủ dữ liệu để tạo chunk.
- t_preprocess_done: feature sẵn sàng.
- t_infer_start/t_infer_done: model bắt đầu/kết thúc.
- t_partial_emit: partial output được phát.
- t_audio_end: mẫu cuối utterance được thu.
- t_endpoint: endpointing xác nhận kết thúc.
- t_final_emit: final output được phát.

### 12.1. Latency distributions

Báo percentile thay vì chỉ mean:
- p50: mức latency điển hình.
- p95: latency mà 95% trường hợp không vượt.
- p99: đuôi latency, quan trọng với dịch vụ tương tác.

Mean thấp có thể che giấu một tỷ lệ nhỏ request rất chậm. Với real-time service, p95/p99 và deadline miss rate thường quan trọng.

### 12.2. Deadline miss rate

Nếu ứng dụng yêu cầu partial result trong D milliseconds sau một mốc audio, deadline miss rate:

\[
MissRate=
\frac{\#\{\text{events with latency}>D\}}
{\#\{\text{events}\}}.
\]

Cần định nghĩa event: chunk, partial, utterance hay final result. So sánh hai hệ thống chỉ có ý nghĩa khi cùng deadline và cùng mốc thời gian.

### 12.3. Queueing và concurrency

Một model chạy nhanh trên một stream có thể chậm khi nhiều stream đồng thời. GPU batching có thể tăng utilization nhưng làm một stream chờ thêm để gom batch. Dynamic batching cần cân bằng maximum batch wait, throughput và per-stream latency.

Đánh giá ở nhiều mức concurrency và báo latency distribution theo tải, không chỉ ở batch size 1.

## 13. Đo latency đúng cách trong PyTorch

time.perf_counter() đo wall-clock duration trên CPU. Với CUDA, kernel launch bất đồng bộ; nếu không synchronize, thời gian đo có thể chỉ phản ánh thời điểm gửi lệnh chứ chưa phải lúc GPU hoàn tất.

CUDA events đo thời gian trên device stream. Để đo end-to-end, cần tính thêm preprocessing, chuyển dữ liệu và postprocessing theo đúng phạm vi đã định nghĩa.

### 13.1. Đo model step bằng CUDA events

```python
import torch

def measure_cuda_step(model, inputs, warmup=10, repeats=50):
    model.eval()

    with torch.inference_mode():
        for _ in range(warmup):
            _ = model(**inputs)

        torch.cuda.synchronize()
        start = torch.cuda.Event(enable_timing=True)
        end = torch.cuda.Event(enable_timing=True)

        samples_ms = []
        for _ in range(repeats):
            start.record()
            _ = model(**inputs)
            end.record()
            end.synchronize()
            samples_ms.append(start.elapsed_time(end))

    values = torch.tensor(samples_ms)
    return {
        "mean_ms": values.mean().item(),
        "p50_ms": torch.quantile(values, 0.50).item(),
        "p95_ms": torch.quantile(values, 0.95).item(),
        "p99_ms": torch.quantile(values, 0.99).item(),
    }
```

Ví dụ này đo thời gian GPU của một forward call khi inputs đã ở đúng device. Nó chưa bao gồm audio capture, feature extraction, queueing hoặc decode nếu các bước đó nằm ngoài model call. Với model có nhiều CUDA streams, phải bảo đảm events được ghi trên stream phù hợp.

### 13.2. Đo wall-clock end-to-end

```python
import time
import numpy as np

def percentile_report(latencies_ms):
    values = np.asarray(latencies_ms, dtype=np.float64)
    return {
        "mean_ms": float(values.mean()),
        "p50_ms": float(np.percentile(values, 50)),
        "p95_ms": float(np.percentile(values, 95)),
        "p99_ms": float(np.percentile(values, 99)),
    }


def measure_pipeline(process_one, chunks, warmup=5):
    for chunk in chunks[:warmup]:
        process_one(chunk)

    latencies = []
    for chunk in chunks[warmup:]:
        start = time.perf_counter()
        process_one(chunk)
        elapsed_ms = (time.perf_counter() - start) * 1000
        latencies.append(elapsed_ms)

    return percentile_report(latencies)
```

Hàm này đo wall-clock của process_one trong môi trường đồng bộ. Nếu pipeline chạy bất đồng bộ hoặc trả về trước khi GPU hoàn tất, cần đợi completion/future hoặc synchronize đúng nơi. Warmup phải đại diện workload thực và không được tính vào kết quả.

### 13.3. Đo RTF

```python
def real_time_factor(processing_seconds, audio_seconds):
    if audio_seconds <= 0:
        raise ValueError("audio_seconds phải dương")
    return processing_seconds / audio_seconds


rtf = real_time_factor(
    processing_seconds=6.0,
    audio_seconds=30.0,
)
print(rtf)  # 0.2
```

Khi tính RTF, nêu rõ processing time có gồm decode, preprocessing và queueing hay không. Với streaming, nên báo thêm RTF theo chunk và latency thực tế.

## 14. Mô phỏng audio đến theo thời gian

Benchmark streaming không nên nạp toàn bộ recording vào model ngay lập tức rồi đo tổng thời gian. Cần mô phỏng thời điểm mỗi chunk đến.

Ví dụ đơn giản dưới đây dùng một clock giả lập. arrival_times là thời điểm chunk đến kể từ lúc phát audio; service_times là thời gian hệ thống xử lý chunk. Mô hình hàng đợi một worker:

```python
def simulate_single_worker(arrival_times, service_times):
    finish_times = []
    queue_waits = []
    worker_free_at = 0.0

    for arrival, service in zip(arrival_times, service_times):
        start = max(arrival, worker_free_at)
        finish = start + service
        queue_waits.append(start - arrival)
        finish_times.append(finish)
        worker_free_at = finish

    return finish_times, queue_waits


# Chunk đến mỗi 100 ms, xử lý mỗi chunk mất 70 ms.
arrivals = [0.0, 0.1, 0.2, 0.3, 0.4]
services = [0.07] * len(arrivals)

finishes, waits = simulate_single_worker(arrivals, services)
print("queue waits:", waits)
print("finish times:", finishes)
```

Đây là mô hình hàng đợi giản lược, không mô phỏng GPU batching, parallel preprocessing hoặc nhiều stream. Nó giúp thấy rằng nếu service time vượt arrival interval trong thời gian dài, queue wait sẽ tăng dần và hệ thống không còn theo kịp audio.

### 14.1. Audio-time scheduling

Nếu chunk duration là 100 ms, chunk thứ k có thời điểm audio-ready xấp xỉ (k+1) × 100 ms kể từ khi stream bắt đầu, cộng capture/transport delay. Benchmark phải giữ timestamp này để tính output lag, thay vì đo chỉ thời gian chạy model.

### 14.2. Không dùng future audio

Khi replay recording offline, chỉ đưa chunk đã đến theo lịch vào model. Nếu code vô tình trích feature từ toàn file hoặc dùng centered windows cần mẫu tương lai chưa đến, benchmark không còn phản ánh streaming contract.

## 15. Context window ablation

Một benchmark context cần thay đổi riêng left context và right lookahead để hiểu đóng góp của từng phần.

Ví dụ ma trận thí nghiệm:

| Cấu hình | Left context | Right lookahead | Mục tiêu |
|---|---:|---:|---|
| A | 0.5 s | 0 ms | Baseline context ngắn, causal |
| B | 2 s | 0 ms | Tăng thông tin quá khứ |
| C | 2 s | 100 ms | Thêm lookahead nhỏ |
| D | 2 s | 300 ms | Đánh giá chất lượng khi chờ tương lai |
| E | 5 s | 100 ms | Kiểm tra lợi ích của lịch sử dài |

Các con số là ví dụ thiết kế, không phải cấu hình tối ưu mặc định. Cần kiểm tra memory, cache policy và tính hợp lệ của model.

### 15.1. Tách biến độc lập

Nếu đồng thời thay chunk size, lookahead, beam size và batch size, không thể biết yếu tố nào làm WER/latency thay đổi. Mỗi ablation nên giữ các yếu tố khác cố định hoặc dùng factorial design có kế hoạch.

### 15.2. Chất lượng theo thời điểm

Ngoài final WER, có thể đánh giá partial transcript tại các mốc audio progress: 25%, 50%, 75% và 100% utterance. Điều này cho biết mô hình tạo nội dung đúng sớm đến đâu và mức độ chỉnh sửa sau đó.

### 15.3. Stability of partials

Đếm số lần token đã hiển thị bị sửa hoặc xóa trước khi final. Một hệ thống phát partial rất sớm nhưng liên tục thay đổi có thể gây trải nghiệm kém. Có thể đo revision rate, committed-token accuracy và thời gian từ token đầu tiên xuất hiện đến lúc token đó ổn định.

## 16. Chất lượng, latency và Pareto frontier

Một cấu hình thường không tối ưu đồng thời cả WER và latency. Tăng lookahead hoặc chunk duration có thể cải thiện nhận dạng nhưng tăng thời gian chờ. Giảm context có thể tăng tốc nhưng làm lỗi từ hiếm hoặc phụ thuộc ngữ cảnh nhiều hơn.

Một cấu hình là Pareto-dominated nếu có cấu hình khác vừa có latency không lớn hơn vừa có error rate không cao hơn, và ít nhất một trong hai tốt hơn.

```mermaid
flowchart LR
    A["More context / lookahead"] --> B["Potentially lower WER"]
    A --> C["Higher algorithmic latency"]
    D["Smaller chunks"] --> E["Earlier partials"]
    D --> F["More scheduling overhead"]
    G["Larger batches"] --> H["Higher throughput"]
    G --> I["Potential queueing delay"]
```

### 16.1. Chọn theo SLO

Ví dụ ứng dụng có thể yêu cầu:
- p95 partial latency dưới một ngưỡng.
- p95 finalization latency dưới một ngưỡng.
- WER không vượt giới hạn trên validation/test.
- Deadline miss rate dưới một tỷ lệ.
- Peak memory không vượt giới hạn thiết bị.

Các ngưỡng phải đến từ yêu cầu sản phẩm/hệ thống. Không tự chọn model chỉ vì một metric trung bình đẹp.

### 16.2. Pareto table

| Model/config | WER | First partial p95 | Finalization p95 | RTF | Memory |
|---|---:|---:|---:|---:|---:|
| Streaming baseline | Đo | Đo | Đo | Đo | Đo |
| Short lookahead | Đo | Đo | Đo | Đo | Đo |
| Long lookahead | Đo | Đo | Đo | Đo | Đo |
| Quantized model | Đo | Đo | Đo | Đo | Đo |

Không điền số giả định vào benchmark thật. Chỉ chọn điểm nằm trên Pareto frontier và thỏa SLO; nếu nhiều điểm thỏa, quyết định dựa trên chi phí, năng lượng, memory hoặc robustness.

## 17. Tối ưu latency mà vẫn giữ chất lượng

Các hướng tối ưu cần đo riêng:
- Giảm chunk duration hoặc điều chỉnh frame scheduling.
- Giảm lookahead trong giới hạn chất lượng cho phép.
- Dùng cache để tránh tính lại quá khứ.
- Tối ưu feature extraction và resampling.
- Dùng mixed precision hoặc quantization.
- Fusing kernels và giảm host-device transfers.
- Dynamic batching với giới hạn maximum wait.
- Giảm beam size hoặc dùng decoder nhanh hơn.
- Dùng VAD/endpointing phù hợp để tránh chờ quá lâu.
- Dùng model nhỏ hơn hoặc distillation cho thiết bị đích.

### 17.1. Quantization

INT8 hoặc các định dạng thấp hơn có thể giảm memory và tăng tốc trên phần cứng hỗ trợ. Nhưng quantization có thể làm thay đổi logits, blank/token confidence và WER. Cần calibrate trên dữ liệu đại diện và đo trên thiết bị đích.

### 17.2. Dynamic batching

Gom chunk từ nhiều stream có thể tăng GPU utilization. Nhưng chờ đủ batch sẽ tăng queueing delay. Cần đặt maximum batch wait và báo latency per stream dưới concurrency thực.

### 17.3. Beam search và decoding

Beam lớn có thể tăng chi phí decoding và không luôn cải thiện WER. Có thể thử greedy, beam nhỏ, pruning hoặc language model fusion tùy kiến trúc. So sánh cùng dữ liệu và ghi đầy đủ decoder settings.

### 17.4. Cache reuse

Cache giúp tránh tính lại hidden states của quá khứ. Nhưng cache management cần đúng thứ tự chunk, stream ID, position offset và reset boundary. Cache stale hoặc gán nhầm stream có thể tạo lỗi chất lượng khó phát hiện.

## 18. Thiết kế dataset và split cho streaming benchmark

Một benchmark tốt cần dữ liệu đại diện cho môi trường triển khai:
- Nhiều speaker, accent, speaking rates.
- Nhiều noise conditions và microphone types.
- Câu ngắn, dài, có pause và code-switching.
- Tên riêng, con số, thuật ngữ và từ hiếm.
- Các trường hợp người nói tự sửa câu hoặc lặp từ.
- Các utterances có silence nội bộ và silence cuối.

### 18.1. Split theo speaker/session/source

Không chia ngẫu nhiên các chunk của cùng một recording sang train và test. Nên split theo speaker, session, recording hoặc nguồn dữ liệu phù hợp để tránh leakage.

### 18.2. Transcript normalization

WER/CER nhạy với normalization. Cần xác định:
- Có bỏ punctuation không?
- Có lowercase không?
- Số viết bằng chữ hay chữ số?
- Cách xử lý filler words và disfluencies.
- Quy tắc word segmentation tiếng Việt.
- Cách chuẩn hóa tên riêng, viết tắt và code-switching.

Giữ raw transcript và normalized transcript riêng để có thể audit.

### 18.3. Streaming replay protocol

Khi replay:
1. Phát chunk theo timestamp audio thực.
2. Giữ tốc độ phát 1× hoặc một tốc độ stress-test đã công bố.
3. Ghi thời điểm chunk đến và model nhận chunk.
4. Ghi mọi partial revision và final output.
5. Tính latency so với mốc audio tương ứng.
6. Chạy ở concurrency mục tiêu và tải cao hơn mục tiêu.
7. Giữ cùng seed/config/model version cho so sánh.

Nếu tăng tốc phát để benchmark throughput, phải báo riêng vì nó không tương đương trải nghiệm real-time 1×.

## 19. Phân tích lỗi theo context và latency

Một bảng tổng hợp WER duy nhất không giải thích vì sao model chậm hoặc sai. Nên gắn mỗi lỗi với context và thời gian.

Ví dụ phân tích:
- Từ ở đầu utterance sai do thiếu left context từ chunk trước.
- Từ ở cuối chunk sai do thiếu right lookahead.
- Tên riêng chỉ đúng sau khi nhận thêm âm tiết.
- Câu có pause bị endpointing cắt sớm.
- Model sửa partial quá nhiều khiến token stability thấp.
- Chunk dài làm queue wait tăng dưới concurrency.
- Audio noisy làm VAD phát hiện speech muộn.

### 19.1. Error slices

Phân nhóm theo:
- Khoảng cách từ token đến biên chunk.
- Số frame left context.
- Lookahead available.
- Utterance duration.
- Speaking rate.
- SNR/noise type.
- Speaker/domain.
- Partial revision count.
- Queue wait và model service time.

Phân tích này giúp phân biệt lỗi do model, context policy, frontend hoặc hệ thống scheduling.

## 20. Thực hành: đo RTF và latency percentiles

```python
import numpy as np

def summarize_latency_ms(values):
    values = np.asarray(values, dtype=np.float64)
    if values.size == 0:
        raise ValueError("Không có mẫu latency")

    return {
        "mean": float(values.mean()),
        "p50": float(np.percentile(values, 50)),
        "p95": float(np.percentile(values, 95)),
        "p99": float(np.percentile(values, 99)),
        "max": float(values.max()),
    }


def calculate_rtf(processing_seconds, audio_seconds):
    if audio_seconds <= 0:
        raise ValueError("audio_seconds phải dương")
    return processing_seconds / audio_seconds


latencies = [42.0, 45.0, 51.0, 58.0, 110.0, 47.0]
report = summarize_latency_ms(latencies)
rtf = calculate_rtf(3.2, 10.0)

print(report)
print("RTF:", rtf)
```

Percentiles ở ví dụ chỉ minh họa cách tính. Benchmark thật cần đủ số lượng stream/chunk để p95/p99 có ý nghĩa; ghi số mẫu và phương pháp lấy mẫu cùng kết quả.

## 21. Thực hành: instrument từng stage

Đo từng stage giúp xác định phần nào tạo latency. Ví dụ dưới đây dùng wall clock cho một pipeline đồng bộ:

```python
import time

def run_with_timing(audio_chunk, preprocess, infer, decode):
    timings = {}

    t0 = time.perf_counter()
    features = preprocess(audio_chunk)
    t1 = time.perf_counter()

    model_output = infer(features)
    t2 = time.perf_counter()

    text = decode(model_output)
    t3 = time.perf_counter()

    timings["preprocess_ms"] = (t1 - t0) * 1000
    timings["infer_ms"] = (t2 - t1) * 1000
    timings["decode_ms"] = (t3 - t2) * 1000
    timings["pipeline_ms"] = (t3 - t0) * 1000

    return text, timings
```

Nếu infer chạy CUDA bất đồng bộ, wall-clock quanh infer có thể thấp giả tạo. Hãy synchronize hoặc dùng CUDA events trong vùng đo phù hợp. Nếu preprocessing và inference chạy song song, timestamp stage phải được ghi ở từng worker thay vì cộng durations một cách máy móc.

## 22. Thực hành: kiểm tra deadline misses

```python
def deadline_report(latencies_ms, deadline_ms):
    values = np.asarray(latencies_ms, dtype=np.float64)
    misses = values > deadline_ms

    return {
        "deadline_ms": float(deadline_ms),
        "events": int(values.size),
        "misses": int(misses.sum()),
        "miss_rate": float(misses.mean()) if values.size else 0.0,
    }


partial_latencies = [80, 95, 120, 105, 210, 90, 100]
print(deadline_report(partial_latencies, deadline_ms=150))
```

Chỉ số này cần được tính trên cùng loại event. Không trộn chunk latency với utterance final latency trong cùng một mẫu. Với deadline theo stream, cũng cần báo tỷ lệ stream có ít nhất một lần miss.

## 23. Thực hành: thiết kế chunk/context configuration

Ví dụ cấu hình có thể lưu trong experiment config:

```python
stream_config = {
    "sample_rate": 16000,
    "chunk_ms": 100,
    "left_context_ms": 2000,
    "right_lookahead_ms": 100,
    "feature_window_ms": 25,
    "feature_hop_ms": 10,
    "endpoint_silence_ms": 500,
    "max_batch_wait_ms": 20,
    "decoder": {
        "type": "greedy",
        "beam_size": 1,
    },
}

chunk_samples = (
    stream_config["sample_rate"]
    * stream_config["chunk_ms"]
    // 1000
)
print(chunk_samples)  # 1600
```

Các giá trị chỉ là ví dụ để minh họa metadata. Cần kiểm tra model có hỗ trợ context/chunk policy này hay không. Không phải mọi checkpoint đều cho phép thay đổi lookahead hoặc chunk size tùy ý mà vẫn giữ đúng hành vi đã huấn luyện.

## 24. Thiết kế benchmark latency–quality

Một benchmark có thể trả lời: cấu hình nào đạt chất lượng chấp nhận được trong giới hạn latency của ứng dụng?

### 24.1. Biến độc lập

- Chunk duration.
- Left context length.
- Right lookahead.
- Feature window/hop.
- Endpointing silence threshold.
- Decoder type/beam size.
- Batch size và maximum batch wait.
- Precision/quantization.
- Cache length và state policy.

Thay đổi từng yếu tố hoặc dùng factorial design có kế hoạch. Ghi rõ cấu hình không hỗ trợ streaming thật để tránh so sánh sai.

### 24.2. Metric

| Nhóm | Metric | Cách diễn giải |
|---|---|---|
| Recognition quality | WER, CER | Lỗi transcript cuối |
| Partial quality | Partial WER, committed-token accuracy | Chất lượng kết quả trước khi utterance kết thúc |
| Responsiveness | First partial latency, partial lag | Phản hồi sớm |
| Finalization | Finalization latency | Thời gian chốt sau audio cuối |
| Runtime | Model latency, RTF, throughput | Khả năng xử lý |
| Tail behavior | p95/p99, jitter, deadline miss | Độ ổn định |
| Resource | GPU/CPU memory, utilization, power nếu có | Chi phí vận hành |
| UX stability | Revision rate, token stability | Mức độ sửa partial |

### 24.3. Protocol công bằng

- Cùng recording-level/speaker-level split.
- Cùng audio sample rate, channel policy và transcript normalization.
- Cùng hardware, driver, precision và concurrency.
- Cùng model checkpoint nếu chỉ so context/chunk policy.
- Warmup và số lượt đo được công bố.
- Không dùng future audio vượt lookahead cho phép.
- Chốt decoder/endpointing trên validation.
- Chạy test sau khi cố định cấu hình.
- Báo cả mean, p50, p95, p99 và số lượng mẫu.
- Lưu raw timestamps để có thể tính lại latency.

## 25. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| RTF tốt nhưng phản hồi chậm | Chunk accumulation hoặc endpointing lớn | Đo first partial và finalization riêng |
| Model latency thấp bất thường | CUDA chưa synchronize | Dùng CUDA events hoặc synchronize |
| Streaming WER kém xa offline | Lookahead/context bị giới hạn | Sweep context và kiểm tra causal path |
| Partial transcript sửa liên tục | Commit policy quá sớm hoặc decoder không ổn định | Đo revision rate và committed-token accuracy |
| Final output chậm | VAD hangover hoặc silence threshold lớn | Đo endpointing delay riêng |
| Latency tăng theo thời gian | Queue tích lũy do service rate thấp hơn arrival rate | Đo queue wait và backlog theo stream |
| Chỉ một stream nhanh | Batching/concurrency làm tăng queueing | Test nhiều concurrency và batch wait |
| Chunk boundary tạo lỗi từ | Context không đủ hoặc overlap/stitching sai | Phân tích lỗi theo vị trí biên |
| Transcript lẫn giữa session | Cache/state không reset hoặc gán sai stream | Test nhiều stream xen kẽ và reset boundary |
| Benchmark tốt bất thường | Replay toàn file hoặc dùng future context | Audit timestamp của input và feature extraction |
| RTF khác giữa lần chạy | Warmup, clock, thermal hoặc tải nền | Cố định môi trường, warmup và lặp đo |
| WER khác giữa hệ thống | Normalization/tokenization khác nhau | Dùng cùng scorer và transcript normalization |
| p99 rất cao | GPU contention, I/O hoặc batch wait | Profile tail samples và stage timestamps |

## 26. Bài tập tự luyện và đáp án đối chiếu

### Bài 1 — Tính RTF

Một model xử lý 20 giây audio trong 5 giây. Tính RTF và diễn giải.

<details>
<summary>Đáp án bài 1</summary>

RTF = 5/20 = 0,25. Trong phép đo đó, model xử lý audio nhanh gấp bốn lần tốc độ thời lượng. Điều này chưa chứng minh end-to-end latency thấp vì có thể còn buffering, queueing và endpointing.

</details>

### Bài 2 — Chunk samples

Audio sample rate 16 kHz, chunk duration 80 ms. Mỗi chunk có bao nhiêu mẫu?

<details>
<summary>Đáp án bài 2</summary>

16.000 × 0,08 = 1.280 mẫu. Cần kiểm tra frame boundaries nếu frontend cần cửa sổ dài hơn chunk.

</details>

### Bài 3 — Finalization latency

Mẫu audio cuối đến lúc 10,0 giây, endpointing xác nhận lúc 10,45 giây và final transcript phát lúc 10,52 giây. Tính finalization latency và phân biệt endpointing delay với post-endpoint processing.

<details>
<summary>Đáp án bài 3</summary>

Finalization latency = 10,52 − 10,0 = 0,52 giây. Endpointing delay = 10,45 − 10,0 = 0,45 giây. Phần từ endpoint đến output = 10,52 − 10,45 = 0,07 giây.

</details>

### Bài 4 — Lookahead

Một streaming encoder dùng right lookahead 150 ms. Khi nào một dự đoán tại thời điểm audio t có thể được chốt sớm nhất theo giới hạn lookahead này?

<details>
<summary>Đáp án bài 4</summary>

Nó cần đợi audio đến ít nhất t + 150 ms, sau đó còn thời gian preprocessing, inference, decoding và scheduling. Vì vậy lookahead là một phần của algorithmic latency, không phải toàn bộ end-to-end latency.

</details>

### Bài 5 — Chunk size trade-off

Vì sao giảm chunk duration từ 500 ms xuống 50 ms không chắc làm throughput tăng?

<details>
<summary>Đáp án bài 5</summary>

Chunk nhỏ làm tăng số lần gọi model, kernel launch, scheduling và decoding overhead; mỗi chunk cũng có ít context hơn. Buffering giảm nhưng throughput có thể giảm nếu overhead chiếm tỷ lệ lớn.

</details>

### Bài 6 — Percentiles

Latencies là [40, 42, 45, 48, 150] ms. Vì sao chỉ báo mean có thể gây hiểu nhầm? Nên báo thêm gì?

<details>
<summary>Đáp án bài 6</summary>

Một mẫu 150 ms tạo tail latency lớn dù phần lớn mẫu nhanh. Nên báo p50, p95/p99, max, số lượng mẫu và deadline miss rate. Với mẫu nhỏ, percentile cao cần được diễn giải thận trọng.

</details>

### Bài 7 — CTC streaming

Một CTC encoder dùng bidirectional self-attention trên toàn utterance. Có thể gọi nó là streaming chỉ bằng cách chia waveform thành các chunk rồi nối logits không?

<details>
<summary>Đáp án bài 7</summary>

Không. Bidirectional encoder có thể dùng frame tương lai trong chunk/utterance và việc chia sau đó không đảm bảo causal behavior. Cần streaming/chunked architecture có context và lookahead được định nghĩa, cùng quy tắc cache/stitching được kiểm thử.

</details>

### Bài 8 — Queueing

Chunk đến mỗi 100 ms nhưng mỗi chunk cần 130 ms service time trên một worker tuần tự. Điều gì xảy ra với queue nếu tình trạng kéo dài?

<details>
<summary>Đáp án bài 8</summary>

Service rate chậm hơn arrival rate, nên backlog và queueing delay tăng dần. Cần tăng capacity, tối ưu model, giảm workload, dùng nhiều worker hoặc điều chỉnh batching mà vẫn thỏa latency SLO.

</details>

### Bài 9 — Partial stability

Một hệ thống phát partial sớm nhưng sửa lại nhiều từ trước khi final. Nêu hai metric có thể dùng để đánh giá hiện tượng này.

<details>
<summary>Đáp án bài 9</summary>

Có thể đo revision rate (số lần token đã phát bị sửa/xóa), committed-token accuracy và thời gian từ lần đầu token xuất hiện đến khi ổn định. Partial WER theo mốc audio progress cũng hữu ích.

</details>

### Bài 10 — Thiết kế benchmark

Đề xuất protocol so sánh hai cấu hình streaming có lookahead 0 ms và 200 ms. Nêu các yếu tố cần giữ cố định và ít nhất năm metric cần báo.

<details>
<summary>Gợi ý đáp án bài 10</summary>

Dùng cùng checkpoint/weights, recording-level test split, sample rate, feature extractor, chunk duration, decoder, endpointing, hardware, precision và concurrency. Chỉ thay lookahead. Replay audio theo thời gian, bảo đảm không đưa future audio ngoài giới hạn vào model. Báo WER/CER, first-partial latency, partial lag, finalization latency, RTF, p95/p99, deadline miss rate, peak memory và revision rate. Chọn cấu hình bằng validation rồi đánh giá test độc lập.

</details>

## 27. Checklist trước khi công bố kết quả

- [ ] Đã định nghĩa offline, streaming hay chunked inference.
- [ ] Đã ghi mốc timestamp đầu/cuối của từng loại latency.
- [ ] Đã tách capture, buffering, preprocessing, queue, model, decoding và endpointing.
- [ ] Đã ghi sample rate, frame window/hop và chunk duration.
- [ ] Đã ghi left context, right lookahead, cache length và reset policy.
- [ ] Đã xác nhận model không dùng future audio ngoài lookahead được phép.
- [ ] Đã kiểm tra state isolation giữa các stream/session.
- [ ] Đã mô phỏng audio arrival theo thời gian thực.
- [ ] Đã warmup và synchronize CUDA khi đo device execution.
- [ ] Đã đo p50/p95/p99, jitter và deadline miss rate.
- [ ] Đã báo RTF, throughput và concurrency.
- [ ] Đã đánh giá WER/CER với normalization cố định.
- [ ] Đã phân tích partial revisions và token stability.
- [ ] Đã phân tích lỗi theo chunk boundary, noise, speaker và utterance length.
- [ ] Đã lưu model, tokenizer, decoder, endpointing và benchmark configs.
- [ ] Đã chọn cấu hình theo quality–latency SLO trên validation, rồi mới test.

## 28. Ghi nhớ cốt lõi

Độ trễ của speech inference là thuộc tính của toàn pipeline, không chỉ của forward pass. Cần tách capture, buffering, preprocessing, queueing, model compute, decoding, endpointing và transport. RTF cho biết tốc độ xử lý tương đối với thời lượng audio, nhưng không thay thế first-partial latency, finalization latency hoặc p95/p99.

Cửa sổ ngữ cảnh gồm left context, current chunk và right lookahead. Left context giúp giữ thông tin quá khứ; right lookahead có thể cải thiện quyết định nhưng phải chờ audio tương lai. Chunk nhỏ giảm thời gian tích lũy nhưng tăng overhead; cache giúp tái sử dụng quá khứ nhưng cần quản lý state riêng cho từng stream và reset đúng ranh giới.

Với **AI_DEEP_LEARNING**, hãy đánh giá speech model theo chất lượng transcript và thời điểm kết quả sẵn sàng. Benchmark phải replay audio theo thời gian, không dùng dữ liệu tương lai vượt giới hạn, đo tail latency dưới concurrency và báo WER/CER cùng RTF, partial/final latency, deadline misses, memory và revision rate. Chọn cấu hình trên Pareto frontier thỏa SLO của ứng dụng thay vì tối ưu một metric riêng lẻ.
