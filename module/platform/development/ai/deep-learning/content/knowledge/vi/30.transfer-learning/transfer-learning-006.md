# Xử lý normalization khi fine-tuning trên tập dữ liệu nhỏ

Trong module **AI_DEEP_LEARNING**, học chuyển giao (transfer learning) tận dụng biểu diễn đã học từ một tập dữ liệu nguồn để giải quyết tác vụ trên tập dữ liệu đích. Khi tập đích nhỏ, mô hình có thể chỉ có vài trăm hoặc vài nghìn mẫu, trong khi backbone đã được huấn luyện trên tập lớn với phân phối ảnh, âm thanh hoặc dữ liệu khác. Khi đó, cách xử lý normalization ảnh hưởng đáng kể tới độ ổn định và khả năng tổng quát hóa.

Với các backbone dùng **Batch Normalization (BatchNorm/BN)**, cần phân biệt hai thành phần: thống kê chạy (running mean và running variance) được tích lũy trong quá trình forward ở chế độ train; và affine parameters (gamma, beta) được học bằng gradient. Hai thành phần này có thể được điều khiển độc lập. Ta có thể đóng băng running statistics nhưng vẫn fine-tune gamma/beta, đóng băng toàn bộ BatchNorm, hoặc cho phép thích nghi thống kê theo miền dữ liệu đích. Đây là những quyết định khác nhau, không nên gộp thành một lựa chọn bật/tắt duy nhất.

Bài học thuộc chương **Học chuyển giao** tập trung vào việc chọn chiến lược normalization phù hợp khi fine-tune trên dữ liệu ít. Nội dung giải thích hành vi train/eval của BatchNorm, tác động của batch nhỏ, khác biệt giữa freeze statistics và freeze affine parameters, recalibration, domain shift, SyncBatchNorm, gradient accumulation và các lựa chọn GroupNorm/LayerNorm/InstanceNorm. Các ví dụ PyTorch cho thấy cách đóng băng BN đúng sau mỗi lần chuyển model sang train mode, chỉ huấn luyện gamma/beta, và hiệu chỉnh running statistics bằng dữ liệu train đích. Phần cuối đề xuất protocol đánh giá để tránh leakage và chọn cấu hình dựa trên validation.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò của normalization trong mạng nơ-ron và transfer learning.
2. Mô tả BatchNorm forward trong train mode và eval mode.
3. Phân biệt running mean/variance với affine parameters gamma/beta.
4. Giải thích vì sao batch nhỏ làm running statistics nhiễu.
5. Phân biệt freeze BatchNorm statistics với freeze toàn bộ BatchNorm.
6. Chọn giữa giữ source statistics, cập nhật target statistics và recalibration.
7. Hiểu cách PyTorch xử lý BatchNorm khi gọi train() và eval().
8. Đóng băng running statistics mà vẫn huấn luyện affine parameters.
9. Đóng băng cả statistics và affine parameters.
10. Thực hiện BN recalibration bằng dữ liệu train đích mà không cập nhật weights.
11. Phân tích domain shift và ảnh hưởng của preprocessing.
12. Hiểu giới hạn của gradient accumulation đối với BatchNorm.
13. So sánh BatchNorm với GroupNorm, LayerNorm và InstanceNorm.
14. Hiểu khi nào SyncBatchNorm có thể giúp và khi nào không.
15. Thiết kế ablation cho normalization strategies.
16. Đánh giá accuracy, calibration, stability và generalization trên tập validation/test độc lập.

## 2. Normalization trong transfer learning

Normalization biến đổi activation hoặc input để kiểm soát scale và phân phối các giá trị mà mạng xử lý. Trong deep learning, normalization có thể được áp dụng ở input pipeline hoặc bên trong các layer của backbone.

Trong transfer learning, backbone đã học được weights cùng với các đặc tính phân phối activation trong quá trình pretraining. Khi chuyển sang tập đích, các đặc tính này có thể thay đổi do:
- Khác domain hoặc nguồn thu thập.
- Khác camera, cảm biến, ánh sáng hoặc độ phân giải.
- Khác preprocessing và input normalization.
- Khác class distribution hoặc nội dung dữ liệu.
- Số lượng mẫu nhỏ làm ước lượng thống kê không ổn định.
- Batch size fine-tuning nhỏ hơn nhiều so với pretraining.

Một chiến lược normalization phù hợp cần cân bằng việc giữ lại thông tin thống kê đã học và khả năng thích nghi với miền đích.

### 2.1. Hai nhóm normalization cần phân biệt

**Input normalization** là phép biến đổi dữ liệu trước khi đưa vào backbone, ví dụ chuyển pixel về [0,1] rồi trừ mean và chia standard deviation.

**Feature normalization** là các layer nằm trong mạng, ví dụ BatchNorm, GroupNorm hoặc LayerNorm. Các layer này tác động lên activation ở giữa các tầng.

Không thể thay thế input preprocessing bằng cách đóng băng BatchNorm. Nếu backbone pretrained yêu cầu mean/std cụ thể mà inference dùng preprocessing khác, activation distribution có thể lệch ngay từ layer đầu.

### 2.2. Mục tiêu khi fine-tune tập nhỏ

Một số mục tiêu thường gặp:
- Giữ ổn định biểu diễn đã học từ dữ liệu nguồn.
- Cho phép backbone thích nghi với domain đích khi cần.
- Tránh running statistics bị chi phối bởi một vài minibatches.
- Giảm số tham số cần cập nhật khi dữ liệu ít.
- Giữ hiệu năng validation ổn định qua random seeds.
- Tránh dùng validation/test data để cập nhật thống kê.

Không có một cấu hình tối ưu cho mọi dataset. Lựa chọn phải dựa trên độ tương đồng source-target, batch size thực tế, kiến trúc và kết quả validation.

## 3. Batch Normalization hoạt động thế nào?

Với activation x của một channel, BatchNorm chuẩn hóa theo mean và variance được tính trên minibatch. Sau đó layer áp dụng scale và shift:

\[
\operatorname{BN}(x)
=
\gamma
\frac{x-\mu_B}{\sqrt{\sigma_B^2+\epsilon}}
+\beta.
\]

Trong đó:
- \(\mu_B\): mean của minibatch.
- \(\sigma_B^2\): variance của minibatch.
- \(\epsilon\): hằng số nhỏ để ổn định số học.
- \(\gamma\): learnable scale (weight).
- \(\beta\): learnable shift (bias).

Với BatchNorm2d, thống kê được tính cho mỗi channel trên batch và các chiều không gian H, W. BatchNorm1d thường được dùng cho vector hoặc feature tensor có layout phù hợp; BatchNorm3d dùng cho dữ liệu ba chiều theo channel.

