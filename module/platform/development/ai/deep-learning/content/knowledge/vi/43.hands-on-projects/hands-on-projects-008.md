# Fine-tuning nhận dạng giọng nói và phân tích lỗi phiên âm

Dự án này xây dựng một hệ thống nhận dạng tiếng nói (automatic speech recognition — ASR) bằng cách fine-tune một mô hình pretrained trên tập audio/transcript thuộc miền mục tiêu, sau đó phân tích có hệ thống những lỗi phiên âm còn lại. Người học sẽ tạo baseline, chuẩn hóa dữ liệu âm thanh và văn bản, chia tập theo người nói/phiên thu, fine-tune mô hình, đánh giá trên test set độc lập và phân loại lỗi thành substitution, deletion, insertion cùng các nhóm lỗi ngôn ngữ/âm học cụ thể.

Mục tiêu không chỉ là giảm một con số Word Error Rate (WER). Một hệ thống ASR có thể có WER trung bình tốt nhưng vẫn thường xuyên bỏ tên riêng, nhầm số liệu, mất dấu tiếng Việt, thất bại với giọng vùng miền hoặc âm thanh nhiễu. Phân tích lỗi giúp xác định mô hình cải thiện ở đâu, còn yếu ở đâu và có đủ tin cậy cho workflow dự kiến hay không.

Bài học thuộc chương **Dự án thực hành** của mô-đun **AI_DEEP_LEARNING**. Mô-đun tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Dự án sử dụng ASR làm bài tập tích hợp về transfer learning, sequence modeling, data pipelines, fine-tuning và experimental evaluation.

## 1. Mục tiêu và sản phẩm bàn giao

Sau khi hoàn thành, người học có thể:

1. Xây dựng corpus audio/transcript có metadata, license và split chống leakage.
2. Kiểm tra sample rate, channels, duration, clipping, silence và transcript quality.
3. Tạo baseline bằng pretrained ASR trước fine-tuning.
4. Fine-tune mô hình encoder-decoder như Whisper trên dữ liệu miền mục tiêu.
5. Tính WER, CER và các metrics theo subgroup.
6. Đọc alignment để phân biệt substitution, deletion và insertion.
7. Phân tích lỗi tiếng Việt như dấu thanh, dấu phụ, tách từ, tên riêng và số.
8. So sánh baseline với fine-tuned model theo cùng evaluation protocol.
9. Lưu model, config, predictions, error reports và model limitations.

**Sản phẩm cần có:**

- Dataset manifest và tài liệu mô tả corpus.
- Quy tắc transcript normalization có version.
- Baseline predictions và metrics.
- Fine-tuned checkpoint cùng training configuration.
- Test predictions có sample IDs.
- Bảng WER/CER tổng thể và theo subgroup.
- Error analysis gồm alignment, taxonomy và ví dụ đã ẩn danh.
- Báo cáo kết quả, giới hạn và khuyến nghị triển khai.

## 2. Đề bài dự án

Một nhóm cần xây dựng ASR cho các bản ghi tiếng Việt trong một miền cụ thể, ví dụ hội thoại hỗ trợ khách hàng, hướng dẫn kỹ thuật hoặc ghi chú cuộc họp. Nhóm được cung cấp hoặc tự thu thập một corpus có quyền sử dụng phù hợp, gồm audio và transcript đã được kiểm tra.

Hãy thực hiện các nhiệm vụ:

1. Định nghĩa use case và điều kiện audio mà hệ thống phải hỗ trợ.
2. Tạo train, validation và test splits theo speaker/session/source để tránh cùng một người hoặc cùng một phiên thu xuất hiện ở nhiều split.
3. Đánh giá pretrained model trên validation set để tạo baseline phát triển.
4. Fine-tune model trên train split, chọn checkpoint bằng validation.
5. Chỉ dùng test set sau khi đã khóa training/config/selection protocol.
6. Sau khi khóa protocol, so sánh WER, CER, latency và lỗi theo subgroup của baseline và fine-tuned model trên cùng test set.
7. Phân tích ít nhất ba nhóm lỗi chính, đề xuất biện pháp và kiểm tra lại trên evaluation data phù hợp.

### 2.1. Giả định và phạm vi

Để bài tập có thể triển khai trên nhiều môi trường, dự án giả định:

- Ngôn ngữ chính là tiếng Việt; có thể mở rộng sang ngôn ngữ khác nếu thay tokenizer/language configuration phù hợp.
- Audio được cung cấp dưới dạng file có thể giải mã, transcript tham chiếu đã được kiểm duyệt.
- Mô hình pretrained có license và điều khoản sử dụng phù hợp.
- Môi trường có Python, PyTorch, Hugging Face Transformers/Datasets và thư viện đánh giá.
- Có GPU là thuận lợi; nếu không có, dùng model nhỏ hơn, ít mẫu hơn hoặc môi trường compute được cấp.

Các ngưỡng chất lượng phải xuất phát từ use case. Không có WER target chung cho mọi loại hội thoại, thiết bị hoặc hậu quả của lỗi.

### 2.2. Không dùng test set để phát triển

Test split chỉ phục vụ đánh giá cuối. Không dùng test predictions để chọn learning rate, epoch, decoding parameters, normalization rules hoặc checkpoint. Nếu phát hiện bug trong evaluation code sau khi xem test results, sửa bug và ghi nhận lần đánh giá mới; không âm thầm lặp lại đến khi đạt kết quả thuận lợi.

## 3. Thiết kế corpus và quyền sử dụng dữ liệu

### 3.1. Đơn vị dữ liệu

Một record tối thiểu đại diện cho một audio segment và transcript tương ứng:

| Field | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| sample_id | ID ổn định, không chứa thông tin cá nhân | spk014_sess03_0021 |
| audio | Đường dẫn audio | audio/0021.wav |
| transcript | Nội dung được nói | Tôi cần kiểm tra đơn hàng. |
| speaker_id | Mã speaker đã pseudonymize | spk014 |
| session_id | Mã phiên thu | sess03 |
| domain | Nguồn/miền ghi âm | support_call |
| duration_s | Thời lượng segment | 6.8 |
| split | Train/validation/test | train |

Có thể bổ sung device, channel, region/accent label, noise condition, recording date bucket hoặc annotator status nếu có cơ sở và quyền sử dụng.

### 3.2. Kiểm tra quyền sử dụng và privacy

Trước khi xử lý audio:

- Xác nhận quyền thu thập, lưu trữ, huấn luyện và chia sẻ.
- Kiểm tra consent/legal basis theo chính sách áp dụng.
- Pseudonymize speaker IDs; không dùng tên, số điện thoại hoặc account IDs làm sample IDs.
- Xóa hoặc bảo vệ metadata nhạy cảm không cần cho training.
- Hạn chế quyền truy cập raw recordings và logs.
- Không đưa audio/transcript cá nhân vào public examples nếu chưa được phép.

Voice recordings có thể chứa thông tin nhận dạng và dữ liệu nhạy cảm. Chỉ lưu các trường cần thiết; khi công bố failure examples, ưu tiên transcript đã ẩn danh, synthetic snippets hoặc thống kê tổng hợp.

### 3.3. Transcript reference

Transcript là ground truth dùng để đánh giá. Cần quy định:

- Có giữ filler words như “ờ”, “ừ”, “à” không?
- Có giữ repetitions, false starts và disfluencies không?
- Có ghi dấu câu hay chỉ ghi từ?
- Số, ngày tháng, tiền tệ và chữ viết tắt được ghi theo dạng nào?
- Từ ngoại ngữ/tên riêng được giữ nguyên hay phiên âm?
- Khi audio không nghe rõ, dùng nhãn nào và có loại khỏi WER không?

Một policy nhất quán quan trọng hơn việc chọn một convention cụ thể. Nếu nhiều annotators tham gia, cần guideline, double annotation trên một phần dữ liệu và adjudication cho disagreements.