### 3.1. Running statistics

Trong train mode, BatchNorm dùng thống kê minibatch để chuẩn hóa activation hiện tại và cập nhật running mean/variance để dùng khi inference.

Với momentum m theo quy ước của PyTorch:

\[
\mu_{run}^{new}
=(1-m)\mu_{run}^{old}+m\mu_B.
\]

Running variance được cập nhật tương tự theo quy tắc của layer. Trong PyTorch, momentum ở đây là hệ số của batch mới trong exponential moving average; ý nghĩa tham số khác với cách gọi momentum trong một số optimizer.

### 3.2. Affine parameters

Gamma và beta là tham số học được:
- Gamma điều khiển scale sau normalization.
- Beta điều khiển shift sau normalization.

Chúng được cập nhật bằng backpropagation nếu requires_grad=True. Việc gọi BatchNorm ở eval mode không tự động đóng băng gamma/beta. Nếu chúng vẫn được phép tính gradient và nằm trong optimizer, chúng vẫn có thể được cập nhật.

### 3.3. Running statistics không phải weights thông thường

Running mean, running variance và số batch đã theo dõi được lưu trong state_dict, nhưng không phải learnable parameters tối ưu bằng gradient như gamma/beta. Chúng là buffers của module.

Vì vậy, chỉ đặt requires_grad=False cho parameters không đủ để đóng băng running statistics. Cần điều khiển mode của BatchNorm.

## 4. Train mode và eval mode của BatchNorm

BatchNorm có hành vi khác nhau tùy module đang ở train hay eval mode.

| Chế độ | Thống kê dùng để chuẩn hóa | Running stats có cập nhật? | Gamma/beta có thể học? |
|---|---|---|---|
| train() | Minibatch hiện tại | Có, nếu track_running_stats=True | Có nếu requires_grad=True |
| eval() | Running mean/variance đã lưu | Không | Vẫn có thể nếu requires_grad=True |

### 4.1. Train mode

Khi module ở train mode và track_running_stats=True, BatchNorm:
1. Tính mean/variance từ batch hiện tại.
2. Dùng các thống kê batch để chuẩn hóa output hiện tại.
3. Cập nhật running mean/variance theo momentum.
4. Tính gradient cho gamma/beta nếu được yêu cầu.

Nếu batch rất nhỏ, thống kê minibatch có thể dao động mạnh.

### 4.2. Eval mode

Khi module ở eval mode và có running statistics, BatchNorm dùng running mean/variance đã tích lũy. Nó không cập nhật các buffer này.

Eval mode không đồng nghĩa với no_grad. Nếu forward được thực hiện ngoài torch.no_grad() và gamma/beta có requires_grad=True, gradient vẫn có thể được tính. Trong validation/inference thông thường, kết hợp model.eval() với torch.no_grad() hoặc inference_mode().

### 4.3. track_running_stats=False

Nếu BatchNorm được tạo với track_running_stats=False, module không lưu running statistics; cả train và eval đều sử dụng batch statistics. Điều này có thể làm inference phụ thuộc các samples cùng batch và đặc biệt không ổn định khi batch inference nhỏ hoặc có thành phần khác nhau.

Không nên tắt tracking chỉ để giải quyết batch nhỏ mà chưa đánh giá hành vi inference.

## 5. Vì sao BatchNorm nhạy với batch nhỏ?

BatchNorm ước lượng mean/variance từ minibatch. Khi số quan sát hữu hiệu ít, thống kê có variance cao và dễ bị outliers hoặc batch composition chi phối.

### 5.1. Batch size và số phần tử thống kê

Với BatchNorm2d, mỗi channel sử dụng các phần tử trên batch và spatial dimensions. Nếu batch có B ảnh, H×W vị trí, số giá trị cho một channel thường là BHW. Tuy nhiên, các vị trí không độc lập hoàn toàn do receptive field và tương quan không gian. Vì vậy, không nên xem BHW là số quan sát độc lập thực sự.

Ở tầng sâu, feature map có thể rất nhỏ về H và W. Khi đó batch nhỏ càng làm thống kê kém ổn định.

### 5.2. Batch composition

Nếu mỗi minibatch chứa một lớp hoặc một domain cụ thể, mean/variance có thể khác với phân phối toàn tập. Với tập đích nhỏ, việc shuffle và stratified sampling có thể ảnh hưởng tới running stats.

### 5.3. Running stats bị lệch

Nếu chỉ fine-tune vài epoch trên một tập nhỏ, running mean/variance có thể:
- Chưa đủ số batch để ổn định.
- Bị ảnh hưởng bởi augmentation mạnh.
- Bị lệch do batch cuối nhỏ.
- Dao động theo thứ tự minibatch.
- Đại diện quá mức cho một vài subgroup.

### 5.4. Hệ quả khi inference

Trong eval mode, model dùng running stats. Nếu các stats này không đại diện cho target distribution, activation sau BatchNorm có thể bị scale/shift sai, làm giảm accuracy hoặc gây calibration drift.

Một mô hình có training loss giảm nhưng validation performance xấu có thể gặp vấn đề BN statistics, nhưng đây chỉ là một giả thuyết. Cần so sánh với overfitting, label noise, preprocessing mismatch và learning rate.

## 6. Hai thành phần có thể điều khiển độc lập

Cần phân biệt rõ hai quyết định:

1. Có cập nhật running statistics không?
2. Có cập nhật gamma/beta không?

Bốn cấu hình khái niệm:

| Running statistics | Gamma/beta | Ý nghĩa |
|---|---|---|
| Freeze | Freeze | Giữ nguyên toàn bộ hành vi BN pretrained |
| Freeze | Train | Dùng source stats, học scale/shift phù hợp target |
| Adapt | Train | Cập nhật stats theo target và học affine parameters |
| Adapt | Freeze | Cập nhật stats nhưng giữ affine parameters cố định |

Cấu hình adapt stats/freeze affine ít được dùng hơn nhưng vẫn có thể hữu ích như ablation. Không nên mặc định mọi layer BN phải có cùng cấu hình; có thể áp dụng theo stage nếu có lý do.

### 6.1. Freeze statistics, train affine

Đây là một chiến lược thường hữu ích khi target data ít nhưng cần điều chỉnh scale/shift của feature. BatchNorm chạy eval để dùng source running stats, trong khi gamma/beta vẫn được cập nhật bằng gradient.

### 6.2. Freeze cả statistics và affine

Chiến lược này giữ BN như một phép biến đổi cố định. Nó giảm số tham số trainable và tránh stats drift. Phù hợp khi backbone được giữ gần như nguyên vẹn hoặc target data quá ít để thích nghi đáng tin cậy.

### 6.3. Adapt statistics và affine

Cho BN ở train mode và để gamma/beta trainable. Có thể phù hợp nếu target distribution khác source đáng kể và minibatches đủ lớn/đa dạng. Với batch nhỏ, cần theo dõi stats và validation cẩn thận.

## 7. Chọn chiến lược theo điều kiện dữ liệu

| Điều kiện | Chiến lược nên đưa vào thử nghiệm đầu tiên | Lý do |
|---|---|---|
| Target rất nhỏ, gần source domain | Freeze running stats; cân nhắc train affine | Giữ thông tin pretrained, giảm nhiễu batch |
| Target nhỏ, domain shift rõ, batch đủ ổn định | Adapt stats và affine | Cho phép BN thích nghi với activation target |
| Target nhỏ, batch rất nhỏ hoặc feature map sâu nhỏ | Freeze stats hoặc thử GroupNorm trong kiến trúc phù hợp | Tránh phụ thuộc thống kê minibatch |
| Backbone phần lớn frozen | Freeze BN stats; affine có thể freeze hoặc train có kiểm soát | Không để buffers trôi khi weights gần như cố định |
| Có target training data không nhãn nhưng đại diện | Cân nhắc BN recalibration | Điều chỉnh running stats mà không cần gradient |
| Có nhiều domain đích | Cân nhắc domain-specific BN | Giữ thống kê riêng theo domain |

Đây là các cấu hình khởi đầu để benchmark, không phải quy tắc tuyệt đối. Hãy dùng validation để quyết định.

## 8. Giữ nguyên source running statistics

Khi target dataset nhỏ và gần với pretraining distribution, giữ running statistics pretrained thường là baseline đáng thử.

Lợi ích:
- Không bị vài minibatches target làm lệch thống kê.
- Giữ hành vi normalization mà backbone đã học.
- Inference ổn định hơn khi batch size nhỏ.
- Dễ tái lập và đơn giản triển khai.

Hạn chế:
- Không thích nghi với domain shift thực sự.
- Source stats có thể không phù hợp target acquisition pipeline.
- Nếu input preprocessing thay đổi, frozen stats có thể làm activation sai scale.

### 8.1. Khi nào nên thử?

- Target có ít mẫu.
- Pretraining và target cùng modality/domain.
- Batch size nhỏ.
- Backbone đã có running stats đáng tin cậy.
- Fine-tuning chỉ mở một phần nhỏ backbone.

### 8.2. Điều cần kiểm tra

So sánh validation với BN stats frozen và adapted. Ghi lại preprocessing, batch size, running means/variances trước và sau fine-tuning. Nếu adapted model kém hơn, kiểm tra stats drift thay vì chỉ tăng training epochs.

## 9. Freeze BatchNorm statistics nhưng vẫn train gamma/beta

Đây là cấu hình quan trọng vì nó tách normalization behavior khỏi affine adaptation.

Trong PyTorch, sau khi gọi model.train(), có thể chuyển riêng các BatchNorm modules sang eval mode. Điều này giữ running statistics nhưng không tự tắt gradient của gamma/beta.

### 9.1. Hàm đặt BN ở eval mode

```python
import torch.nn as nn

def freeze_bn_running_stats(model):
    bn_types = (
        nn.BatchNorm1d,
        nn.BatchNorm2d,
        nn.BatchNorm3d,
        nn.SyncBatchNorm,
    )

    for module in model.modules():
        if isinstance(module, bn_types):
            module.eval()
```

Sau mỗi lần gọi model.train(), phải gọi lại hàm này. model.train() đệ quy chuyển tất cả child modules về train mode, bao gồm cả BatchNorm mà ta vừa đặt eval ở epoch trước.

### 9.2. Training loop

```python
for epoch in range(num_epochs):
    model.train()
    freeze_bn_running_stats(model)

    for inputs, labels in train_loader:
        inputs = inputs.to(device)
        labels = labels.to(device)

        logits = model(inputs)
        loss = criterion(logits, labels)

        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        optimizer.step()
```

Trong cấu hình này, các BN modules dùng running stats đã lưu. Gamma/beta vẫn được cập nhật nếu requires_grad=True và được optimizer quản lý.

### 9.3. Kiểm tra running stats không đổi

Có thể lưu một bản sao running_mean và running_var trước một epoch rồi so sánh sau epoch. Không nên chỉ dựa vào training loss để kết luận BN đã freeze đúng.

## 10. Freeze toàn bộ BatchNorm

Nếu muốn giữ nguyên toàn bộ BatchNorm, cần:
- Đặt BN ở eval mode để không cập nhật running stats.
- Đặt requires_grad=False cho affine parameters.

```python
def freeze_batchnorm_completely(model):
    bn_types = (
        nn.BatchNorm1d,
        nn.BatchNorm2d,
        nn.BatchNorm3d,
        nn.SyncBatchNorm,
    )

    for module in model.modules():
        if isinstance(module, bn_types):
            module.eval()

            if module.affine:
                module.weight.requires_grad_(False)
                module.bias.requires_grad_(False)
```

Hàm trên giữ nguyên running statistics và không huấn luyện gamma/beta. Cần gọi lại sau model.train() vì train() sẽ thay đổi mode của child modules.

### 10.1. Optimizer parameters

Khi tạo optimizer, chỉ truyền các parameters có requires_grad=True:

```python
optimizer = torch.optim.AdamW(
    (p for p in model.parameters() if p.requires_grad),
    lr=1e-4,
    weight_decay=1e-4,
)
```

Nếu optimizer đã được tạo trước khi freeze, parameters bị requires_grad=False sẽ không nhận gradient mới, nhưng nên kiểm tra optimizer groups để bảo đảm cấu hình rõ ràng. Việc loại chúng khỏi optimizer giúp tránh state không cần thiết.

## 11. Chỉ huấn luyện affine parameters của BatchNorm

Một chiến lược nhẹ là freeze backbone weights, giữ BN running stats, nhưng cho phép gamma/beta học. Cách này có thể thích nghi scale/shift mà không cập nhật convolutional weights.

### 11.1. Thiết lập parameters

```python
def configure_bn_affine_only(model):
    for parameter in model.parameters():
        parameter.requires_grad_(False)

    bn_types = (
        nn.BatchNorm1d,
        nn.BatchNorm2d,
        nn.BatchNorm3d,
        nn.SyncBatchNorm,
    )

    for module in model.modules():
        if isinstance(module, bn_types):
            module.eval()

            if module.affine:
                module.weight.requires_grad_(True)
                module.bias.requires_grad_(True)
```