### 3.4. Speaker-disjoint split

Nếu cùng speaker xuất hiện trong cả train và test, model có thể tận dụng đặc trưng giọng nói đã thấy, khiến test score lạc quan so với speaker mới. Ưu tiên chia theo speaker hoặc group phù hợp:

- Train: speakers/sessions dùng để fine-tune.
- Validation: speakers/sessions riêng để tune và chọn checkpoint.
- Test: speakers/sessions chưa xuất hiện trong train/validation.

Nếu deployment là nhận dạng trên các speaker đã biết, có thể bổ sung một test condition khác phản ánh tình huống đó, nhưng phải ghi rõ. Với audio theo thời gian, có thể thêm temporal holdout để kiểm tra drift.

### 3.5. Tránh leakage

Kiểm tra duplicate audio, overlapping segments, near-duplicate recordings, cùng cuộc gọi bị cắt thành nhiều chunks ở các splits khác nhau và transcript được sao chép. Nếu một recording bị chia thành nhiều segments, tất cả segments từ recording đó phải thuộc cùng split.

### 3.6. Ví dụ group split theo speaker

~~~python
import pandas as pd
from sklearn.model_selection import GroupShuffleSplit


manifest = pd.read_csv("data/all_samples.csv")
if manifest["sample_id"].duplicated().any():
    raise ValueError("sample_id must be unique")
if manifest["speaker_id"].isna().any():
    raise ValueError("speaker_id is required for group-disjoint splitting")

outer = GroupShuffleSplit(
    n_splits=1,
    test_size=0.15,
    random_state=42,
)
train_val_idx, test_idx = next(
    outer.split(manifest, groups=manifest["speaker_id"])
)
train_val = manifest.iloc[train_val_idx].reset_index(drop=True)
test = manifest.iloc[test_idx].reset_index(drop=True)

inner = GroupShuffleSplit(
    n_splits=1,
    test_size=0.15 / 0.85,
    random_state=43,
)
train_idx, validation_idx = next(
    inner.split(train_val, groups=train_val["speaker_id"])
)
train = train_val.iloc[train_idx].reset_index(drop=True)
validation = train_val.iloc[validation_idx].reset_index(drop=True)

assert set(train.speaker_id).isdisjoint(validation.speaker_id)
assert set(train.speaker_id).isdisjoint(test.speaker_id)
assert set(validation.speaker_id).isdisjoint(test.speaker_id)
~~~

Ví dụ này chia theo speaker groups với tỷ lệ mục tiêu xấp xỉ 70/15/15 số speakers; số records và tổng thời lượng audio giữa các splits có thể lệch vì group sizes khác nhau. Nếu cần giữ nguyên toàn bộ session hoặc recording, chọn group key phù hợp; nếu speaker/session có quan hệ chồng lấn phức tạp, tạo connected groups trước split. Sau khi split, kiểm tra phân phối domain/duration/noise để bảo đảm các splits đủ đại diện mà không phá group isolation.

## 4. Kiểm tra và tiền xử lý audio

### 4.1. Định dạng và sample rate

Ghi nhận codec/container, sample rate, số channels, bit depth và duration. Nhiều speech models yêu cầu audio mono ở 16 kHz; cần resample bằng audio library đúng cách, không chỉ đổi metadata sample rate. Resampling thay đổi số samples và phải dùng signal processing phù hợp.

### 4.2. Stereo và channel selection

Với stereo recordings, xác định hai channels có chứa cùng nội dung hay mỗi channel có speaker riêng. Có thể downmix khi phù hợp, nhưng nếu một channel sạch hơn hoặc chứa speaker mục tiêu riêng, downmix có thể làm giảm chất lượng. Ghi lại quy tắc chọn/downmix.

### 4.3. Duration và segmentation

Whisper xử lý audio theo chunks với giới hạn cửa sổ đầu vào khoảng 30 giây. Audio dài cần được segment hoặc xử lý bằng long-form decoding phù hợp. Khi cắt:

- Ưu tiên ranh giới silence/utterance.
- Tránh cắt giữa từ hoặc cụm ngữ nghĩa.
- Giữ mapping timestamp từ chunk về recording gốc.
- Đảm bảo transcript chunk khớp chính xác audio chunk.
- Không để chunks từ cùng recording rơi vào nhiều splits.

Chunking sai có thể tạo insertion/deletion giả do transcript bị mất từ ở ranh giới.

### 4.4. Kiểm tra tín hiệu

Tạo thống kê:

- Duration min/median/p95/max.
- Peak amplitude và clipping ratio.
- RMS/loudness và silence ratio.
- Sample rate/channel counts.
- Corrupt/undecodable files.
- SNR hoặc noise labels nếu có cách đo đáng tin.

Không tự động loại mọi sample ngắn, im lặng hoặc âm lượng thấp. Một số từ ngắn như “dạ”, “vâng” có thể là dữ liệu quan trọng. Dùng ngưỡng lọc có lý do và ghi lại số samples bị loại.

### 4.5. Resampling bằng torchaudio

~~~python
import torchaudio


def load_mono_16khz(path):
    waveform, sample_rate = torchaudio.load(path)
    if waveform.ndim != 2:
        raise ValueError("expected [channels, time] waveform")

    # Downmix only after confirming channels represent the same signal.
    if waveform.shape[0] > 1:
        waveform = waveform.mean(dim=0, keepdim=True)

    if sample_rate != 16_000:
        waveform = torchaudio.functional.resample(
            waveform,
            orig_freq=sample_rate,
            new_freq=16_000,
        )

    return waveform.squeeze(0), 16_000
~~~

Downmix trung bình là một lựa chọn đơn giản, không phải mặc định đúng cho mọi stereo corpus. Kiểm tra phase cancellation và channel quality trước khi áp dụng hàng loạt.

### 4.6. VAD và silence trimming

Voice activity detection (VAD) có thể cắt bỏ khoảng im lặng dài hoặc tìm utterance boundaries. Cần giữ một ít context ở ranh giới và đánh giá ảnh hưởng đến phonemes đầu/cuối. Không trim silence quá mạnh nếu âm đầu/cuối nhỏ hoặc có speech chồng lên noise.

### 4.7. Data augmentation

Có thể thử noise addition, room impulse response, speed perturbation hoặc volume variation. Augmentation phải mô phỏng điều kiện deployment và không làm thay đổi nội dung. Tạo validation/test evaluation trên raw distribution và các stress subsets riêng; không augment test rồi trộn vào metric chính.

## 5. Chuẩn hóa transcript và đặc thù tiếng Việt

### 5.1. Hai dạng transcript

Giữ tối thiểu hai phiên bản:

1. **Raw reference:** nội dung gốc từ annotation, không bị ghi đè.
2. **Scoring-normalized reference:** bản được chuẩn hóa theo policy cố định để so sánh với prediction.

Lưu normalization version để có thể tái tính metrics.

### 5.2. Quy tắc normalization

Xác định trước cách xử lý:

- Unicode normalization (NFC/NFKC nếu phù hợp).
- Chữ hoa/chữ thường.
- Dấu câu và ký hiệu.
- Khoảng trắng liên tiếp.
- Chữ số và số viết bằng chữ.
- Abbreviations và acronym.
- Filler words/disfluencies.
- Tên riêng, thương hiệu và từ ngoại ngữ.
- Tokenization/word segmentation.

Không xóa dấu tiếng Việt trong metric chính nếu use case cần phân biệt từ theo dấu. Có thể bổ sung một metric diagnostic không dấu để tách lỗi dấu khỏi lỗi từ, nhưng không thay metric chính bằng metric dễ hơn.

### 5.3. Unicode và dấu tiếng Việt

Các ký tự có thể được biểu diễn dưới dạng composed/decomposed Unicode. Chuẩn hóa NFC trước khi so sánh giúp tránh coi hai chuỗi hiển thị giống nhau là khác nhau ở mức code points. Không tự động loại bỏ dấu thanh/dấu phụ vì chúng mang thông tin lexical.

### 5.4. WER tiếng Việt và word segmentation

Trong tiếng Việt, khoảng trắng thường tách âm tiết; một từ đa âm tiết có thể gồm nhiều đơn vị cách nhau bằng spaces. Vì vậy, WER dựa trên whitespace tokens thường gần với syllable error rate hơn là word error rate theo đơn vị từ vựng.

Có hai lựa chọn báo cáo:

- **Whitespace-token WER:** split theo spaces; dễ tái lập nhưng phải gọi đúng là whitespace-token WER hoặc syllable-level WER.
- **Segmented-word WER:** dùng một word segmenter đã chọn/versioned, áp dụng giống nhau cho reference và hypothesis, rồi tính WER trên segmented tokens.

Nên báo thêm CER để đo lỗi ký tự. Không thay đổi segmenter sau khi xem test results; nếu so nhiều segmenters, coi đó là phân tích bổ sung và công bố rõ.

### 5.5. Chuẩn hóa số và ký hiệu

Ví dụ, “hai mươi lăm” và “25” có thể biểu đạt cùng giá trị nhưng khác chuỗi. Cần chọn một policy:

- Strict transcription: giữ cách nói được phát âm.
- Canonical normalization: chuyển các biến thể về dạng chuẩn theo quy tắc được công bố.

Nếu chuyển số viết bằng chữ thành digits, chỉ dùng parser có kiểm soát và kiểm tra các trường hợp mơ hồ. Tên riêng, mã đơn hàng và số điện thoại có thể cần exact-match metric riêng.

### 5.6. Transcript không nghe rõ

Định nghĩa token đánh dấu unintelligible speech, overlap hoặc non-speech events. Chọn policy rõ ràng về việc giữ hay loại những vùng đó khỏi scoring. Nếu loại vùng khó nghe, báo tỷ lệ excluded duration/samples để không làm WER đẹp giả tạo.

## 6. Tạo baseline trước fine-tuning

Baseline cho biết pretrained model đã làm được gì trên domain mục tiêu và tạo mốc để đánh giá giá trị của fine-tuning.

### 6.1. Chọn model

Whisper là một lựa chọn encoder-decoder pretrained cho speech recognition và multilingual transcription. Chọn model size theo ngôn ngữ/domain coverage, GPU memory và inference latency, license, baseline performance và compute budget.

Không mặc định model lớn hơn luôn phù hợp hơn; hãy đo baseline trên dữ liệu mục tiêu.

### 6.2. Baseline inference

Trong giai đoạn phát triển, chạy baseline trên validation split để kiểm tra preprocessing, decoding và failure patterns. Lưu sample ID, reference transcript, predicted transcript, decoding settings (language, task, beam size, temperature nếu có), runtime/latency nếu đo và model checkpoint/version. Chỉ chạy baseline trên test cùng fine-tuned checkpoint sau khi đã khóa protocol cuối.

### 6.3. Baseline metrics

Tính WER/CER trên validation để tạo mốc phát triển. Lưu aggregate metrics và per-sample errors. Không chỉ lưu con số trung bình vì cần cùng predictions để so sánh paired và phân tích lỗi. Test metrics chỉ được tính trong final evaluation đã định trước.

### 6.4. Baseline sanity checks

Nghe một tập samples được chọn theo quy tắc định trước: random examples, short/long audio, noise conditions và các subgroup quan trọng. Kiểm tra language prompt, sample rate, channel handling và chunking. Nếu baseline sai vì preprocessing bug, cần sửa pipeline trước khi fine-tune.

## 7. Chọn kiến trúc fine-tuning

### 7.1. Track chính: Whisper encoder-decoder

Whisper nhận log-Mel features và sinh token sequence bằng autoregressive decoder. Fine-tuning tối ưu sequence-level token cross-entropy theo teacher forcing:

$$
\mathcal L_{\mathrm{seq}}=
-\sum_{t=1}^{T}
\log p_\theta(y_t\mid y_{<t},x).
$$

Ưu điểm là multilingual pretrained model, pipeline tương đối đơn giản và có thể dùng generation trực tiếp. Chi phí là decoder autoregressive, generation latency và memory.

### 7.2. Track mở rộng: wav2vec 2.0/CTC

CTC-based ASR dự đoán phân phối trên frame-level labels rồi marginalize các alignment có thể:

$$
\mathcal L_{\mathrm{CTC}}=
-\log\sum_{\pi\in\mathcal B^{-1}(y)}
p(\pi\mid x),
$$

trong đó $\mathcal B$ collapse repeats và blank tokens. Track này phù hợp để so sánh encoder-based recognition, nhưng cần tokenizer/vocabulary, CTC blank handling và decoding setup riêng.

### 7.3. Không trộn hai tracks trong baseline

Dự án chính dùng Whisper để có một pipeline hoàn chỉnh. Nếu triển khai thêm CTC model, coi đó là một experiment riêng với cùng data splits, normalization policy và evaluation set. Không so raw training loss giữa seq2seq và CTC như thể cùng thang đo.

## 8. Chuẩn bị môi trường và manifest

### 8.1. Cấu trúc thư mục

Một layout gợi ý:

~~~text
asr-project/
  data/
    train.csv
    validation.csv
    test.csv
    audio/
      ...
  configs/
    whisper_finetune.yaml
  outputs/
    baseline/
    whisper_domain/
  reports/
    metrics.json
    predictions.csv
    error_analysis.csv
  src/
    prepare_data.py
    train.py
    evaluate.py
~~~

Không commit raw audio hoặc credentials vào Git. Nếu dữ liệu bị hạn chế, lưu manifest/path trong môi trường được cấp quyền và dùng access-controlled storage.

### 8.2. CSV manifest

Ví dụ các cột tối thiểu:

~~~csv
audio,text,sample_id,speaker_id,session_id,domain
data/audio/a001.wav,"Tôi cần kiểm tra đơn hàng.",spk001_sess01_0001,spk001,sess01,support
data/audio/a002.wav,"Vâng, tôi sẽ hỗ trợ anh.",spk002_sess02_0001,spk002,sess02,support
~~~

Mỗi split có manifest riêng. Speaker/session IDs phải được pseudonymize. Đảm bảo đường dẫn tương đối được resolve từ một root rõ ràng.

### 8.3. Kiểm tra manifest

Trước training, kiểm tra mọi audio path tồn tại và giải mã được, transcript không rỗng, sample IDs duy nhất, không có speaker/session leakage, duration/text length hợp lý, không duplicates hoặc overlapping segments và thống kê số samples bị loại.

### 8.4. Cài đặt thư viện

~~~bash
pip install torch torchaudio transformers datasets accelerate evaluate jiwer soundfile scikit-learn
~~~

Ghi lại versions chính xác trong environment file. Transformers/Datasets thay đổi API theo version; các ví dụ dưới đây dùng API hiện đại và cần được chạy smoke test trong môi trường đã pin trước khi dùng toàn corpus.

## 9. Nạp audio và tạo Whisper features

### 9.1. Load dataset từ CSV

~~~python
from datasets import Audio, load_dataset

data_files = {
    "train": "data/train.csv",
    "validation": "data/validation.csv",
    "test": "data/test.csv",
}

dataset = load_dataset("csv", data_files=data_files)
dataset = dataset.cast_column(
    "audio",
    Audio(sampling_rate=16_000),
)
~~~

Khi cast Audio, Datasets giải mã/resample khi truy cập sample theo feature configuration. Kiểm tra sampling_rate của audio trước khi extract features; không giả định mọi file nguồn ban đầu đã là 16 kHz.