Sau khi cấu hình, có thể tạo optimizer từ các parameters được mở lại. Nếu classifier head mới được thêm vào, cần bật requires_grad cho head riêng.

### 11.2. BN affine-only không phải full fine-tuning

Chiến lược này chỉ thay đổi affine parameters của BN và các head được mở rõ ràng. Nó có ít trainable parameters hơn full fine-tuning nhưng cũng có capacity thích nghi hạn chế.

### 11.3. Khi nào có ích?

- Dataset rất nhỏ.
- Muốn giảm overfitting.
- Backbone pretrained có representation tốt.
- Chỉ cần điều chỉnh activation scale/shift hoặc classifier head.

Hãy so sánh với linear probing, head-only training và partial fine-tuning.

## 12. Thích nghi running statistics trên target data

Nếu source và target domains khác nhau, source running stats có thể không còn đại diện. Cho BN cập nhật statistics bằng target training data là một lựa chọn.

### 12.1. Adapt trong fine-tuning

Đặt toàn bộ model ở train mode khiến BN dùng batch stats và cập nhật running stats. Gamma/beta có thể đồng thời được huấn luyện.

Rủi ro:
- Batch nhỏ tạo thống kê nhiễu.
- Augmentation làm running stats phản ánh augmentation distribution thay vì inference distribution.
- Thứ tự batch ảnh hưởng exponential moving average.
- Target train split nhỏ có thể không đại diện deployment.

### 12.2. Adapt chỉ statistics

Có thể cập nhật running stats nhưng freeze gamma/beta. Điều này tách việc điều chỉnh mean/variance khỏi việc học affine scale/shift.

### 12.3. Domain shift phải được xác định

Không nên adapt BN chỉ vì target task khác tên class. Điều quan trọng là phân phối activation thay đổi đến mức nào. Khác nhãn không nhất thiết đồng nghĩa khác low-level image statistics; ngược lại, cùng nhãn có thể đến từ sensor/domain rất khác.

## 13. BatchNorm recalibration

BN recalibration là quá trình chạy forward trên dữ liệu train đích để ước lượng running statistics mới, trong khi không cập nhật model weights bằng gradient.

Quy trình thường dùng:
1. Nạp checkpoint với weights đã chọn.
2. Chỉ chuyển các BatchNorm modules sang train mode.
3. Giữ Dropout và các module khác ở eval mode.
4. Reset running stats nếu muốn ước lượng lại từ đầu.
5. Chạy forward trên target training data.
6. Đặt toàn model về eval mode.
7. Đánh giá trên validation.

### 13.1. Vì sao recalibration hữu ích?

Nó cho phép điều chỉnh running stats theo target data mà không cần fine-tune toàn bộ backbone. Có thể dùng khi weights đã ổn định nhưng source BN stats không phù hợp target.

### 13.2. Dữ liệu dùng recalibration

Chỉ dùng target training data được phép dùng trong training protocol. Không dùng validation/test để hiệu chỉnh stats nếu muốn giữ đánh giá độc lập.

Nếu có unlabeled target training data hợp lệ, có thể dùng vì recalibration không cần labels. Cần ghi rõ nguồn và số lượng mẫu.

### 13.3. Recalibration và augmentation

Nếu inference dùng ảnh gốc đã resize/normalize, recalibration nên dùng preprocessing tương thích với inference. Random crop/strong color jitter có thể làm thống kê không đại diện cho deployment. Có thể dùng deterministic transforms và nhiều samples.

### 13.4. Momentum=None

Trong PyTorch, đặt BatchNorm momentum=None sẽ dùng cumulative moving average theo số batches đã quan sát thay vì exponential moving average. Điều này hữu ích cho calibration pass, nhưng trung bình batch không hoàn toàn tương đương trung bình trên mọi sample nếu batch sizes khác nhau. Có thể dùng batch size cố định hoặc drop_last để giảm khác biệt.

## 14. PyTorch: recalibrate BN statistics

Ví dụ dưới đây giữ các module khác ở eval mode, chỉ bật BatchNorm và tắt gradient.

```python
def recalibrate_batchnorm(model, calibration_loader, device):
    bn_types = (
        nn.BatchNorm1d,
        nn.BatchNorm2d,
        nn.BatchNorm3d,
        nn.SyncBatchNorm,
    )

    model.eval()

    batchnorm_layers = []
    original_momenta = {}
    for module in model.modules():
        if isinstance(module, bn_types) and module.track_running_stats:
            original_momenta[module] = module.momentum
            module.reset_running_stats()
            module.momentum = None
            module.train()
            batchnorm_layers.append(module)

    with torch.no_grad():
        for batch in calibration_loader:
            inputs = batch[0] if isinstance(batch, (tuple, list)) else batch
            inputs = inputs.to(device)
            model(inputs)

    for module, momentum in original_momenta.items():
        module.momentum = momentum

    model.eval()
    return len(batchnorm_layers)
```

Hàm trên giả định calibration_loader trả tensor hoặc tuple/list mà phần tử đầu tiên là input. Nếu model cần nhiều inputs, masks hoặc metadata, hãy sửa phần unpack theo signature thực tế.

### 14.1. Lưu ý khi dùng reset_running_stats

reset_running_stats đặt running mean/variance về trạng thái khởi tạo và reset bộ đếm batch. Nếu calibration pass bị ngắt hoặc dữ liệu không đại diện, model có thể có stats kém hơn checkpoint ban đầu.

Nên giữ checkpoint gốc và so sánh validation trước/sau recalibration. Không ghi đè bản checkpoint tốt duy nhất.

### 14.2. BatchNorm không tracking stats

Nếu track_running_stats=False, reset_running_stats không tạo running stats. Hàm trên bỏ qua module đó; inference vẫn phụ thuộc batch statistics.

### 14.3. Cumulative average có giới hạn

Momentum=None trung bình các batch statistics theo batch count. Nếu batch cuối nhỏ hơn nhiều, batch đó vẫn đóng góp như một batch đầy đủ trong running update. Với calibration chính xác hơn, dùng batch size đồng đều, bỏ batch cuối nhỏ nếu protocol cho phép, hoặc tự tính thống kê sample-weighted theo từng channel.

## 15. Batch size, gradient accumulation và BatchNorm

Gradient accumulation chia một effective optimizer update thành nhiều microbatches. Nó cộng gradients qua các microbatches nhưng không gộp activation statistics của chúng thành một batch duy nhất cho BatchNorm.