### 9.2. Khởi tạo processor và model

~~~python
from transformers import (
    WhisperForConditionalGeneration,
    WhisperProcessor,
)

model_id = "openai/whisper-small"

processor = WhisperProcessor.from_pretrained(
    model_id,
    language="Vietnamese",
    task="transcribe",
)
processor.tokenizer.set_prefix_tokens(
    language="vietnamese",
    task="transcribe",
)

model = WhisperForConditionalGeneration.from_pretrained(model_id)
model.generation_config.language = "vietnamese"
model.generation_config.task = "transcribe"
model.generation_config.forced_decoder_ids = None
model.config.use_cache = False
~~~

Model ID chỉ là ví dụ. Xác minh language token được hỗ trợ bởi checkpoint/tokenizer đang dùng và giữ cùng language/task settings cho baseline, training validation và final inference. Khi dùng gradient checkpointing, tắt cache trong training; có thể bật lại cho generation nếu model/runtime hỗ trợ.

### 9.3. Tạo features và labels

~~~python
def prepare_example(example):
    audio = example["audio"]
    if audio["sampling_rate"] != 16_000:
        raise ValueError("audio must be resampled to 16 kHz")

    features = processor.feature_extractor(
        audio["array"],
        sampling_rate=audio["sampling_rate"],
    )
    example["input_features"] = features.input_features[0]
    example["labels"] = processor.tokenizer(
        example["text"]
    ).input_ids
    return example


columns_to_remove = dataset["train"].column_names
processed = dataset.map(
    prepare_example,
    remove_columns=columns_to_remove,
)
~~~

Ví dụ giả định mọi segments đã nằm trong giới hạn độ dài input của Whisper. Với audio dài, segment trước khi map và giữ mapping đến recording/timestamps gốc. Transcript phải tương ứng đúng chunk.

### 9.4. Giới hạn độ dài

Whisper feature extractor thường tạo log-Mel input cho cửa sổ tối đa khoảng 30 giây. Không cắt transcript bằng cách chia chuỗi ký tự tùy ý. Hãy segment audio theo utterance/silence hoặc alignment timestamps, sau đó gắn transcript từng chunk.

### 9.5. Kiểm tra một sample

~~~python
sample = processed["train"][0]
print(sample["input_features"].shape)
print(len(sample["labels"]))
print(processor.tokenizer.decode(sample["labels"]))
~~~

Kiểm tra feature shape, labels decode và audio nghe được. Nếu label có language/task prefix, xác nhận chúng đúng và thống nhất giữa samples.

## 10. Data collator và fine-tuning

### 10.1. Padding input features và labels

~~~python
from dataclasses import dataclass
from typing import Any, Dict, List
import torch


@dataclass
class DataCollatorSpeechSeq2SeqWithPadding:
    processor: Any
    decoder_start_token_id: int

    def __call__(
        self,
        features: List[Dict[str, Any]],
    ) -> Dict[str, torch.Tensor]:
        input_features = [
            {"input_features": item["input_features"]}
            for item in features
        ]
        batch = self.processor.feature_extractor.pad(
            input_features,
            return_tensors="pt",
        )

        label_features = [
            {"input_ids": item["labels"]}
            for item in features
        ]
        labels_batch = self.processor.tokenizer.pad(
            label_features,
            return_tensors="pt",
        )
        labels = labels_batch["input_ids"].masked_fill(
            labels_batch["attention_mask"].ne(1),
            -100,
        )

        if (labels[:, 0] == self.decoder_start_token_id).all():
            labels = labels[:, 1:]

        batch["labels"] = labels
        return batch


data_collator = DataCollatorSpeechSeq2SeqWithPadding(
    processor=processor,
    decoder_start_token_id=model.config.decoder_start_token_id,
)
~~~

Padding positions của labels được thay bằng -100 để loss function bỏ qua. Nếu tokenizer/model version có convention prefix khác, kiểm tra decoder start token và labels sau collate bằng một batch nhỏ trước khi train.

### 10.2. Metric WER trong validation

~~~python
import numpy as np
import jiwer


def normalize_for_scoring(text):
    text = text.lower().strip()
    return " ".join(text.split())


def compute_metrics(prediction):
    pred_ids = prediction.predictions
    if isinstance(pred_ids, tuple):
        pred_ids = pred_ids[0]

    label_ids = prediction.label_ids
    label_ids = np.where(
        label_ids == -100,
        processor.tokenizer.pad_token_id,
        label_ids,
    )

    hypotheses = processor.tokenizer.batch_decode(
        pred_ids,
        skip_special_tokens=True,
    )
    references = processor.tokenizer.batch_decode(
        label_ids,
        skip_special_tokens=True,
    )

    references = [normalize_for_scoring(x) for x in references]
    hypotheses = [normalize_for_scoring(x) for x in hypotheses]
    return {
        "wer": jiwer.wer(references, hypotheses),
    }
~~~

Hàm trên tạo whitespace-token WER, không phải linguistic word-segmented WER tiếng Việt. Khi dùng validation metric để chọn checkpoint, giữ nguyên normalization và tokenization qua mọi runs. CER và segmented-word WER sẽ được tính trong evaluation report đầy đủ.

### 10.3. Training arguments

~~~python
import torch
from transformers import Seq2SeqTrainingArguments

training_args = Seq2SeqTrainingArguments(
    output_dir="outputs/whisper_domain",
    per_device_train_batch_size=8,
    per_device_eval_batch_size=8,
    gradient_accumulation_steps=2,
    learning_rate=1e-5,
    warmup_steps=200,
    max_steps=3000,
    gradient_checkpointing=True,
    fp16=torch.cuda.is_available(),
    eval_strategy="steps",
    eval_steps=250,
    save_steps=250,
    logging_steps=25,
    predict_with_generate=True,
    generation_max_length=225,
    generation_num_beams=1,
    load_best_model_at_end=True,
    metric_for_best_model="wer",
    greater_is_better=False,
    save_total_limit=2,
    remove_unused_columns=False,
    report_to="none",
)
~~~

Các giá trị batch/LR/steps chỉ là starting point, phải điều chỉnh theo GPU memory, corpus size và validation behavior. Nếu dùng BF16, kiểm tra hardware support và chọn precision policy rõ ràng. Một số Transformers versions dùng tên tham số evaluation strategy khác; pin version và kiểm tra constructor trước khi chạy.

Chạy nhiều random seeds khi compute budget cho phép, ví dụ 3 seeds cho một initial comparison; báo từng run và mean/std thay vì chỉ giữ checkpoint tốt nhất. Nếu chỉ đủ một run, ghi rõ kết quả mang tính exploratory và chưa ước lượng được training variability.

### 10.4. Trainer

~~~python
from transformers import Seq2SeqTrainer

trainer = Seq2SeqTrainer(
    model=model,
    args=training_args,
    train_dataset=processed["train"],
    eval_dataset=processed["validation"],
    data_collator=data_collator,
    compute_metrics=compute_metrics,
    processing_class=processor,
)

trainer.train()
trainer.save_model("outputs/whisper_domain/final")
processor.save_pretrained("outputs/whisper_domain/final")
~~~

API processing_class phụ thuộc Transformers version. Nếu version đang pin dùng tham số tokenizer/processing khác, thay theo API của version đó và ghi lại. Đảm bảo model best checkpoint được load theo validation WER, sau đó lưu đúng model và processor tương ứng.

## 11. Chạy baseline và inference

### 11.1. Inference một sample

~~~python
import torch


def transcribe_whisper(
    model,
    processor,
    waveform,
    sample_rate=16_000,
    device="cuda",
):
    if sample_rate != 16_000:
        raise ValueError("resample audio to 16 kHz first")

    model.eval()
    model.to(device)
    model.config.use_cache = True
    inputs = processor(
        waveform,
        sampling_rate=sample_rate,
        return_tensors="pt",
    )
    input_features = inputs.input_features.to(device)

    with torch.inference_mode():
        predicted_ids = model.generate(
            input_features,
            language="vietnamese",
            task="transcribe",
            num_beams=1,
            max_new_tokens=225,
        )

    return processor.batch_decode(
        predicted_ids,
        skip_special_tokens=True,
    )[0]
~~~

Code giả định waveform là mono float array/tensor ở 16 kHz và audio nằm trong giới hạn input window. Với model/version không nhận language/task trực tiếp qua generate, cấu hình generation_config hoặc forced decoder prompt theo API tương ứng; ghi rõ decoding configuration.

### 11.2. Baseline trên một split

~~~python
import pandas as pd
import torchaudio


def run_inference_manifest(
    manifest_path,
    model,
    processor,
    output_path,
    device="cuda",
):
    manifest = pd.read_csv(manifest_path)
    records = []

    for row in manifest.itertuples(index=False):
        waveform, sample_rate = torchaudio.load(row.audio)
        if waveform.shape[0] > 1:
            waveform = waveform.mean(dim=0, keepdim=True)
        if sample_rate != 16_000:
            waveform = torchaudio.functional.resample(
                waveform, sample_rate, 16_000
            )

        hypothesis = transcribe_whisper(
            model,
            processor,
            waveform.squeeze(0).numpy(),
            sample_rate=16_000,
            device=device,
        )
        records.append({
            "sample_id": row.sample_id,
            "reference": row.text,
            "hypothesis": hypothesis,
        })

    predictions = pd.DataFrame(records)
    predictions.to_csv(output_path, index=False)
    return predictions
~~~

Trong manifest cần bảo đảm tên cột khớp với code. Downmix trung bình chỉ phù hợp khi hai channels có cùng speaker/content; nếu không, thay bằng channel-selection policy đã được xác minh. Thực hiện inference riêng trên validation và test; không dùng test predictions để điều chỉnh model.

### 11.3. Baseline và fine-tuned comparison

Chạy cùng test samples, cùng preprocessing, cùng transcript normalization và cùng decoding settings cho cả hai checkpoints. Nếu fine-tuned model cần decoding parameters khác để đạt chất lượng tốt nhất, tune chúng trên validation rồi khóa trước test.

## 12. WER, CER và alignment

### 12.1. Word Error Rate

WER dựa trên edit distance ở đơn vị token:

$$
\operatorname{WER}=
\frac{S+D+I}{N},
$$

trong đó:

- $S$: số substitutions — token tham chiếu bị thay bằng token khác.
- $D$: số deletions — token trong reference bị bỏ sót.
- $I$: số insertions — token được thêm vào nhưng không có trong reference.
- $N$: số tokens trong reference.

WER corpus có thể lớn hơn 1 (100%) nếu số insertions lớn. Cần ghi rõ tokenization và normalization trước khi so sánh.

### 12.2. Character Error Rate

CER dùng cùng ý tưởng edit distance ở mức ký tự:

$$
\operatorname{CER}=
\frac{S_c+D_c+I_c}{N_c},
$$

với $N_c$ là số ký tự reference theo convention đã chọn. CER nhạy với dấu tiếng Việt, spacing và punctuation policy; vì vậy phải chuẩn hóa Unicode và định nghĩa rõ việc giữ dấu câu/khoảng trắng.

### 12.3. Vì sao cần cả WER và CER?

- WER cho thấy lỗi ở cấp token và dễ diễn giải với ASR.
- CER nhạy với lỗi dấu, chính tả và biến thể ký tự.
- Segmented-word WER hữu ích khi có word segmenter tiếng Việt được cố định.
- Exact match cho fields như mã đơn hàng/số tiền có thể quan trọng hơn WER tổng thể.

Một model có CER tốt nhưng WER cao có thể mắc lỗi phân tách/từ; ngược lại WER whitespace-token tốt không đảm bảo dấu tiếng Việt chính xác.

### 12.4. Tính WER/CER tổng thể

~~~python
import unicodedata
import jiwer


def normalize_text(text):
    text = unicodedata.normalize("NFC", str(text))
    text = text.lower().strip()
    return " ".join(text.split())


def score_corpus(references, hypotheses):
    refs = [normalize_text(x) for x in references]
    hyps = [normalize_text(x) for x in hypotheses]
    if len(refs) != len(hyps):
        raise ValueError("reference/hypothesis counts differ")

    return {
        "whitespace_token_wer": jiwer.wer(refs, hyps),
        "cer": jiwer.cer(refs, hyps),
        "samples": len(refs),
        "reference_characters": sum(len(x) for x in refs),
        "reference_tokens": sum(len(x.split()) for x in refs),
    }
~~~

Đây là scoring tối giản: lowercase, NFC và collapse whitespace. Nếu use case cần punctuation removal, number normalization hoặc segmented-word WER, tạo các metric variants riêng và version hóa policy. Không xóa dấu tiếng Việt mặc định.

### 12.5. Tính WER theo word segmentation

Có thể dùng một word segmenter tiếng Việt đã versioned, chẳng hạn một thư viện như underthesea, để biến câu thành chuỗi token có dấu phân cách rõ ràng. Chạy cùng segmenter và cùng options trên reference/hypothesis. Báo tên/version segmenter, vì thay segmenter có thể thay WER dù model predictions không đổi.

### 12.6. Alignment

Edit-distance alignment ghép reference và hypothesis thành các operations equal, substitute, delete và insert. Alignment giúp tìm vị trí và ngữ cảnh của lỗi thay vì chỉ xem tổng WER.

~~~python
import jiwer


def inspect_alignment(reference, hypothesis):
    ref = normalize_text(reference)
    hyp = normalize_text(hypothesis)
    result = jiwer.process_words(ref, hyp)

    ref_tokens = ref.split()
    hyp_tokens = hyp.split()
    operations = []

    for chunk in result.alignments[0]:
        ref_part = ref_tokens[
            chunk.ref_start_idx:chunk.ref_end_idx
        ]
        hyp_part = hyp_tokens[
            chunk.hyp_start_idx:chunk.hyp_end_idx
        ]
        if chunk.type != "equal":
            operations.append({
                "type": chunk.type,
                "reference": ref_part,
                "hypothesis": hyp_part,
            })
    return {
        "wer": result.wer,
        "substitutions": result.substitutions,
        "deletions": result.deletions,
        "insertions": result.insertions,
        "errors": operations,
    }
~~~

Tên alignment chunk types phụ thuộc jiwer version; kiểm tra trên vài câu đã biết trước khi xử lý toàn bộ corpus. Khi có nhiều cách alignment cùng edit distance, alignment được chọn có thể khác; hãy dùng cùng version và policy.

### 12.7. Ví dụ alignment

Reference: “tôi muốn kiểm tra đơn hàng”.

Hypothesis: “tôi muốn kiểm đơn hàng”.

| Reference | Hypothesis | Operation |
| --- | --- | --- |
| tôi | tôi | Equal |
| muốn | muốn | Equal |
| kiểm | kiểm | Equal |
| tra | — | Deletion |
| đơn | đơn | Equal |
| hàng | hàng | Equal |

Ở mức token whitespace, cụm “tra” bị xóa; cần kiểm tra audio để biết đây là model bỏ âm tiết, reference sai, hay chunk boundary bị cắt.

## 13. Taxonomy phân tích lỗi phiên âm

WER chỉ đếm edit operations; để cải thiện model cần gắn lỗi với nguyên nhân có thể kiểm chứng.

### 13.1. Nhóm lỗi theo alignment