Ví dụ:
- Microbatch size là 4.
- Accumulate gradients qua 8 microbatches.
- Effective batch cho optimizer update là 32 samples.
- BatchNorm vẫn tính statistics trên từng microbatch 4 samples, không phải 32.

### 15.1. Tại sao điều này quan trọng?

Nếu BatchNorm không ổn định do batch nhỏ, gradient accumulation không giải quyết trực tiếp vấn đề running mean/variance. Nó chỉ thay đổi cách gradients được tích lũy trước optimizer step.

### 15.2. SyncBatchNorm

SyncBatchNorm có thể tổng hợp batch statistics giữa nhiều devices trong cùng một training step khi dùng distributed training phù hợp. Nó tăng số quan sát hữu hiệu từ các local batches.

Tuy nhiên:
- Nó không tổng hợp statistics qua nhiều gradient accumulation steps.
- Cần distributed setup đúng.
- Communication overhead có thể tăng.
- Batch toàn cục vẫn có thể nhỏ hoặc lệch domain.

### 15.3. Batch size per device

Khi báo batch size, ghi rõ per-device batch và global batch. Với SyncBatchNorm, global batch trong một step là yếu tố quan trọng; với BN thường, mỗi device dùng local batch statistics.

## 16. Các normalization thay thế

Nếu kiến trúc và checkpoint cho phép, có thể cân nhắc normalization ít phụ thuộc batch hơn.

| Layer | Thống kê chuẩn hóa | Phụ thuộc batch? | Tình huống thường gặp |
|---|---|---|---|
| BatchNorm | Theo channel trên batch và spatial positions | Có | CNN với batch đủ ổn định |
| GroupNorm | Theo nhóm channels trong từng sample | Không | Detection/segmentation hoặc batch nhỏ |
| LayerNorm | Trên các feature dimensions được chỉ định | Không | Transformer, token features |
| InstanceNorm | Theo channel và spatial positions của từng sample | Không | Style/image translation |

### 16.1. GroupNorm

GroupNorm chia channels thành các nhóm rồi tính mean/variance trong từng sample. Thống kê không phụ thuộc batch size, nên hữu ích khi batch nhỏ.

Tuy nhiên, thay BN bằng GN trong một backbone pretrained không phải thay đổi miễn phí:
- Cấu trúc normalization thay đổi.
- BN running stats không có đối ứng trực tiếp trong GN.
- Weight compatibility có thể chỉ một phần.
- Cần fine-tune hoặc huấn luyện lại và benchmark.

### 16.2. LayerNorm

LayerNorm thường chuẩn hóa trên feature dimensions của từng token/sample. Đây là lựa chọn phổ biến trong Transformer, nơi batch size có thể thay đổi mà normalization vẫn độc lập với batch.

Với CNN feature maps, cần xác định normalized_shape và layout chính xác; không thay LayerNorm tùy tiện vào vị trí BatchNorm.

### 16.3. InstanceNorm

InstanceNorm chuẩn hóa mỗi channel theo spatial positions của từng sample. Nó có thể hữu ích cho style/appearance translation nhưng cũng có thể loại bỏ thông tin contrast/intensity quan trọng trong classification hoặc medical imaging.

### 16.4. Không thay normalization chỉ vì batch nhỏ

Nếu backbone pretrained đã dùng BN, freeze stats hoặc recalibration có thể ít rủi ro hơn thay toàn bộ layer. GN/LN là lựa chọn kiến trúc cần được đánh giá bằng checkpoint tương thích và validation.

## 17. Pretrained preprocessing và domain mismatch

Trước khi thay BN, hãy xác minh input preprocessing có khớp với checkpoint nguồn không.

Các yếu tố cần kiểm tra:
- Color channel order RGB/BGR.
- Pixel range.
- Mean và standard deviation.
- Resize và crop policy.
- Aspect ratio.
- Audio sample rate và feature normalization nếu modality là audio.
- Tokenization/vocabulary nếu modality là text.
- Missing-value handling nếu dữ liệu bảng.

### 17.1. Input normalization khác BN

Ví dụ ảnh RGB có thể được chuyển về [0,1], sau đó chuẩn hóa theo mean/std của pretraining. Đây là phép biến đổi trước backbone. BatchNorm trong các tầng sau tiếp tục chuẩn hóa feature maps.

Sai input normalization có thể làm thay đổi activation ở mọi tầng, khiến running stats pretrained không còn phù hợp.

### 17.2. Không fit input scaler trên test

Mean/std cho input preprocessing hoặc scaler cho numerical features phải được fit trên train theo protocol. Nếu dùng pretrained normalization cố định, giữ đúng cấu hình của checkpoint và chỉ thay khi có validation evidence.

### 17.3. Domain-specific preprocessing

Nếu target domain có pipeline đặc thù, hãy xác định transform có ý nghĩa trước khi fine-tune. Không dùng BN adaptation để bù cho lỗi channel order, pixel scale hoặc sai sample rate.

## 18. PyTorch: kiểm tra trạng thái BatchNorm

Có thể liệt kê BN layers, mode, affine parameters và running statistics để xác nhận cấu hình.

```python
def inspect_batchnorm(model):
    bn_types = (
        nn.BatchNorm1d,
        nn.BatchNorm2d,
        nn.BatchNorm3d,
        nn.SyncBatchNorm,
    )

    rows = []
    for name, module in model.named_modules():
        if isinstance(module, bn_types):
            rows.append({
                "name": name,
                "training": module.training,
                "track_running_stats": module.track_running_stats,
                "affine": module.affine,
                "weight_trainable": (
                    module.weight.requires_grad
                    if module.affine else None
                ),
                "bias_trainable": (
                    module.bias.requires_grad
                    if module.affine else None
                ),
                "num_batches_tracked": (
                    int(module.num_batches_tracked)
                    if module.num_batches_tracked is not None else None
                ),
            })
    return rows
```

Có thể ghi kết quả trước và sau fine-tuning/recalibration để kiểm tra mode, trainability và số batch statistics đã được cập nhật.

### 18.1. Kiểm tra running stats

```python
def clone_bn_buffers(model):
    snapshots = {}
    bn_types = (
        nn.BatchNorm1d,
        nn.BatchNorm2d,
        nn.BatchNorm3d,
        nn.SyncBatchNorm,
    )
    for name, module in model.named_modules():
        if isinstance(module, bn_types):
            if module.running_mean is not None:
                snapshots[name] = (
                    module.running_mean.detach().clone(),
                    module.running_var.detach().clone(),
                )
    return snapshots
```

So sánh snapshots bằng torch.equal hoặc torch.allclose sau một epoch. Với frozen stats, running_mean và running_var phải giữ nguyên.

## 19. Fine-tune backbone với BN stats frozen

Một recipe phổ biến:
1. Load pretrained backbone và classifier head.
2. Freeze hoặc mở weights theo fine-tuning strategy.
3. Freeze BN running stats.
4. Chọn optimizer chỉ trên trainable parameters.
5. Gọi model.train() rồi đặt BN về eval mỗi epoch.
6. Validation bằng model.eval().

```python
model = build_model_with_pretrained_backbone()
model.to(device)

# Ví dụ: freeze backbone trước, mở classifier head.
for parameter in model.backbone.parameters():
    parameter.requires_grad_(False)

for parameter in model.classifier.parameters():
    parameter.requires_grad_(True)

optimizer = torch.optim.AdamW(
    (p for p in model.parameters() if p.requires_grad),
    lr=1e-3,
    weight_decay=1e-4,
)

for epoch in range(num_epochs):
    model.train()
    freeze_bn_running_stats(model)

    for inputs, labels in train_loader:
        inputs = inputs.to(device)
        labels = labels.to(device)

        logits = model(inputs)
        loss = criterion(logits, labels)

        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        optimizer.step()

    model.eval()
    with torch.no_grad():
        validate(model, validation_loader, device)
```

Các hàm build_model_with_pretrained_backbone, criterion và validate phụ thuộc dự án. Ví dụ minh họa thứ tự quan trọng: model.train() trước, rồi freeze BN stats; validation dùng eval mode.

### 19.1. Khi unfreeze backbone

Khi mở thêm backbone stages, giữ BN stats frozen vẫn là một lựa chọn hợp lệ. Không nên tự động bật toàn bộ BN trở lại train mode khi unfreeze weights. Có thể dùng learning rate thấp hơn cho backbone và giữ BN stats cố định để giảm biến động.

## 20. Fine-tune với BN statistics được thích nghi

Nếu target domain khác source đáng kể và batch đủ lớn/đa dạng, có thể cho BN cập nhật statistics trong training.

```python
for epoch in range(num_epochs):
    model.train()  # BN dùng batch stats và cập nhật running stats

    for inputs, labels in train_loader:
        inputs = inputs.to(device)
        labels = labels.to(device)

        logits = model(inputs)
        loss = criterion(logits, labels)

        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        optimizer.step()

    model.eval()
    with torch.no_grad():
        validate(model, validation_loader, device)
```

Đây là cấu hình adapt cả running stats và affine parameters nếu affine được trainable. Nếu muốn adapt stats nhưng freeze gamma/beta, đặt requires_grad=False cho BN weight/bias trước training.

### 20.1. Cẩn thận với validation

Sau training, model.eval() dùng running stats đã cập nhật. Không validate ở train mode vì validation batches sẽ ảnh hưởng output theo batch composition và có thể cập nhật buffers nếu module vẫn ở train mode.

### 20.2. Cẩn thận với batch cuối

Batch cuối có thể nhỏ hơn đáng kể. Với BN, có thể cân nhắc drop_last=True trong train loader nếu dữ liệu đủ lớn và protocol cho phép. Không tự ý bỏ dữ liệu validation/test; chúng luôn dùng eval mode.

## 21. Fine-tuning từng phần và discriminative learning rates

Normalization không phải yếu tố duy nhất trong transfer learning. Với tập nhỏ, có thể mở dần các stages và dùng learning rates khác nhau:
- Classifier head: learning rate lớn hơn.
- Backbone stages gần output: learning rate vừa.
- Early layers: learning rate nhỏ hoặc frozen.
- BN running stats: freeze/adapt theo validation.

### 21.1. Vì sao phân biệt learning rates?

Pretrained features thường đã hữu ích. Cập nhật quá mạnh toàn backbone trên tập nhỏ có thể phá biểu diễn đã học và overfit nhanh. Discriminative learning rates cho phép head thích nghi nhanh hơn backbone.

### 21.2. BN và partial unfreezing

Khi chỉ mở một số stages, có thể chỉ điều chỉnh BN trong những stages đó. Tuy nhiên, nếu các tầng sau nhận activation đã thay đổi từ tầng trước, stats của các BN downstream có thể bị lệch. Cần kiểm tra toàn chuỗi activation.

### 21.3. Gradual unfreezing protocol

Một protocol:
1. Train classifier head với backbone frozen và BN stats frozen.
2. Mở stage cuối với learning rate nhỏ; giữ BN stats frozen.
3. So sánh với BN affine-only hoặc recalibration.
4. Chỉ thử adapt running stats nếu target batches đủ ổn định.
5. Chọn bằng validation và giữ test độc lập.

## 22. Đánh giá chiến lược normalization

Không chỉ nhìn training loss. Hãy đánh giá các khía cạnh:
- Validation/test task metric.
- Gap giữa train và validation.
- Độ ổn định qua seeds.
- Calibration của predicted probabilities.
- Running stats drift.
- Sensitivity với batch size inference.
- Robustness theo subgroup/domain.

### 22.1. Classification metrics

Tùy class balance, dùng accuracy, macro-F1, balanced accuracy, AUROC hoặc AUPRC. Với tập nhỏ và mất cân bằng, accuracy có thể che giấu lỗi trên minority class.

### 22.2. Calibration

Normalization có thể làm thay đổi activation và logit scale. Đo expected calibration error, Brier score hoặc reliability diagram nếu confidence quan trọng. Calibration tốt không đồng nghĩa accuracy cao, nên báo riêng.

### 22.3. Stability qua seeds

Chạy nhiều seeds nếu có ngân sách. Báo mean/std validation metric và độ biến thiên running stats. Một cấu hình đạt điểm cao ở một seed nhưng dao động mạnh có thể không đáng tin.

### 22.4. Inference batch-size sensitivity

BN ở eval mode với running stats cố định về nguyên tắc không phụ thuộc batch composition. Nếu model dùng track_running_stats=False hoặc BN vẫn ở train mode, output có thể thay đổi theo samples cùng batch. Kiểm tra inference với batch size 1 và batch lớn.

## 23. Thiết kế thí nghiệm so sánh BN strategies

Một benchmark tối thiểu có thể gồm:

| Variant | Running stats | Gamma/beta | Mục tiêu |
|---|---|---|---|
| A. Frozen BN | Freeze | Freeze | Baseline giữ nguyên pretrained BN |
| B. Frozen stats + affine | Freeze | Train | Thích nghi scale/shift |
| C. Adapt BN | Adapt | Train | Thích nghi toàn BN |
| D. Recalibration | Recalibrate | Freeze sau calibration | Cập nhật stats không gradient |
| E. Head-only | Theo cấu hình A | Freeze backbone | Đo baseline ít tham số |
| F. GN alternative | Không có BN stats | Train GN affine | Kiểm tra normalization không phụ thuộc batch |

### 23.1. Kiểm soát

Giữ cố định:
- Pretrained checkpoint.
- Train/validation/test split.
- Input preprocessing.
- Data augmentation.
- Backbone/head architecture nếu so BN strategies.
- Optimizer và training budget.
- Random seeds hoặc seed set.
- Inference batch size.

Nếu thay BN bằng GN, ghi rõ checkpoint conversion và fine-tuning procedure vì kiến trúc normalization đã thay đổi.

### 23.2. Sweep batch size

Thử batch size thực tế có thể chạy trên phần cứng, ví dụ 2, 4, 8, 16. Không mặc định batch lớn hơn luôn tốt hơn; cần xem global/per-device batch và SyncBatchNorm.

### 23.3. Báo cáo

Báo:
- Task metrics.
- Số trainable parameters.
- Training steps/epochs.
- Peak memory và throughput.
- BN running stats trước/sau.
- Calibration metrics.
- Mean/std qua seeds.
- Kết quả theo subgroup/domain.

### 23.4. Chọn cấu hình

Chọn hyperparameters bằng validation. Sau khi chốt chiến lược, đánh giá test một lần theo protocol. Không recalibrate bằng test data hoặc điều chỉnh BN mode dựa trên test score.

## 24. Các lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Validation giảm sau fine-tuning | Running stats lệch do batch nhỏ | So frozen stats với adapted stats |
| Training tốt nhưng inference kém | BN eval dùng running stats không đại diện | Kiểm tra running_mean/var và preprocessing |
| BN vẫn cập nhật dù đã freeze | Gọi model.train() sau hàm freeze | Gọi freeze_bn_running_stats sau mỗi model.train() |
| Gamma/beta không học | requires_grad=False hoặc thiếu optimizer group | Kiểm tra gradients và optimizer parameters |
| Running stats không đổi ngoài ý muốn | BN đang eval hoặc tracking bị tắt | Kiểm tra module.training và track_running_stats |
| Gradient accumulation không giúp BN | BN vẫn dùng microbatch stats | Đo stats theo microbatch; thử SyncBN/GN/freeze |
| Inference phụ thuộc batch composition | BN ở train mode hoặc track_running_stats=False | Kiểm tra eval mode và config |
| Recalibration làm model xấu đi | Calibration data ít/không đại diện | So checkpoint trước/sau và kiểm tra transforms |
| Domain shift vẫn còn | Frozen source stats không phù hợp target | So recalibration/adaptation trên validation |
| BatchNorm NaN hoặc variance bất thường | Batch quá nhỏ hoặc activation constant | Kiểm tra số phần tử mỗi channel và input |
| GN conversion giảm accuracy | Normalization behavior thay đổi | Fine-tune lại và kiểm tra checkpoint mapping |
| Test score cao bất thường | Leakage khi fit preprocessing/recalibration | Audit nguồn dữ liệu và thời điểm dùng stats |

## 25. Ví dụ thực tế: chọn chiến lược theo ba kịch bản

### 25.1. Kịch bản A — Ít ảnh, cùng domain

Một backbone ImageNet được fine-tune trên vài trăm ảnh tự nhiên từ camera tương tự. Batch size chỉ 4.

Chiến lược nên thử:
- Giữ input preprocessing theo checkpoint.
- Freeze BN running stats.
- Train classifier head.
- So sánh BN affine-only với freeze toàn BN.
- Chỉ unfreeze backbone nếu validation cho thấy cần thiết.

Lý do: dữ liệu ít và domain tương đối gần nguồn; batch stats target dễ nhiễu.

### 25.2. Kịch bản B — Ít ảnh, domain shift rõ

Backbone pretrained trên ảnh tự nhiên được chuyển sang ảnh công nghiệp có ánh sáng và texture khác. Có một tập target train không nhãn đại diện, cùng một tập validation có nhãn.

Chiến lược nên thử:
- Kiểm tra input preprocessing và pixel range.
- Fine-tune weights theo learning rate có kiểm soát.
- So frozen BN với BN recalibration bằng target train không nhãn.
- Thử adapt BN nếu batch đủ ổn định.
- Đánh giá theo từng loại thiết bị/điều kiện chiếu sáng.

Không dùng validation images để recalibrate running stats.

### 25.3. Kịch bản C — Batch rất nhỏ trong segmentation

Mô hình segmentation dùng CNN với batch size 1–2 do ảnh độ phân giải cao.

Chiến lược nên thử:
- Giữ BN stats pretrained nếu checkpoint đáng tin.
- Cân nhắc GroupNorm nếu kiến trúc có thể fine-tune phù hợp.
- Không kỳ vọng gradient accumulation làm BN thấy batch lớn.
- Đánh giá boundary metrics và performance theo image size.

Nếu thay BN bằng GN, cần benchmark lại vì normalization behavior đã thay đổi.

## 26. Bài tập tự luyện và đáp án đối chiếu

### Bài 1 — Phân biệt running stats và affine parameters

BatchNorm có running_mean, running_var, weight và bias. Thành phần nào được cập nhật bằng gradient descent?

<details>
<summary>Đáp án bài 1</summary>

Weight (gamma) và bias (beta) là learnable parameters và có thể được cập nhật bằng gradient descent. Running mean và running variance là buffers được cập nhật theo running-statistics rule trong train mode, không phải gradient descent.

</details>

### Bài 2 — Freeze stats nhưng train affine

Một model được gọi model.train(), sau đó từng BatchNorm được gọi eval(). Gamma/beta vẫn requires_grad=True. Điều gì xảy ra?

<details>
<summary>Đáp án bài 2</summary>

BatchNorm dùng running statistics đã lưu và không cập nhật chúng. Gamma/beta vẫn có thể nhận gradient và được optimizer cập nhật. Đây là frozen-statistics, trainable-affine configuration.

</details>

### Bài 3 — Thứ tự gọi mode

Vì sao phải gọi freeze_bn_running_stats sau mỗi lần model.train()?

<details>
<summary>Đáp án bài 3</summary>

model.train() đệ quy chuyển tất cả child modules sang train mode, gồm cả BatchNorm. Nếu gọi freeze trước rồi model.train(), BN lại chuyển về train và bắt đầu dùng/cập nhật batch statistics. Vì vậy phải gọi freeze sau model.train().