| Loại | Định nghĩa | Ví dụ |
| --- | --- | --- |
| Substitution | Token đúng bị thay bằng token khác | “bàn” → “bạn” |
| Deletion | Token trong reference bị bỏ | Reference “tôi sẽ đến”, output “tôi đến” |
| Insertion | Output thêm token không có trong reference | Reference “đã gửi”, output “đã được gửi” |

Một sample có thể có nhiều loại lỗi. Ghi counts và token context, không chỉ gán một nhãn duy nhất cho cả utterance.

### 13.2. Nhóm lỗi âm học

- Noise nền, gió, tiếng xe hoặc tiếng quạt.
- Reverberation/echo trong phòng.
- Clipping, low volume hoặc microphone xa.
- Overlapping speakers và cross-talk.
- Speech rate nhanh, nói nhỏ hoặc ngập ngừng.
- Accent/region chưa đại diện trong train.
- Code-switching và từ mượn.

### 13.3. Nhóm lỗi ngôn ngữ

- Dấu thanh/dấu phụ tiếng Việt.
- Từ đồng âm hoặc gần âm.
- Tên người, địa danh, thương hiệu.
- Chữ viết tắt, acronym và thuật ngữ chuyên ngành.
- Số, ngày tháng, tiền tệ, mã đơn hàng.
- Filler words, repetitions và false starts.
- Punctuation/capitalization conventions.
- Word segmentation và compound words.

### 13.4. Nhóm lỗi pipeline

- Sample rate hoặc channel handling sai.
- Transcript không khớp chunk audio.
- Cắt chunk giữa từ hoặc mất context.
- Language/task prompt sai.
- Truncation do max input/output length.
- Normalization không nhất quán giữa reference và hypothesis.
- Decoder settings khác giữa baseline và fine-tuned model.

### 13.5. Nguyên nhân phải được xác minh

Một substitution không tự động là lỗi accent; một deletion không tự động là model capacity. Nghe lại audio, kiểm tra transcript reference và pipeline trước khi gán root cause. Có thể gắn nhãn “unknown” nếu bằng chứng chưa đủ.

## 14. Error analysis theo sample và subgroup

### 14.1. Bảng lỗi theo sample

Tạo một report có:

| Field | Mục đích |
| --- | --- |
| sample_id | Liên kết sample đã pseudonymize |
| reference | Transcript chuẩn hóa |
| hypothesis | Prediction chuẩn hóa |
| S/D/I | Counts của edit operations |
| WER/CER | Error rates của sample |
| duration_s | Phân tích theo độ dài |
| speaker/domain/noise | Phân tích subgroup |
| error_tags | Nhãn lỗi đã xác minh |
| reviewer_note | Ghi chú không chứa thông tin nhạy cảm |

Không đưa raw audio hoặc speaker identity vào public report nếu chưa có quyền.

### 14.2. WER theo subgroup

Với mỗi subgroup, tính corpus-level WER trên toàn bộ reference/hypothesis của nhóm. Không lấy trung bình đơn giản của per-utterance WER nếu muốn corpus WER, vì câu ngắn và câu dài có trọng số khác nhau.

~~~python
import pandas as pd
import jiwer


def group_wer_report(
    predictions,
    group_column,
    reference_column="reference",
    hypothesis_column="hypothesis",
):
    rows = []
    for group_value, group in predictions.groupby(
        group_column,
        dropna=False,
    ):
        refs = [normalize_text(x) for x in group[reference_column]]
        hyps = [normalize_text(x) for x in group[hypothesis_column]]
        rows.append({
            "group": str(group_value),
            "samples": len(group),
            "reference_tokens": sum(len(x.split()) for x in refs),
            "wer": jiwer.wer(refs, hyps),
            "cer": jiwer.cer(refs, hyps),
        })
    return pd.DataFrame(rows)
~~~

Chỉ tính subgroup khi sample size đủ để diễn giải. Luôn kèm số samples/reference tokens; WER ước lượng từ vài chục tokens có uncertainty lớn.

### 14.3. Các lát cắt cần kiểm tra

- Speaker-disjoint groups và accent/region nếu được thu thập hợp lệ.
- Thiết bị/microphone và recording environment.
- Noise condition và signal quality.
- Short vs long utterances.
- Domain vocabulary và named entities.
- Speech rate, code-switching và overlap.
- Số lượng speaker trong recording.

Không suy luận accent, giới tính hoặc thuộc tính nhạy cảm từ voice recordings nếu không có cơ sở và quyền phù hợp. Dùng metadata được thu thập có mục đích, có kiểm soát.

### 14.4. Confusion list

Tổng hợp substitutions thường gặp thành confusion pairs, ví dụ:

| Reference | Hypothesis | Possible investigation |
| --- | --- | --- |
| “bàn” | “bạn” | Dấu thanh, context và audio quality |
| Tên riêng A | Từ thông dụng B | Vocabulary/domain coverage |
| “mười lăm” | “mười năm” | Number expression và phonetic similarity |
| Thuật ngữ X | Thuật ngữ Y | Domain lexicon và pronunciation |

Các ví dụ phải được rút từ predictions thật theo một quy tắc chọn rõ ràng và ẩn danh trước khi chia sẻ.

### 14.5. Ưu tiên lỗi theo impact

Xếp hạng lỗi dựa trên:

- Frequency: xuất hiện bao nhiêu lần.
- Severity: hậu quả nếu lỗi xảy ra.
- Detectability: người dùng có dễ nhận ra không.
- Fixability: có thể xử lý bằng data, normalization, decoding hay model change.
- Coverage: lỗi ảnh hưởng một subgroup hay toàn bộ hệ thống.

Ví dụ, lỗi dấu câu có thể ít nghiêm trọng hơn lỗi số tiền hoặc mã xác thực trong một workflow. Ưu tiên phải theo use case, không chỉ theo số lần xuất hiện.

## 15. Thí nghiệm cải thiện theo error analysis

Sau khi phân tích baseline/fine-tuned predictions, chọn một giả thuyết có thể kiểm tra. Không thay đồng thời quá nhiều yếu tố khiến không biết cải thiện đến từ đâu.

### 15.1. Nếu lỗi do domain vocabulary

- Bổ sung audio/transcript có các thuật ngữ và tên riêng.
- Cân bằng coverage của từ hiếm.
- Xây validation subset chứa vocabulary mục tiêu.
- Kiểm tra prompt/decoding hoặc contextual biasing nếu runtime hỗ trợ.

Không chỉ thêm glossary vào test set hoặc sửa output thủ công.

### 15.2. Nếu lỗi do noise/channel

- Bổ sung noise augmentation phù hợp.
- Thu thập dữ liệu từ microphone/environment thực tế.
- So sánh channel selection, denoising hoặc VAD.
- Báo riêng clean/noisy subset để thấy trade-off.

### 15.3. Nếu lỗi do accent/speaker variation

- Bổ sung speaker diversity với quyền sử dụng hợp lệ.
- Cân bằng data theo speaker/domain thay vì lặp quá nhiều một speaker.
- Đánh giá speaker-disjoint và subgroup metrics.
- Kiểm tra liệu gains có lan sang speaker chưa thấy hay chỉ memorization.

### 15.4. Nếu lỗi do segmentation

- Điều chỉnh VAD/utterance boundaries.
- Thêm context overlap giữa chunks và loại duplicate output đúng cách.
- Giữ timestamps để ghép transcript về recording.
- Đánh giá riêng lỗi ở đầu/cuối chunk.

### 15.5. Nếu lỗi do normalization

- Chuẩn hóa Unicode NFC.
- Thống nhất policy numbers, punctuation, abbreviations và filler words.
- Giữ raw references để audit.
- Báo cả strict metric và normalized metric khi cả hai có ý nghĩa.

### 15.6. Ablation plan

Ví dụ:

| Run | Thay đổi so với baseline fine-tune | Câu hỏi |
| --- | --- | --- |
| A | Thêm noise augmentation | Noisy WER có giảm không? |
| B | Thêm domain vocabulary samples | Named-entity error có giảm không? |
| C | Điều chỉnh segmentation/VAD | Boundary deletions có giảm không? |
| D | Kết hợp A+B sau khi đánh giá riêng | Có interaction hoặc trade-off không? |

Giữ cùng split, model initialization policy, training budget và evaluation script. Dùng validation để chọn, test chỉ để xác nhận cuối.

## 16. Đánh giá chất lượng và chi phí triển khai

### 16.1. Quality metrics

Báo cáo tối thiểu:

- Corpus whitespace-token WER.
- CER.
- Segmented-word WER nếu có word segmenter đáng tin.
- Per-subgroup WER/CER.
- S/D/I counts và top confusion pairs.
- Exact match cho các fields quan trọng nếu use case yêu cầu.

### 16.2. Latency và throughput

Đo:

- Real-time factor (RTF): processing time chia audio duration.
- p50/p95/p99 request latency nếu chạy service.
- Audio seconds processed per wall-clock second.
- Batch throughput và concurrency.
- Cold start và steady-state riêng.

RTF nhỏ hơn 1 nghĩa là xử lý nhanh hơn thời lượng audio trong điều kiện đo; nó không thay thế end-to-end latency khi có queue/network.

$$
\operatorname{RTF}=
\frac{\text{wall-clock processing time}}
{\text{audio duration}}.
$$

### 16.3. Memory và model size

Ghi checkpoint size, parameter count, peak GPU memory, CPU RAM và memory khi batch/concurrency tăng. Với Whisper generation, decoder KV cache và output length cũng ảnh hưởng memory.

### 16.4. Quality-cost trade-off

Một fine-tuned model có WER tốt hơn nhưng latency/memory vượt ngân sách có thể không phù hợp production. Báo trade-off theo cùng hardware, decoding settings và input distribution. Không so model baseline trên CPU với fine-tuned model trên GPU rồi kết luận model nhanh hơn.

### 16.5. Human review

Nếu transcript dùng cho quyết định có hậu quả, thiết kế human review cho low-confidence/critical fields. Confidence score của decoder không mặc nhiên calibrated; cần đánh giá calibration hoặc xây rule review dựa trên lỗi thực tế. Không dùng WER trung bình làm bằng chứng duy nhất rằng output an toàn để tự động hành động.

## 17. Lưu artifacts và bảo đảm tái lập

### 17.1. Artifacts cần lưu

- Raw dataset manifest có kiểm soát truy cập.
- Dataset version/hash và split assignment.
- Transcript normalization policy/version.
- Model ID, checkpoint hash và processor/tokenizer version.
- Training config, random seeds và code commit.
- Training logs, validation curves và checkpoint selection rule.
- Baseline/fine-tuned predictions.
- Evaluation script và metrics output.
- Error taxonomy, sample IDs đã pseudonymize và analysis report.

### 17.2. Checkpoint và optimizer state

Nếu cần resume training, lưu optimizer state, scheduler state, scaler state (nếu dùng mixed precision), global step và random states. Nếu chỉ lưu model weights, không thể khôi phục chính xác training trajectory. Ghi rõ artifact nào là final inference checkpoint và artifact nào phục vụ resume.

### 17.3. Reproducibility

Set Python/NumPy/PyTorch seeds và ghi hardware/software versions. Một số GPU kernels có thể không deterministic. Báo mức tái lập kỳ vọng: exact deterministic, metric-level within tolerance hoặc trend reproducibility.

### 17.4. Dataset card và model card

Dataset card mô tả nguồn, license, speaker population, recording conditions, annotation protocol, splits, known gaps và privacy constraints. Model card mô tả intended use, language/domain, performance tổng thể/subgroup, failure modes, decoding configuration, latency/memory và out-of-scope use.

### 17.5. Không chia sẻ raw voice data mặc định

Chỉ chia sẻ audio khi license/consent cho phép. Nếu không, cung cấp manifest đã ẩn danh, code, schema, aggregate metrics, synthetic examples hoặc quy trình truy cập có kiểm soát. Không commit raw recordings, credentials, personal metadata hoặc transcript nhạy cảm vào repository công khai.

## 18. Case study minh họa

Một nhóm triển khai ASR cho hội thoại hỗ trợ kỹ thuật tiếng Việt. Họ có 12 giờ audio đã được cấp quyền sử dụng, từ nhiều speakers và recording sessions. Nhóm tách 70% speakers vào train, 15% speakers vào validation và 15% speakers vào test; tất cả chunks từ một session được giữ trong cùng split. Các tỷ lệ này chỉ là ví dụ; split thực tế cần dựa trên số speakers, domain coverage và sample size.

### 18.1. Protocol

- Resample audio về mono 16 kHz theo channel policy đã kiểm tra.
- Segment audio thành utterances không vượt cửa sổ model; lưu timestamps.
- Giữ raw transcript và tạo normalized reference theo NFC, lowercase, whitespace collapse.
- Dùng pretrained Whisper-small làm baseline trên validation.
- Fine-tune Whisper-small trên train, chọn checkpoint theo validation whitespace-token WER.
- Khóa model, normalization, decoding và metric code trước final test.
- Tính whitespace-token WER, CER và subgroup WER; báo thêm segmented-word WER nếu segmenter được version hóa.

### 18.2. Kết quả giả định

| Metric | Pretrained baseline | Fine-tuned model |
| --- | ---: | ---: |
| Whitespace-token WER | 31,4% | 22,8% |
| CER | 12,6% | 8,9% |
| Named-entity substitution rate | 18,0% | 12,5% |
| Noisy-subset WER | 43,2% | 36,7% |
| Real-time factor | 0,31 | 0,33 |

Các số liệu trên là giả định để minh họa cách đọc kết quả, không phải benchmark đã chạy. Chênh lệch latency/RTF cần đo trên cùng hardware, batch policy và decoding configuration.

Trong ví dụ, named-entity substitution rate được định nghĩa là tỷ lệ entity mentions được gán nhãn trong reference bị phiên âm sai; cần báo số mentions làm denominator và guideline nhận diện entity.

### 18.3. Diễn giải

- WER/CER giảm cho thấy fine-tuning cải thiện transcript theo scoring policy đã chọn.
- Named-entity error vẫn cao hơn mục tiêu nghiệp vụ có thể yêu cầu; cần phân tích riêng tên riêng và mã.
- Noisy-subset WER còn cao, cho thấy augmentation/data coverage cần được nghiên cứu.
- RTF tăng nhẹ có thể do decoding/configuration hoặc implementation; cần profile trước khi kết luận nguyên nhân.

### 18.4. Error analysis

Nhóm lấy top substitution pairs và các samples có nhiều deletions. Sau khi nghe audio và audit references, họ phân loại lỗi thành:

1. Tên sản phẩm chưa xuất hiện đủ trong train.
2. Deletion ở cuối utterance do segmentation/VAD.
3. Dấu thanh nhầm trong audio nhiễu.
4. Số viết bằng chữ/digits không nhất quán giữa annotators.

Mỗi nguyên nhân là giả thuyết cần được kiểm tra. Nhóm tạo validation slices cho named entities, noisy speech và chunk boundaries, thử từng biện pháp riêng rồi xác nhận trên test một lần theo protocol khóa.

### 18.5. Quyết định triển khai

Không chỉ dựa trên WER trung bình. Kiểm tra exact-match cho critical fields, human review rate, subgroup performance, latency và privacy controls. Nếu output được dùng trong workflow có hậu quả, giữ bước xác nhận của con người đối với tên riêng, số tiền hoặc mã quan trọng cho đến khi các failure rates được đánh giá đủ.

## 19. Các lỗi thường gặp

1. **Random split theo utterance:** cùng speaker/session có thể xuất hiện ở train và test.
2. **Không kiểm tra duplicate/overlap:** leakage làm test score lạc quan.
3. **Transcript reference không được audit:** WER phạt model vì lỗi annotation.
4. **Thay đổi normalization sau khi xem test:** biến test thành tuning signal.
5. **Xóa dấu tiếng Việt để giảm WER:** che giấu lỗi lexical quan trọng.
6. **Gọi whitespace WER là linguistic word WER:** nhầm đơn vị đo tiếng Việt.
7. **Không version word segmenter:** metric thay đổi dù predictions không đổi.
8. **Downmix stereo mù quáng:** có thể trộn hai speakers hoặc triệt tiêu tín hiệu.
9. **Đổi metadata sample rate thay vì resample:** audio timing/pitch bị diễn giải sai.
10. **Cắt audio dài tùy tiện:** mất từ ở chunk boundaries.
11. **Không giữ timestamps:** khó audit lỗi segmentation.
12. **Trim silence quá mạnh:** mất âm đầu/cuối nhỏ.
13. **Dùng test set để chọn decoding parameters:** tạo test leakage.
14. **Chỉ báo aggregate WER:** che giấu named-entity/noisy/accent failures.
15. **Lấy trung bình per-utterance WER thay corpus WER:** làm weighting khác.
16. **Không báo denominator/reference token count:** khó diễn giải error rates.
17. **Bỏ samples khó nghe không công bố:** làm metric optimistic.
18. **Không lưu baseline predictions:** không thể so paired errors.
19. **Fine-tune quá lâu theo train loss:** có thể overfit domain corpus.
20. **Không kiểm tra model language/task prompt:** model có thể transcribe sai ngôn ngữ/task.
21. **Padding labels sai:** decoder loss tính cả padding tokens.
22. **Không kiểm tra label prefix/decoder start token:** training targets lệch.
23. **Dùng batch/learning rate mặc định mà không kiểm tra:** có thể OOM hoặc unstable.
24. **Không pin Transformers/Datasets versions:** API và generation behavior thay đổi.
25. **So model với decoding settings khác nhau:** không biết gain đến từ weights hay decoder.
26. **Không phân biệt baseline validation với final test:** vô tình dùng test để phát triển.
27. **Chỉ chọn một ví dụ lỗi nổi bật:** không đại diện error distribution.
28. **Gán root cause mà không nghe/audit audio:** confusion pair không chứng minh nguyên nhân.
29. **Chia sẻ raw voice recordings không có quyền:** vi phạm privacy/license.
30. **Triển khai tự động chỉ dựa vào WER:** bỏ qua critical-field errors và human review.

## 20. Bài tập tự luyện và checklist

### Bài A — WER

Reference có 100 tokens. Alignment cho thấy 8 substitutions, 5 deletions và 2 insertions. Tính WER.

### Bài B — CER

Reference có 500 ký tự. Có 12 substitutions, 4 deletions và 9 insertions. Tính CER.

### Bài C — Tiếng Việt

Vì sao whitespace-token WER không luôn tương đương linguistic word WER tiếng Việt? Nêu cách báo cáo để kết quả có thể tái lập.

### Bài D — Data split

Một recording dài được chia thành 20 chunks. Vì sao không nên phân bổ ngẫu nhiên từng chunk vào train/validation/test? Đề xuất split unit phù hợp.

### Bài E — Audio preprocessing

Audio stereo có speaker A ở channel trái và speaker B ở channel phải. Vì sao downmix trung bình có thể gây hại? Nêu một channel policy phù hợp nếu task chỉ nhận dạng speaker A.

### Bài F — Baseline và test

Nhóm chạy pretrained model trên test, xem lỗi, thay normalization và decoding settings nhiều lần rồi báo score tốt nhất. Sai ở đâu? Đề xuất quy trình đúng.

### Bài G — Error analysis

WER giảm nhưng lỗi mã đơn hàng tăng. Vì sao average WER chưa đủ? Nêu metric/guardrail bổ sung.

### Bài H — Chunking

Một utterance bị deletion ở từ cuối sau khi segment. Nêu ít nhất ba nguyên nhân có thể và cách xác minh.

### Đáp án tự đối chiếu

**A.** $WER=(8+5+2)/100=0,15=15\%$.

**B.** $CER=(12+4+9)/500=0,05=5\%$.

**C.** Whitespace thường tách âm tiết; từ đa âm tiết có thể chứa spaces. Báo whitespace-token/syllable-level WER, CER và segmented-word WER nếu dùng segmenter đã cố định/versioned.

**D.** Chunks từ cùng recording có nội dung, speaker và acoustic context liên quan, gây leakage. Split theo speaker/session/recording trước khi chunking hoặc đảm bảo toàn bộ chunks của group thuộc cùng split.

**E.** Downmix trộn hai speakers và có thể gây overlap/cancellation. Chọn channel trái nếu xác nhận speaker A ở đó, hoặc tách channels thành streams theo thiết kế; ghi policy và kiểm tra audio.

**F.** Test đã bị dùng để tune normalization/decoding, nên không còn independent. Dùng validation để phát triển và khóa protocol; chỉ đánh giá baseline/fine-tuned trên test một lần theo quy trình cuối.

**G.** WER tổng có thể giảm trong khi critical field exact-match giảm chất lượng. Báo exact match/field error rate cho mã đơn hàng, số tiền; có threshold human review và guardrails.

**H.** VAD cắt mất cuối từ; chunk duration/window truncation; transcript alignment sai; model max output length; silence trimming quá mạnh. Kiểm tra waveform/timestamps, nghe vùng ranh giới, so transcript chunk và output decoding.

### Checklist dự án ASR

- [ ] Xác định use case, language/domain và critical fields.
- [ ] Xác nhận license, consent/legal basis và privacy controls.
- [ ] Tạo manifest có sample/speaker/session IDs pseudonymized.
- [ ] Chia split theo speaker/session/source trước khi chunking.
- [ ] Kiểm tra duplicate, overlap, sample rate, channels và duration.
- [ ] Resample thật sự về target sample rate và kiểm tra channel policy.
- [ ] Xây segmentation có timestamps và transcript alignment.
- [ ] Giữ raw reference và version hóa normalization.
- [ ] Định nghĩa whitespace WER, CER và segmented-word WER nếu dùng.
- [ ] Chạy pretrained baseline trên validation.
- [ ] Smoke test model, processor, labels, collator và generation.
- [ ] Fine-tune với validation-based checkpoint selection.
- [ ] Lưu code/config/seed/checkpoint/optimizer state phù hợp.
- [ ] Khóa protocol trước final test.
- [ ] So sánh baseline và fine-tuned predictions trên cùng test samples.
- [ ] Báo corpus WER/CER, S/D/I và subgroup metrics.
- [ ] Audit alignment, confusion pairs và ít nhất ba error categories.
- [ ] Kiểm tra named entities, numbers, accent/noise và chunk boundaries.
- [ ] Đo RTF, latency, throughput và peak memory trên cùng hardware.
- [ ] Ẩn danh failure examples và bảo vệ raw voice data.
- [ ] Viết model limitations, human-review policy và deployment guardrails.

**Kết luận:** Dự án fine-tuning ASR chỉ hoàn chỉnh khi model, corpus, scoring policy và error analysis được kiểm soát cùng nhau. WER/CER định lượng lỗi transcript, alignment cho biết substitutions/deletions/insertions, còn subgroup analysis giúp phát hiện những trường hợp average score che giấu. Với tiếng Việt, phải ghi rõ whitespace-token hay segmented-word WER và giữ dấu trong metric phù hợp. Trong **AI_DEEP_LEARNING**, hãy đánh giá fine-tuned model trên test độc lập, đo cả chi phí triển khai và giữ human review cho những trường hợp mà lỗi phiên âm có hậu quả đáng kể.