</details>

### Bài 4 — Gradient accumulation

Microbatch size là 2, tích lũy gradients qua 8 microbatches. BatchNorm nhìn thấy batch size nào để tính thống kê ở mỗi forward?

<details>
<summary>Đáp án bài 4</summary>

BatchNorm nhìn thấy 2 samples mỗi forward, không phải effective optimizer batch 16. Gradient accumulation không gộp activation statistics qua các microbatches.

</details>

### Bài 5 — Recalibration data

Có thể dùng validation images không nhãn để recalibrate BN trước khi báo validation accuracy không?

<details>
<summary>Đáp án bài 5</summary>

Không nếu validation được dùng để đánh giá độc lập. Recalibration sẽ làm model sử dụng phân phối validation, gây leakage. Hãy dùng target training data được phép dùng trong protocol.

</details>

### Bài 6 — Chọn strategy

Một tập đích chỉ có 80 ảnh, gần giống pretraining domain, batch size 2. Nên bắt đầu benchmark từ những cấu hình nào?

<details>
<summary>Đáp án bài 6</summary>

Bắt đầu với frozen BN statistics và classifier-head training; so sánh frozen toàn BN với frozen stats/train affine. Có thể thử recalibration nếu có thêm target training data đại diện, nhưng không nên mặc định adapt stats từ minibatches size 2.

</details>

### Bài 7 — SyncBatchNorm

SyncBatchNorm có thể giúp khi mỗi GPU chỉ có batch size nhỏ như thế nào? Nó có giải quyết gradient accumulation không?

<details>
<summary>Đáp án bài 7</summary>

SyncBatchNorm tổng hợp thống kê từ local batches trên nhiều devices trong cùng một step, tạo batch thống kê lớn hơn. Nó không tự tổng hợp qua nhiều gradient accumulation steps.

</details>

### Bài 8 — GroupNorm

Vì sao GroupNorm thường ổn định hơn BatchNorm khi batch size nhỏ? Có thể thay trực tiếp BN bằng GN trong checkpoint pretrained không?

<details>
<summary>Đáp án bài 8</summary>

GroupNorm tính statistics trong từng sample theo nhóm channels nên không phụ thuộc batch size. Thay BN bằng GN làm thay đổi normalization behavior và không có running stats tương ứng; cần fine-tune/huấn luyện lại và đánh giá compatibility.

</details>

### Bài 9 — Domain shift

Target domain có ánh sáng khác source domain nhưng tập train rất nhỏ. Hãy nêu hai chiến lược BN để so sánh và dữ liệu dùng cho calibration.

<details>
<summary>Đáp án bài 9</summary>

So sánh frozen source running stats với recalibration hoặc adaptation trên target training data. Nếu có target train không nhãn đại diện, có thể dùng cho recalibration. Không dùng validation/test để cập nhật stats.

</details>

### Bài 10 — Thiết kế benchmark

Thiết kế một benchmark gồm ba cấu hình: frozen BN, frozen stats/train affine và adapted BN. Nêu ít nhất năm yếu tố cần giữ cố định và bốn metric cần báo.

<details>
<summary>Gợi ý đáp án bài 10</summary>

Giữ cố định pretrained checkpoint, train/validation/test split, input preprocessing, augmentation, architecture, optimizer/training budget, seeds và inference batch size. Báo task metric (accuracy/macro-F1), calibration (ECE/Brier), train-validation gap, running-stat drift, seed variance, throughput/memory và số trainable parameters. Chọn cấu hình bằng validation; test không tham gia recalibration hoặc tuning.

</details>

## 27. Checklist trước khi fine-tune

- [ ] Đã xác minh input preprocessing đúng với pretrained checkpoint.
- [ ] Đã xác định source-target domain similarity và loại domain shift.
- [ ] Đã liệt kê BatchNorm layers và trạng thái track_running_stats.
- [ ] Đã phân biệt running statistics với gamma/beta.
- [ ] Đã chọn rõ freeze stats, train affine, freeze all hoặc adapt BN.
- [ ] Đã gọi freeze BN sau model.train() trong mỗi epoch nếu cần.
- [ ] Đã kiểm tra optimizer chỉ chứa parameters được phép train.
- [ ] Đã đo local/per-device/global batch size.
- [ ] Đã hiểu gradient accumulation không tăng BN statistics batch.
- [ ] Đã xác định SyncBatchNorm có thực sự cần thiết hay không.
- [ ] Đã cân nhắc GroupNorm/LayerNorm theo kiến trúc và checkpoint.
- [ ] Đã dùng target training data hợp lệ cho BN recalibration.
- [ ] Đã giữ validation/test độc lập khỏi preprocessing fit và calibration.
- [ ] Đã kiểm tra running stats trước/sau fine-tuning.
- [ ] Đã đánh giá validation metric và calibration qua nhiều seeds nếu có thể.
- [ ] Đã kiểm tra inference ở batch size 1 và batch size triển khai.
- [ ] Đã lưu checkpoint, normalization mode, preprocessing và calibration config.

## 28. Ghi nhớ cốt lõi

Khi fine-tune trên tập dữ liệu nhỏ, BatchNorm cần được xem như hai thành phần riêng: running mean/variance và affine parameters gamma/beta. Train mode dùng batch statistics và cập nhật running stats; eval mode dùng running stats đã lưu nhưng gamma/beta vẫn có thể được huấn luyện nếu requires_grad=True. Vì vậy, freeze running statistics không đồng nghĩa freeze toàn bộ BatchNorm.

Nếu target gần source và batch nhỏ, frozen source stats là baseline quan trọng; có thể train affine parameters để điều chỉnh scale/shift. Nếu domain shift rõ và có target training data đại diện, hãy thử BN recalibration hoặc adaptation. Recalibration chạy forward không gradient trên target train data, chỉ bật BatchNorm, giữ các module khác ở eval và kiểm tra validation trước/sau. Không dùng validation/test để cập nhật stats.

Gradient accumulation không làm BatchNorm nhìn thấy effective batch lớn hơn; SyncBatchNorm chỉ đồng bộ statistics giữa devices trong cùng step. GroupNorm và LayerNorm không phụ thuộc batch nhưng thay thế chúng trong checkpoint pretrained cần fine-tuning và kiểm chứng. Với **AI_DEEP_LEARNING**, hãy chọn normalization bằng benchmark có kiểm soát, báo rõ mode của từng BN, batch size, preprocessing và calibration data. Một cấu hình ổn định trên train chỉ có ý nghĩa khi giữ được chất lượng trên validation/test độc lập.
